"""Estimate the supply about to hit the shared market, from public state only.

Submission 9's overlay reads *our own* tape to guess what is about to be dumped,
on the argument that both farms route off the same public shop draw. That holds
in a mirror match and degrades silently against anything else. Every quantity
this module uses is published in the observation, so it keeps working when the
opponent is not running our tape:

* field -- the opponent's tiles are public, including ``yield_units``. Standing
  produce is supply that must reach the market before the season ends, so it is
  the earliest warning we get and the only signal that sees a flood coming
  before it is harvested.
* flow  -- market inventory is public, and so is the town's consumption
  schedule. Subtract the town drain and our own sales from the observed change
  in inventory and what is left is the opponent's realised sales. Measured,
  not assumed.
* tape  -- the schedule the chassis is replaying, i.e. submission 9's signal,
  kept as a component rather than replaced.

The three are combined per product. Weights live in ``WEIGHTS`` and are settled
by A/B against the chassis, not fitted: there is no held-out sample here big
enough to fit three weights honestly, and a blend that loses an A/B is not
worth shipping whatever its training score.
"""

I0 = 10000

PRODUCTS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
            "EGG", "MILK", "WOOL", "FERTILIZER")

ANIMAL_PRODUCT = {"GOOSE": "EGG", "COW": "MILK", "SHEEP": "WOOL"}

# README "Town Buildings": each shop instance consumes one of every product it
# demands every `townShopSellInterval` turns; single-product shops consume 2x.
SHOP_DEMAND = {
    "BAKERY": ("EGG", "WHEAT"),
    "PIZZA_SHOP": ("MILK", "TOMATO", "WHEAT"),
    "BRUNCH_SPOT": ("EGG", "WHEAT", "STRAWBERRY"),
    "YARN_STORE": ("WOOL",),
    "ICE_CREAM_SHOP": ("STRAWBERRY", "MILK", "WHEAT"),
    "PET_CAFE": ("CARROT",),
    "SMOOTHIE_SHOP": ("STRAWBERRY", "MILK"),
    "FARMERS_MARKET": ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY"),
}

# Both new signals ship at weight zero. They lost, and this is the record of it.
#
# Measured against the *field* (v31, econ, frontier, twocoins; 12 seeds, both
# seats, 48 games per cell), which is the number that matters -- not a duel
# against one reference:
#
#             tape-only            tape+field
#   v31       40/48  $+1,087       29/48  $   +94
#   twocoins  40/48  $+1,713       32/48  $  +537
#
# `field` costs about $1,000 a seed on both chassis. The mechanism is the
# front-run rule in market_overlay: any pressure at all drops the price we will
# accept to 5% of base, so it is a cliff, not a slope. The pipeline estimate is
# almost always non-zero -- the opponent is nearly always holding something they
# harvested -- so switching it on front-runs nearly every step and hands stock
# over at the floor. Being right about what they hold is not the same as being
# right about when it is worth pre-empting.
#
# `flow` lost too, in every arm it appeared in (worst: $-368 a seed). It is a
# residual of a residual -- inventory change minus town drain minus our own
# fills -- and it cannot see sales at the $1 floor, which the engine never adds
# to inventory.
#
# An earlier 12-seed sweep against submission 9 alone put tape+field ahead by
# $261. That was overfitting to one opponent; the field measurement reversed it.
# Tune against the field.
WEIGHTS = {"field": 0.0, "flow": 0.0, "tape": 1.0}


def _env_overrides():
    """Let the evaluation harness sweep the blend without editing code."""
    import os

    for key, var in (("field", "KG_W_FIELD"), ("flow", "KG_W_FLOW"),
                     ("tape", "KG_W_TAPE")):
        if var in os.environ:
            try:
                WEIGHTS[key] = float(os.environ[var])
            except ValueError:
                pass
    for name, var in (("FIELD_DISCOUNT", "KG_FIELD_DISCOUNT"),
                      ("FLOW_DECAY", "KG_FLOW_DECAY")):
        if var in os.environ:
            try:
                globals()[name] = float(os.environ[var])
            except ValueError:
                pass


_env_overrides()

