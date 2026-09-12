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


def rival_tilt(step, own_money, opponent_money):
    """Multiplier on the accepted price, interpolated by the wealth gap."""
    if not RIVAL["on"] or own_money is None or opponent_money is None:
        return 1.0
    if step < RIVAL["start"]:
        return 1.0
    scale = RIVAL["scale"] or 1.0
    t = math.tanh((own_money - opponent_money) / float(scale))
    end = RIVAL["lead"] if t >= 0 else RIVAL["trail"]
    return 1.0 + abs(t) * (end - 1.0)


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
            if item in INPUTS:
                continue  # route inputs, not surplus
            spare = projected.get(item, 0) - already.get(item, 0)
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
