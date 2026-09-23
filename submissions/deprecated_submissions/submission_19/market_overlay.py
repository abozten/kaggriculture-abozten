"""Price-aware market layer that sits on top of the stored-route orders.

The shared market is a per-product pool with a very small buffer: WOOL turns
worthless about 58 net units above I0 and MILK about 76, while the town only
drains it a few units every four steps. A stored route sells on a fixed clock,
so in a mirror match both farms spend the back half of the season handing over
stock at the $1 floor. This layer leaves the route's production plan untouched
and only decides *when* the resulting stock is allowed to leave the shed.
"""
import math
import os

I0 = 10000
PRICE_FLOOR = 1
HINGE_GAIN = 8.0

PARAMS = {
    "WHEAT":      {"base":  25, "T": 400, "below_func": "sqrt",   "below_target": 0.80, "above_func": "log",    "above_target": 0.20},
    "CARROT":     {"base":  35, "T": 450, "below_func": "hinge",  "below_target": 1.00, "above_func": "sqrt",   "above_target": 0.70},
    "TOMATO":     {"base":  60, "T": 200, "below_func": "hinge",  "below_target": 0.40, "above_func": "sqrt",   "above_target": 0.60},
    "STRAWBERRY": {"base": 120, "T": 100, "below_func": "sqrt",   "below_target": 0.70, "above_func": "linear", "above_target": 1.60},
    "MELON":      {"base": 250, "T": 300, "below_func": "log",    "below_target": 0.20, "above_func": "sq",     "above_target": 3.60},
    "EGG":        {"base":  50, "T": 332, "below_func": "hinge",  "below_target": 0.40, "above_func": "log",    "above_target": 0.20},
    "MILK":       {"base": 160, "T": 122, "below_func": "sqrt",   "below_target": 0.60, "above_func": "linear", "above_target": 1.60},
    "WOOL":       {"base": 200, "T": 105, "below_func": "log",    "below_target": 0.20, "above_func": "sq",     "above_target": 3.20},
    "FERTILIZER": {"base": 100, "T": 200, "below_func": "linear", "below_target": 0.40, "above_func": "linear", "above_target": 0.40},
}
PRODUCTS = tuple(PARAMS)
INPUTS = ("WHEAT", "FERTILIZER")


# Tuned by A/B against the unmodified route over held-out seeds. Two levers the
# search rejected are deliberately absent: holding stock back off the floor (it
# props the price up for a fixed-clock opponent to harvest), and re-ranking the
# order slots (it breaks routes that buy stock into the shed and sell it later
# in the same turn).
TUNE = {
    "harvest": True,       # sell surplus into a live price ahead of schedule
    "harvest_frac": 0.40,  # share of base price worth selling at
    "frontrun": True,      # discount that further when supply is inbound
    "frontrun_frac": 0.05,
    "frontrun_window": 4,  # steps of opponent schedule to read ahead
    "glut_only": True,     # only pre-empt when supply is already past I0
    "last_step": 700,      # 701+ belongs to the terminal ramp below
    "aim": False,          # fire the cliff on forced supply, not scheduled supply
    "aim_frac": 0.05,      # price fraction accepted against a forced seller
    "aim_only": False,     # ... and suppress the fixed-window cliff when aiming
}


# The end of the season is not the middle of it. Mid-game the layer holds stock
# back because the route will sell it later at a better price; in the last turns
# there *is* no later, and everything still in the shed at LAST_STEP is dumped
# into a market the opponent is dumping into at the same moment. The engine
# quotes every unit against the pre-commit supply and interleaves both players'
# orders unit by unit, so a shared final-turn dump splits one collapsing curve.
# Selling into the turns the opponent is not selling takes the undepressed top
# instead. This ramp walks the price we will accept down toward the floor as the
# last turn approaches, and drops `glut_only` (there is no later price to
# protect).
TERMINAL = {
    "on": True,
    "start": 701,          # first step the ramp owns
    "end": 717,            # LAST_STEP itself stays the chassis' full liquidation
    "open_frac": 0.40,     # price fraction we insist on at `start`
    "close_frac": 0.06,    # ... and at `end`
}