# Standing produce is a *level*, not imminent supply: a fed herd carries dozens
# of units all season, and treating that as a flood makes the front-run rule
# fire on every step of every episode. What matters is the moment those units
# leave the tiles, so the field signal tracks the drop in standing produce --
# a harvest -- and holds it as a pipeline of goods now in the opponent's shed
# and heading for the market. PIPELINE_STEPS is how long that trip is assumed
# to take, and the pipeline is drawn down as their sales are actually observed.
PIPELINE_STEPS = 12.0
PIPELINE_DECAY = 0.97
FIELD_DISCOUNT = 1.0

# The realised-sales estimate is noisy over one step (orders partially fill, and
# units sold at the $1 floor never enter inventory at all), so smooth it.
FLOW_DECAY = 0.6


def town_drain(shops, shop_interval=4, center_interval=24):
    """Units per step the town removes, per product, at the current unlock set.

    Rates, not integers: a shop consuming one unit every four steps is 0.25 per
    step. These are only ever compared against multi-step windows.
    """
    rate = {}
    for item in PRODUCTS:
        if item != "FERTILIZER":
            rate[item] = 1.0 / center_interval  # town centre, flat all season
    for shop in shops or ():
        demand = SHOP_DEMAND.get(str(shop).upper().replace(" ", "_"))
        if not demand:
            continue
        per = (2.0 if len(demand) == 1 else 1.0) / shop_interval
        for item in demand:
            rate[item] = rate.get(item, 0.0) + per
    return rate


def tape_supply(tape, step, window, last_step=718):
    """Units the replayed schedule puts on the market over the next `window`."""
    supply = {}
    if not tape:
        return supply
    for t in range(step + 1, min(step + 1 + window, last_step + 1)):
        if not (0 <= t < len(tape)) or not isinstance(tape[t], dict):
            continue
        for order in tape[t].get("market") or []:
            if isinstance(order, list) and len(order) >= 3 and order[0] == "SELL":
                try:
                    units = int(order[2])
                except (TypeError, ValueError):
                    continue
                if units > 0:
                    supply[order[1]] = supply.get(order[1], 0) + units
    return supply


def standing_produce(farm):
    """Harvestable units sitting on a farm's tiles, per product.

    Public for both farms. A plant or a fed animal carries `yield_units`, and
    that produce has nowhere to go but the market.
    """
    total = {}
    for row in (farm or {}).get("tiles") or ():
        for tile in row or ():
            if not isinstance(tile, dict):
                continue
            try:
                units = int(tile.get("yield_units") or 0)
            except (TypeError, ValueError):
                continue
            if units <= 0:
                continue
            if tile.get("kind") == "PLANT":
                item = tile.get("crop")
            else:
                item = ANIMAL_PRODUCT.get(tile.get("animal"))
            if item:
                total[item] = total.get(item, 0) + units
    return total


