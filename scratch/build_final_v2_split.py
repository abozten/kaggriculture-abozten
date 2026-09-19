"""build_final_v2_split.py: Generates completely fresh, untouched seeds >= 5000
for FINAL_V2 split (50 seeds per archetype x 9 archetypes = 450 seeds total).
"""
import json
import importlib.util
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

ROOT = Path(__file__).resolve().parents[1]

# Engine setup
engine_path = Path(importlib.util.find_spec('kaggle_environments').origin).parent / 'envs/kaggriculture/kaggriculture.py'
ns = {'__file__': str(engine_path), 'resolve_episode_seed': lambda env: env.info['seed']}
code = engine_path.read_text().replace('from kaggle_environments.utils import resolve_episode_seed', '')
exec(compile(code, str(engine_path), 'exec'), ns)


class Attr(dict):
    def __getattr__(self, key):
        try: return self[key]
        except KeyError: raise AttributeError(key) from None
    __setattr__ = dict.__setitem__


def classify_seed(seed):
    cfg = Attr({'episodeSteps': 720})
    env = Attr(configuration=cfg, info={'seed': seed}, done=False)
    state = [Attr(observation=Attr(step=0, farms=None), status='ACTIVE', action={}, reward=0) for _ in range(2)]
    ns['_initialize'](state, env)
    for t in range(719):
        for s in (0, 1):
            state[s].observation.step = t
            state[s].action = {'farmer': ['PASS']}
        ns['interpreter'](state, env)
    shops = state[0].observation.town['unlocked_shops']
    
    counts = Counter(shops)
    yarn_cnt = counts.get('YARN_STORE', 0)
    early_yarn = shops[0] == 'YARN_STORE' or (len(shops) > 1 and shops[1] == 'YARN_STORE')
    wheat_egg = counts.get('BAKERY', 0) + counts.get('BRUNCH_SPOT', 0)
    dairy = counts.get('PIZZA_SHOP', 0) + counts.get('ICE_CREAM_SHOP', 0) + counts.get('SMOOTHIE_SHOP', 0)
    produce = counts.get('PET_CAFE', 0) + counts.get('FARMERS_MARKET', 0)
    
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
        
    return {
        'seed': seed,
        'shops': shops,
        'archetype': archetype,
        'yarn_cnt': yarn_cnt,
        'early_yarn': early_yarn,
        'wheat_egg': wheat_egg,
        'dairy': dairy,
        'produce': produce,
    }


def main():
    archetypes = [
        'Yarn-Heavy / Early Yarn',
        'Zero-Yarn Dairy-Heavy',
        'Zero-Yarn Wheat-Egg',
        'Zero-Yarn Produce-Heavy',
        'Zero-Yarn General',
        'Wheat & Egg Dominated',
        'Dairy Dominated',
        'Produce Dominated',
        'Balanced / Mixed',
    ]
    needed_per_arch = 50  # exactly 50 seeds per archetype = 450 seeds
    by_arch = {a: [] for a in archetypes}
    
    batch_size = 200
    start_seed = 5000  # Strictly >= 5000, completely untouched!
    
    print("Generating fresh FINAL_V2 seeds >= 5000...", flush=True)
    with ProcessPoolExecutor(max_workers=10) as executor:
        while any(len(by_arch[a]) < needed_per_arch for a in archetypes):
            seeds_to_check = list(range(start_seed, start_seed + batch_size))
            start_seed += batch_size
            
            results = executor.map(classify_seed, seeds_to_check)
            for res in results:
                a = res['archetype']
                if len(by_arch[a]) < needed_per_arch:
                    by_arch[a].append(res)
                    
            counts = {a: len(by_arch[a]) for a in archetypes}
            print(f"Progress (min={min(counts.values())}/{needed_per_arch}): {counts}", flush=True)
            
    final_v2 = []
    for a in archetypes:
        final_v2.extend(by_arch[a])
        
    out_file = ROOT / 'scratch' / 'final_v2_split.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(final_v2, f, indent=2)
        
    print(f"\nSuccessfully generated FINAL_V2 split ({len(final_v2)} seeds) to {out_file}!")


if __name__ == '__main__':
    main()