# `harvest_frac` is a share of each product's *base* price, and base is a
# constant. That is fine while the market is near I0, where the quote is base by
# construction -- but it silently stops being a price decision at all once the
# pool is deep in glut. MILK quotes $17 against a $160 base in a town that drew
# no milk shops, so the 0.40 cutoff asks $64 for a unit the market will never
# pay, the layer appends nothing, and the whole line defers to the terminal ramp
# where it is dumped into a collapsing curve the opponent is dumping into too.
# RIVAL makes it worse in exactly the wrong place: while ahead it scales the
# cutoff by up to 3.0, demanding 120% of base for stock quoting at 11% of it.
#
# This is the same escape the `frontrun` lever already applies to inbound supply,
# fired instead by the market having already collapsed. Below `level` of base the
# price is not coming back -- no buyer exists for the item -- so waiting for one
# is not patience, it is a decision to sell at the floor later instead of a thin
# price now. `tilt` is deliberately bypassed: being ahead is a reason to hold
# stock off a *recoverable* price, not off a dead one.
# FERTILIZER is listed in INPUTS and so the layer has never touched it, on the
# reading that it is something the route consumes. The replays say otherwise:
# across 19 league games the route ran ~380 COLLECT_FERTILIZER against only 61
# FERTILIZE, so ~84% of it is not an input at all, it is the highest-volume good
# on the farm -- roughly $9k a game at the observed $28. It is also one of the
# more price-sensitive: above I0 the curve is linear at 0.40, i.e. $0.20 a unit,
# so a fifty-unit lump moves the quote by a third. The chassis sells it with
# `sell 1000` sentinels, which means whatever has accumulated goes out in one
# order against that curve.
#
# Letting the layer schedule it keeps `reserve` units back for the route's own
# FERTILIZE actions -- roughly a season's worth of the 61 it actually applies,
# with headroom -- and releases the rest through the same price walk every other
# product goes through.
# MEASURED INERT, shipping off. The premise was wrong: the chassis is not
# holding fertilizer back for the layer to schedule, it already issues a
# `SELL FERTILIZER 1000` sentinel nearly every turn, so `already` swamps any
# reserve and `spare` is never positive. 12 tuning seeds, both seats: 0/12 seeds
# changed, mean $0, worst $0 -- not a wash, literally no effect on any game.
FERTILIZER_SALES = {
    "on": False,
    "reserve": 24,   # units held for the route's own FERTILIZE actions
}


# MEASURED NEGATIVE AGAINST THE FIELD, shipping off: -$1,328 a game, win rate
# 100% -> 92%, and only 1 of 40 (opponent, seed) cells improved.
#
# This one is a lesson about the instrument, not just the lever. A paired mirror
# A/B against submission 14 liked it -- low-milk seeds 7/8, +$290, p=0.035 -- and
# that number was real but meaningless. In a mirror both agents dump into the
# dead market at the same moment and split the same collapsing curve, so the
# comparison is nearly symmetric. Against a field that does NOT dump, selling at
# 5% of base hands over stock cheaply and depresses the curve for our own later
# sales. Mirror A/B flatters any lever that changes when we sell.
DEPRESSED = {
    "on": False,
    "level": 0.15,   # quote below this share of base means the market is gone
    "frac": 0.05,    # ... so take this share of base, as frontrun does
}


