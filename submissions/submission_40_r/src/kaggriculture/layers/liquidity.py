"""Submission 40 current layer: liquidity."""

# KAGGLE_BODY_START
def _calculate_required_liquidity(farm_tiles, shed, step):
    live_animals = 0
    for row in farm_tiles:
        for tile in row:
            if isinstance(tile, dict) and tile.get('animal'):
                live_animals += 1
    feed_need = live_animals * 25.0
    wage_need = 300.0
    seed_need = 150.0
    safety = 500.0 if step < 200 else 300.0
    return feed_need + wage_need + seed_need + safety