class SupplyModel:
    """Per-episode estimate of what the other farm is about to sell."""

    def __init__(self):
        self.prev_inventory = None
        self.prev_step = None
        self.flow = {}            # smoothed opponent units/step, per product
        self.last_own_sales = {}
        self.prev_standing = None  # opponent's standing produce, previous step
        self.pipeline = {}         # harvested by them, not yet seen sold

    def note_own_sales(self, orders):
        """Record the SELL orders we are issuing, to subtract on the next step."""
        sales = {}
        for order in orders or ():
            if isinstance(order, list) and len(order) >= 3 and order[0] == "SELL":
                try:
                    units = int(order[2])
                except (TypeError, ValueError):
                    continue
                if units > 0:
                    sales[order[1]] = sales.get(order[1], 0) + units
        self.last_own_sales = sales

    def observe(self, inventory, shops, step, opponent_farm=None):
        """Update the measured opponent sell rate and their harvest pipeline.

        inventory(t) - inventory(t-1) = our sales + their sales - town drain,
        so their sales fall out. Sales at the floor are invisible here (the
        engine does not add a unit it sold at $1), which biases the estimate
        down exactly where the price is already worthless -- acceptable.

        Separately, a fall in their standing produce is a harvest: those units
        are now in their shed with nowhere to go but the market, so they join a
        pipeline that is drawn down again as their sales are observed.
        """
        inventory = {k: int(v) for k, v in (inventory or {}).items()}
        standing = standing_produce(opponent_farm) if opponent_farm is not None else None

        if self.prev_inventory is None or self.prev_step is None or step <= self.prev_step:
            self.prev_inventory, self.prev_step = inventory, step
            self.prev_standing = standing
            return

        gap = step - self.prev_step
        drain = town_drain(shops)
        sold = {}
        for item, now in inventory.items():
            before = self.prev_inventory.get(item)
            if before is None:
                continue
            theirs = ((now - before) + drain.get(item, 0.0) * gap
                      - self.last_own_sales.get(item, 0))
            theirs = max(0.0, theirs)
            sold[item] = theirs
            prior = self.flow.get(item, 0.0)
            self.flow[item] = FLOW_DECAY * prior + (1.0 - FLOW_DECAY) * (theirs / gap)

        if standing is not None and self.prev_standing is not None:
            for item in set(standing) | set(self.prev_standing):
                harvested = self.prev_standing.get(item, 0) - standing.get(item, 0)
                if harvested > 0:
                    self.pipeline[item] = self.pipeline.get(item, 0.0) + harvested
        for item in list(self.pipeline):
            # Anything we watched them sell has left the pipeline; the decay
            # covers produce eaten, spoiled, or sold below the floor unseen.
            left = self.pipeline[item] * (PIPELINE_DECAY ** gap) - sold.get(item, 0.0)
            if left > 0.5:
                self.pipeline[item] = left
            else:
                del self.pipeline[item]

        self.prev_inventory, self.prev_step = inventory, step
        self.prev_standing = standing
        self.last_own_sales = {}

    def pressure(self, observation, tape, window, last_step=718):
        """Units of extra supply expected on the market within `window` steps.

        This is the number the pricing layer wants: how much worse the quote is
        about to get if we keep holding. Only the glut side matters, so it is a
        one-sided estimate and never negative.
        """
        step = int(observation.get("step", 0))
        player = int(observation.get("player", 0))
        farms = observation.get("farms") or []

        out = {}

        for item, units in tape_supply(tape, step, window, last_step).items():
            out[item] = out.get(item, 0.0) + WEIGHTS["tape"] * units

        for item, rate in self.flow.items():
            if rate > 0:
                out[item] = out.get(item, 0.0) + WEIGHTS["flow"] * rate * window

        # Produce they have already harvested but not yet sold, apportioned over
        # the trip it still has to make to reach the market.
        share = min(1.0, window / PIPELINE_STEPS) * FIELD_DISCOUNT
        for item, units in self.pipeline.items():
            out[item] = out.get(item, 0.0) + WEIGHTS["field"] * units * share

        # Whether a glut actually matters is the pricing layer's call, not ours:
        # `MarketBrain.harvest` already gates on supply against I0. Report the
        # estimate raw so that with weights (1, 0, 0) this is exactly the
        # tape-only signal submission 9 shipped.
        return {item: int(round(value)) for item, value in out.items() if value >= 1}

    def distress(self, observation, opponent_farm, step):
        """Units the opponent is *compelled* to sell soon, per product.

        Unlike `pressure`, which answers "what is coming", this answers "what is
        coming whether they like it or not". Nothing is reported unless a rule
        is actually forcing the sale, so on most steps this is empty -- which is
        the whole point of it.
        """
        out = {}
        if opponent_farm is None:
            return out

        for item, units in decaying_produce(opponent_farm, int(step)).items():
            if units > 0:
                out[item] = out.get(item, 0.0) + float(units)

        # The shed is private, so crowding is only voiced when the inferred
        # pipeline is near enough the cap that overflow is being discarded.
        held = sum(self.pipeline.values())
        if held >= SHED_CAP * CROWD_FRAC:
            for item, units in self.pipeline.items():
                if units >= 1:
                    out[item] = out.get(item, 0.0) + float(units)

        return {item: int(round(v)) for item, v in out.items() if v >= 1}