# --- shed-pressure relief -------------------------------------------------
#
# `shedCapacity` is 100 and the end-of-day drop is not forgiving: every worker
# inventory is emptied into the shed in iteration order and whatever does not
# fit is *discarded*, not held over. Measured on 20 tuning seeds against
# submission 18, submission 16 loses stock to that drop in 6 of 20 games --
# mean $127 a game, worst $1,428 (10 WHEAT, 6 STRAWBERRY, 5 FERTILIZER,
# 4 WOOL on seed 2222). The chassis never sees it coming: it sells on a fixed
# schedule and has no notion of the shed being full.
#
# A discarded unit is worth exactly zero, so any sale that makes room for it
# beats it. The relief therefore ignores the price cutoffs the rest of this
# layer enforces -- those exist to protect a *later* price for stock we will
# still own later, and this is stock we are about to not own at all.
#
# Two choices keep it from becoming an excuse to dump:
#   * It fires only on the last turn of a day, and only when the projected shed
#     plus the units still in worker inventories actually exceeds capacity. The
#     engine clears the market before `_end_of_day`, so a sale on that turn
#     frees room in time; a turn earlier and the workers are still harvesting,
#     so the projection would be guesswork.
#   * It frees room by selling the *cheapest* stock on hand, not the most
#     valuable. Shed room is fungible -- a freed slot saves the same incoming
#     unit whichever slot it was -- so selling the cheapest units buys that room
#     at the lowest cost in foregone price. WHEAT is excluded outright: the
#     route feeds it to animals, and an animal that goes two days unfed escapes.
SHED_RELIEF = {
    "on": False,
    "capacity": 100,   # `shedCapacity`; re-derived from the observation when visible
    "min_price": 2,    # never trade a unit for the $1 floor
    "exclude": ("WHEAT",),
}


def shed_relief_units(projected, pending, capacity):
    """How many units must leave the shed for the day-end drop to fit."""
    return max(0, int(sum(projected.values())) + int(pending) - int(capacity))


def terminal_frac(step):
    """Linearly walk the accepted price fraction down across the ramp."""
    start, end = TERMINAL["start"], TERMINAL["end"]
    if end <= start:
        return TERMINAL["close_frac"]
    t = min(1.0, max(0.0, (step - start) / float(end - start)))
    return TERMINAL["open_frac"] + t * (TERMINAL["close_frac"] - TERMINAL["open_frac"])


# The score is final money and the prize is rank, so what a turn is worth
# depends on whether we are ahead. Under a relative objective the optimal
# distortion is sign-flipped by the gap: a player who is behind should accept
# variance a wealth-maximiser would refuse, because a narrow loss and a wide one
# pay the same, while a player who is ahead should shed variance and let the
# lead stand. The chassis cannot express any of this -- its route is a fixed
# tape decided before the episode starts -- so it lives here, on the one
# continuous knob the layer has: the price we insist on before releasing stock.
#
# `farms` is shared state in this engine, so the opponent's money is public and
# this costs nothing to read. Their shed is not public, which is why the gap is
# measured in money rather than in inventory.
#
# The sign was settled by A/B, and it is the opposite of what a relative-payoff
# argument suggests: dumping to crash the curve while ahead *loses* (+$3,070 a
# seed against the field, versus +$3,420 for the gap-blind baseline), while
# growing patient while ahead wins. Against the field, 12 tuning seeds:
#
#   lead 0.7 (dump when ahead)   35/36  +$3,070
#   lead 1.0 (baseline)          35/36  +$3,420
#   lead 1.6                     35/36  +$3,860
#   lead 2.0                     36/36  +$4,222
#   lead 3.0                     36/36  +$4,787
#   lead 8.0                     36/36  +$4,962
#
# and on 16 held-out seeds against the full field of five, 3.0 scores +$4,784 --
# within $3 of its tuning-seed number -- while 8.0 falls back to +$4,725. The
# curve turns over, so this is not merely "switch the overlay off when winning".
#
# `trail` stays 1.0 on purpose. We are ahead of this field in ~97% of games, so
# the trailing branch almost never executes and any value fitted to it would be
# noise. It also means the agent is exactly submission 13 whenever it is behind,
# which is the regime these seeds could not measure and the one that decides a
# game against a stronger opponent.
RIVAL = {
    "on": True,
    "start": 288,      # leave the opening to the route; the gap means little yet
    "scale": 2000.0,   # money gap treated as a decisive lead
    "lead": 3.0,       # cutoff multiplier when decisively ahead
    "trail": 1.0,      # ... and when decisively behind: deliberately inert
}


