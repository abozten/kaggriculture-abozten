import importlib.util
from pathlib import Path
from collections import Counter
import json

path = Path(importlib.util.find_spec('kaggle_environments').origin).parent / 'envs/kaggriculture/kaggriculture.py'
ns = {'__file__': str(path), 'resolve_episode_seed': lambda env: env.info['seed']}
code = path.read_text().replace('from kaggle_environments.utils import resolve_episode_seed', '')
exec(compile(code, str(path), 'exec'), ns)

class Attr(dict):
    def __getattr__(self, key):
        try: return self[key]
        except KeyError: raise AttributeError(key) from None
    __setattr__ = dict.__setitem__

def get_shops(seed):
    cfg = Attr({'episodeSteps': 720})
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    ns['_initialize'](state, env)
    for t in range(719):
        for s in (0, 1):
            state[s].observation.step = t
            state[s].action = {'farmer': ['PASS']}
        ns['interpreter'](state, env)
    return state[0].observation.town['unlocked_shops']

candidates = []
for seed in range(1, 300):
    shops = get_shops(seed)
    counts = Counter(shops)
    yarn_cnt = counts.get('YARN_STORE', 0)
    early_yarn = shops[0] == 'YARN_STORE' or (len(shops) > 1 and shops[1] == 'YARN_STORE')
    wheat_egg = counts.get('BAKERY', 0) + counts.get('BRUNCH_SPOT', 0)
    dairy = counts.get('PIZZA_SHOP', 0) + counts.get('ICE_CREAM_SHOP', 0) + counts.get('SMOOTHIE_SHOP', 0)
    produce = counts.get('PET_CAFE', 0) + counts.get('FARMERS_MARKET', 0)
    
    # Classify into primary archetype
    if early_yarn or yarn_cnt >= 2:
        archetype = 'Yarn-Heavy / Early Yarn'
    elif yarn_cnt == 0 and dairy >= 4:
        archetype = 'Zero-Yarn Dairy-Heavy'
    elif yarn_cnt == 0 and wheat_egg >= 4:
        archetype = 'Zero-Yarn Wheat-Egg'
    elif yarn_cnt == 0 and produce >= 3:
        archetype = 'Zero-Yarn Produce-Heavy'
    elif yarn_cnt == 0:
        archetype = 'Zero-Yarn General'
    elif wheat_egg >= 4:
        archetype = 'Wheat & Egg Dominated'
    elif dairy >= 4:
        archetype = 'Dairy Dominated'
    elif produce >= 3:
        archetype = 'Produce Dominated'
    else:
        archetype = 'Balanced / Mixed'
        
    candidates.append({
        'seed': seed,
        'shops': shops,
        'archetype': archetype,
        'yarn_cnt': yarn_cnt,
        'early_yarn': early_yarn,
        'wheat_egg': wheat_egg,
        'dairy': dairy,
        'produce': produce,
    })

# Select 50 diverse seeds
selected = []
target_counts = {
    'Yarn-Heavy / Early Yarn': 10,
    'Zero-Yarn Dairy-Heavy': 5,
    'Zero-Yarn Wheat-Egg': 5,
    'Zero-Yarn Produce-Heavy': 5,
    'Zero-Yarn General': 5,
    'Wheat & Egg Dominated': 5,
    'Dairy Dominated': 5,
    'Produce Dominated': 5,
    'Balanced / Mixed': 5,
}

by_arch = {}
for c in candidates:
    by_arch.setdefault(c['archetype'], []).append(c)

for arch, target in target_counts.items():
    pool = by_arch.get(arch, [])
    # Sort to pick maximally diverse shop sequences
    chosen = pool[:target]
    selected.extend(chosen)
    print(f"Archetype '{arch}': selected {len(chosen)}/{target} seeds")

# If slightly under 50, pad from any archetype
if len(selected) < 50:
    for c in candidates:
        if c not in selected:
            selected.append(c)
            if len(selected) == 50: break

selected = selected[:50]
print(f"\nTotal selected seeds: {len(selected)}")

out_path = Path('scratch/seeds_50.json')
out_path.parent.mkdir(exist_ok=True)
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(selected, f, indent=2)
print(f"Saved to {out_path}")