# ---------------------------------------------------------------------------
# Distress: supply the opponent is *forced* to put on the market.
#
# The front-run rule in market_overlay is a cliff, not a slope -- any pressure
# at all drops the price we will accept to a few percent of base. The record
# above is that firing it on the raw pipeline estimate cost about $1,000 a seed,
# because the opponent is nearly always holding something, so the cliff fired
# nearly every step and handed stock over at the floor.
#
# The fix is not a better level estimate, it is a scarcer trigger. Pre-empting
# pays against a seller who has no choice about when to sell, and is
# self-defeating against one who does -- two agents dumping into the same hole
# split one collapsing curve. So this measures only the supply the rules
# themselves compel:
#
# * decay -- `max_lifespan_step` is a public per-tile field, and `_decay_plants`
#   removes one yield unit every two steps once `step` reaches it. Produce on a
#   tile past (or about to pass) that mark is being destroyed on a clock we can
#   read exactly, so it must be harvested and sold soon or lost. This is the
#   only distress signal that is directly observed rather than inferred.
# * crowding -- the shed holds `shedCapacity` items and end-of-day overflow is
#   *discarded*. The opponent's shed is not public, so this leans on the
#   pipeline estimate above (harvested by them, not yet seen sold) and only
#   speaks when that estimate is close enough to the cap to compel a sale.
#
# Both are deliberately one-sided and quiet: they are meant to be zero on most
# steps of most episodes, which is the property the pipeline estimate lacked.
#
# It ships OFF (`market_overlay.TUNE["aim"]`), because it lost. The record:
#
#   vs submission 13 head-to-head, 12 tune seeds   10W-1T-1L   +$275/seed  p=0.019
#   vs the field (frontier, twocoins, v31)         34/36       +$3,126/seed
#   ... where submission 13 itself scores          35/36       +$3,420/seed
#
# So it beats the reference agent by $275 a seed and loses to that same agent by
# $294 a seed once both are measured against the field. This is exactly the
# reversal recorded for the `field` weight above, from the same cause: a duel
# against one opponent is not evidence, because the two agents share a market
# and a change that merely moves money between them looks like a gain. Stacking
# it on top of the RIVAL conditioning is worse still (+$3,499 against +$3,860
# for the conditioning alone), so it is not a missing complement either.
#
# Replacing the fixed-window cliff with this one -- `aim_only`, which is what
# "target forced sellers instead of a fixed schedule" literally proposes -- is
# far worse again: 3W-0T-9L, -$797/seed, and -$1,306/seed at aim_frac 0.40.
# Whatever the fixed 4-step tape window is doing, it is carrying most of the
# value, and distress is not a substitute for it.
#
# The code is kept because the measurement is the useful part: the decay clock
# is exactly observable and the signal is correctly rare. It is the *use* of it
# -- dropping the reservation price against a forced seller -- that does not pay.
# ---------------------------------------------------------------------------

DECAY_LEAD = 24     # steps of decay clock to look ahead
SHED_CAP = 100      # configuration `shedCapacity` default
CROWD_FRAC = 0.75   # share of the cap at which the pipeline counts as forced


def decaying_produce(farm, step, lead=None):
    """Units on a farm's tiles that the decay clock is about to destroy.

    `max_lifespan_step` is public and negative when the crop never decays.
    """
    lead = DECAY_LEAD if lead is None else lead
    total = {}
    for row in (farm or {}).get("tiles") or ():
        for tile in row or ():
            if not isinstance(tile, dict) or tile.get("kind") != "PLANT":
                continue
            try:
                mls = int(tile.get("max_lifespan_step", -1))
                units = int(tile.get("yield_units") or 0)
            except (TypeError, ValueError):
                continue
            if mls < 0 or units <= 0 or step + lead < mls:
                continue
            item = tile.get("crop")
            if item:
                total[item] = total.get(item, 0) + units
    return total


def _distress_overrides():
    """Sweepable knobs for the distress signal, applied after its defaults."""
    import os

    for name, var in (("DECAY_LEAD", "KG_DECAY_LEAD"),
                      ("CROWD_FRAC", "KG_CROWD_FRAC"),
                      ("SHED_CAP", "KG_SHED_CAP")):
        if var in os.environ:
            try:
                globals()[name] = float(os.environ[var])
            except ValueError:
                pass


_distress_overrides()
