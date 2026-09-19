"""build_dataset_splits.py: Builds disjoint TRAIN (450), TUNE (180), and FINAL (450)
seed splits balanced across all 9 town shop archetypes (1,080 seeds total).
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
    needed_per_arch = 120  # 50 train + 20 tune + 50 final
    by_arch = {a: [] for a in archetypes}
    
    batch_size = 200
    start_seed = 1
    
    print("Classifying seeds across archetypes...", flush=True)
    with ProcessPoolExecutor(max_workers=10) as executor:
        while any(len(by_arch[a]) < needed_per_arch for a in archetypes):
            seeds_to_check = list(range(start_seed, start_seed + batch_size))
            start_seed += batch_size
            
            results = executor.map(classify_seed, seeds_to_check)
            for res in results:
                arch = res['archetype']
                if len(by_arch[arch]) < needed_per_arch:
                    by_arch[arch].append(res)
                    
            status = ", ".join(f"{a[:10]}: {len(by_arch[a])}/{needed_per_arch}" for a in archetypes)
            print(f"Scanned up to seed {start_seed-1}. Progress: {status}", flush=True)

    train_split = []
    tune_split = []
    final_split = []
    
    for a in archetypes:
        pool = by_arch[a]
        train_split.extend(pool[0:50])
        tune_split.extend(pool[50:70])
        final_split.extend(pool[70:120])
        
    print(f"\nFinal split counts: TRAIN={len(train_split)}, TUNE={len(tune_split)}, FINAL={len(final_split)}")
    assert len(train_split) == 450
    assert len(tune_split) == 180
    assert len(final_split) == 450
    
    all_seeds = set(x['seed'] for x in train_split + tune_split + final_split)
    assert len(all_seeds) == 1080, "Disjointness violated!"
    
    out_file = ROOT / 'scratch' / 'dataset_splits.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump({
            'TRAIN': train_split,
            'TUNE': tune_split,
            'FINAL': final_split
        }, f, indent=2)
    print(f"Saved dataset splits successfully to {out_file}!")


if __name__ == '__main__':
    main()