# Patience while ahead is an option on a later price, and that option expires.
# At step 288 there are 400-odd turns left to find a buyer; at step 690 there are
# ten, and then the terminal ramp takes over at 701 and dumps whatever is left.
# The tilt as written does not know this -- it reads the same gap at step 690 as
# at step 300 and asks for the same 3x cutoff, so a narrow lead late in the
# season converts into stock that never sells at all.
#
# The replays show the cost. In five of submission 14's seven league losses we
# led at step 648 and were behind by 719, a mean swing of -$1,189 across the
# seven; in the twelve close wins the same window is flat at -$135. `TAPER`
# walks the tilt back toward 1.0 as `last_step` approaches, so being ahead stops
# buying patience once there is no later left to be patient for.
# MEASURED NEGATIVE, shipping off: -$182 a game against the public field. The
# motivating swing is real (-$1,189 over steps 648-719 in the losses, against
# -$135 in the close wins) but tapering the tilt is not what recovers it. Note
# also that this is invisible to a mirror A/B -- against a near-clone the gap
# stays near zero, tilt is 1.0, and there is nothing to taper (exactly $0 on
# 12/12 seeds). Anything gap-dependent must be scored against the field.
TAPER = {
    "on": False,
    "start": 576,   # day 24: from here the option is worth steadily less
    "end": 700,     # ... and nothing at all by the time the ramp takes over
}


def taper_factor(step):
    """Share of the tilt's excess over 1.0 that still applies at this step."""
    if not TAPER["on"]:
        return 1.0
    start, end = int(TAPER["start"]), int(TAPER["end"])
    if step <= start:
        return 1.0
    if step >= end or end <= start:
        return 0.0
    return 1.0 - (step - start) / float(end - start)


def rival_tilt(step, own_money, opponent_money):
    """Multiplier on the accepted price, interpolated by the wealth gap."""
    if not RIVAL["on"] or own_money is None or opponent_money is None:
        return 1.0
    if step < RIVAL["start"]:
        return 1.0
    scale = RIVAL["scale"] or 1.0
    t = math.tanh((own_money - opponent_money) / float(scale))
    end = RIVAL["lead"] if t >= 0 else RIVAL["trail"]
    return 1.0 + abs(t) * (end - 1.0) * taper_factor(step)


def _env_overrides():
    """Allow the evaluation harness to sweep the tuning without editing code."""
    import os
    flags = {"harvest": "KG_HARVEST", "frontrun": "KG_FRONTRUN",
             "glut_only": "KG_GLUT_ONLY", "aim": "KG_AIM",
             "aim_only": "KG_AIM_ONLY"}
    nums = {"harvest_frac": "KG_HARVEST_FRAC", "frontrun_frac": "KG_FRONTRUN_FRAC",
            "last_step": "KG_LAST", "aim_frac": "KG_AIM_FRAC"}
    ints = {"frontrun_window": "KG_FRONTRUN_WINDOW"}
    rival_flags = {"on": "KG_RIVAL"}
    rival_nums = {"scale": "KG_RIVAL_SCALE", "lead": "KG_RIVAL_LEAD",
                  "trail": "KG_RIVAL_TRAIL"}
    rival_ints = {"start": "KG_RIVAL_START"}
    for key, var in rival_flags.items():
        if var in os.environ:
            RIVAL[key] = os.environ[var] == "1"
    for key, var in rival_nums.items():
        if var in os.environ:
            try:
                RIVAL[key] = float(os.environ[var])
            except ValueError:
                pass
    for key, var in rival_ints.items():
        if var in os.environ:
            try:
                RIVAL[key] = int(float(os.environ[var]))
            except ValueError:
                pass
    if "KG_TAPER" in os.environ:
        TAPER["on"] = os.environ["KG_TAPER"] == "1"
    for key, var in (("start", "KG_TAPER_START"), ("end", "KG_TAPER_END")):
        if var in os.environ:
            try:
                TAPER[key] = int(float(os.environ[var]))
            except ValueError:
                pass
    if "KG_FERT" in os.environ:
        FERTILIZER_SALES["on"] = os.environ["KG_FERT"] == "1"
    if "KG_FERT_RESERVE" in os.environ:
        try:
            FERTILIZER_SALES["reserve"] = int(float(os.environ["KG_FERT_RESERVE"]))
        except ValueError:
            pass
    if "KG_DEPRESSED" in os.environ:
        DEPRESSED["on"] = os.environ["KG_DEPRESSED"] == "1"
    for key, var in (("level", "KG_DEPRESSED_LEVEL"), ("frac", "KG_DEPRESSED_FRAC")):
        if var in os.environ:
            try:
                DEPRESSED[key] = float(os.environ[var])
            except ValueError:
                pass
    term_flags = {"on": "KG_TERM"}
    term_nums = {"open_frac": "KG_TERM_OPEN", "close_frac": "KG_TERM_CLOSE"}
    term_ints = {"start": "KG_TERM_START", "end": "KG_TERM_END"}
    for key, var in term_flags.items():
        if var in os.environ:
            TERMINAL[key] = os.environ[var] == "1"
    for key, var in term_nums.items():
        if var in os.environ:
            try:
                TERMINAL[key] = float(os.environ[var])
            except ValueError:
                pass
    for key, var in term_ints.items():
        if var in os.environ:
            try:
                TERMINAL[key] = int(float(os.environ[var]))
            except ValueError:
                pass
    for key, var in flags.items():
        if var in os.environ:
            TUNE[key] = os.environ[var] == "1"
    for key, var in nums.items():
        if var in os.environ:
            try:
                TUNE[key] = float(os.environ[var])
            except ValueError:
                pass
    for key, var in ints.items():
        if var in os.environ:
            try:
                TUNE[key] = int(float(os.environ[var]))
            except ValueError:
                pass


_env_overrides()


def _shape(func, x, T):
    x = max(0.0, x)
    if func == "linear":
        return x
    if func == "sq":
        return x * x
    if func == "sqrt":
        return math.sqrt(x)
    if func == "log":
        return math.log(1.0 + x)
    if func == "hinge":
        if not T or T <= 0:
            return x
        u = x / T
        return u + HINGE_GAIN * max(0.0, u - 1.0) ** 2
    return x


def price(item, inventory):
    """The engine's quote for the next unit at this supply level."""
    p = PARAMS[item]
    base, T = p["base"], p["T"]
    if inventory < I0:
        f = p["below_func"]
        amp = p["below_target"] * base / _shape(f, T, T)
        value = base + amp * _shape(f, I0 - inventory, T)
    else:
        f = p["above_func"]
        amp = p["above_target"] * base / _shape(f, T, T)
        value = base - amp * _shape(f, inventory - I0, T)
    return max(PRICE_FLOOR, int(round(value)))


def sellable_units(item, inventory, limit, cutoff):
    """How many of the next `limit` units still quote at or above `cutoff`.

    Each sold unit lifts supply by one, so this walks the quote down instead of
    assuming the whole order clears at today's headline price.
    """
    count = 0
    supply = inventory
    while count < limit and price(item, supply) >= cutoff:
        count += 1
        supply += 1
    return count


def revenue(item, inventory, quantity):
    """Total proceeds of selling `quantity` units starting from this supply."""
    total = 0
    supply = inventory
    for _ in range(int(quantity)):
        unit = price(item, supply)
        total += unit
        if unit > PRICE_FLOOR:
            supply += 1
    return total


def _cutoff(item, frac):
    return max(2, int(round(PARAMS[item]["base"] * frac)))


class MarketBrain:
    """Decides which of the route's sell orders may go out this turn."""

    def __init__(self):
        self.harvested_units = 0
        self.calibrated = None
        self.disabled_reason = None

    def check_calibration(self, inventory, prices):
        """Confirm the live quotes match the pricing model this layer assumes.

        `marketParams` is a configuration override, so a tuned match could price
        on a curve we do not model. Rather than trust the defaults, reproduce
        every visible quote from the visible supply once per game and stand down
        entirely if any of them disagrees.
        """
        if self.calibrated is not None:
            return self.calibrated
        try:
            for item in PRODUCTS:
                if item not in inventory or item not in prices:
                    raise KeyError(item)
                if price(item, int(inventory[item])) != int(prices[item]):
                    raise ValueError(item)
        except (KeyError, ValueError, TypeError):
            self.calibrated = False
            self.disabled_reason = "market model does not match live quotes"
            return False
        self.calibrated = True
        return True

    def relieve(self, action, inventory, projected, free_slots, overflow):
        """Sell the cheapest stock on hand to make room for the day-end drop.

        Returns the number of units freed. Deliberately bypasses `harvest`'s
        price gates: the alternative for the incoming units is not a worse
        price later, it is no price at all.
        """
        if not SHED_RELIEF["on"] or free_slots <= 0 or overflow <= 0:
            return 0
        if self.calibrated is False:
            return 0
        already = {}
        for order in action["market"]:
            if isinstance(order, list) and order and order[0] == "SELL":
                already[order[1]] = already.get(order[1], 0) + max(0, int(order[2]))
        offers = []
        for item in PRODUCTS:
            if item in SHED_RELIEF["exclude"]:
                continue
            spare = projected.get(item, 0) - already.get(item, 0)
            if spare <= 0:
                continue
            supply = inventory.get(item, I0)
            units = sellable_units(item, supply, spare, SHED_RELIEF["min_price"])
            if units > 0:
                offers.append((price(item, supply), item, units))
        # Cheapest first: room is fungible, so buy it where it costs least.
        offers.sort()
        freed = 0
        for _, item, units in offers:
            if freed >= overflow or free_slots <= 0:
                break
            take = min(units, overflow - freed)
            action["market"].append(["SELL", item, take])
            self.harvested_units += take
            freed += take
            free_slots -= 1
        return freed

    def harvest(self, action, inventory, projected, free_slots, pressure=None,
                frac=None, glut_only=None, distress=None, tilt=1.0):
        """Sell held stock ahead of supply that is already scheduled to land.

        A stored-route opponent sells on a clock we can read off the public
        state, so its next few turns of supply are known. Stock we are holding
        against an item the opponent is about to flood is worth strictly more
        now than after that flood, which lowers the price we are willing to
        take for it.
        """
        if not TUNE["harvest"] or free_slots <= 0 or self.calibrated is False:
            return
        pressure = pressure or {}
        distress = distress or {}
        already = {}
        for order in action["market"]:
            if isinstance(order, list) and order and order[0] == "SELL":
                already[order[1]] = already.get(order[1], 0) + max(0, int(order[2]))
        picks = []
        for item in PRODUCTS:
            reserve = 0
            if item == "FERTILIZER":
                if not FERTILIZER_SALES["on"]:
                    continue
                # `frac is not None` is the terminal ramp, which liquidates in
                # full; a reserve only makes sense while the route still acts.
                if frac is None:
                    reserve = int(FERTILIZER_SALES["reserve"])
            elif item in INPUTS:
                continue  # route inputs, not surplus
            spare = projected.get(item, 0) - already.get(item, 0) - reserve
            if spare <= 0:
                continue
            supply = inventory.get(item, I0)
            gate = TUNE["glut_only"] if glut_only is None else glut_only
            if gate and supply <= I0 and not pressure.get(item) and not distress.get(item):
                # Still scarce and nothing inbound: the route's own schedule
                # will get as good a price for these units as we would now.
                continue
            want = TUNE["harvest_frac"] if frac is None else frac
            if frac is None:
                forced = TUNE["aim"] and distress.get(item)
                if forced:
                    # They have to sell this; taking the top before they do is
                    # the case the predation result actually supports.
                    want = min(want, TUNE["aim_frac"])
                if (TUNE["frontrun"] and pressure.get(item)
                        and not (TUNE["aim"] and TUNE["aim_only"])):
                    want = min(want, TUNE["frontrun_frac"])
                # Being ahead or behind changes what the same price is worth.
                want *= tilt
                if (DEPRESSED["on"]
                        and price(item, supply) < PARAMS[item]["base"] * DEPRESSED["level"]):
                    # The market for this item is gone. Holding out for a share
                    # of a base price nothing quotes any more just routes the
                    # stock into the terminal dump.
                    want = min(want, DEPRESSED["frac"])
            units = sellable_units(item, supply, spare, _cutoff(item, want))
            if units <= 0:
                continue
            now = revenue(item, supply, units)
            # Rank by what this order would lose if the incoming supply lands first.
            incoming = pressure.get(item, 0)
            if TUNE["aim"]:
                incoming += distress.get(item, 0)
            after = revenue(item, supply + incoming, units)
            picks.append((now - after, now, item, units))
        picks.sort(reverse=True)
        for _, _, item, units in picks[:free_slots]:
            action["market"].append(["SELL", item, units])
            self.harvested_units += units
