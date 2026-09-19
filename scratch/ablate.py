import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scratch.build_test_candidate import build_candidate
from scratch.run_experiment import evaluate_candidate

components = [
    ('pump_only', dict(enable_pump=True, enable_repair=False, enable_market_opt=False, enable_seed_guard=False, enable_deposits=False)),
    ('repair_only', dict(enable_pump=False, enable_repair=True, enable_market_opt=False, enable_seed_guard=False, enable_deposits=False)),
    ('market_only', dict(enable_pump=False, enable_repair=False, enable_market_opt=True, enable_seed_guard=False, enable_deposits=False)),
    ('seed_only', dict(enable_pump=False, enable_repair=False, enable_market_opt=False, enable_seed_guard=True, enable_deposits=False)),
    ('deposit_only', dict(enable_pump=False, enable_repair=False, enable_market_opt=False, enable_seed_guard=False, enable_deposits=True)),
]

if __name__ == '__main__':
    seeds = [42, 100003, 107922, 41000000]
    opp_v94 = ROOT / 'submissions' / 'other_v94' / 'main.py'
    opp_s30 = ROOT / 'submissions' / 'submission_30' / 'main.py'

    for name, kwargs in components:
        print(f"\n==================== TESTING {name} ====================")
        cand_path = build_candidate(name, **kwargs)
        print(f"--- {name} vs other_v94 ---")
        evaluate_candidate(cand_path, opp_v94, f"{name}_vs_v94", seeds, workers=4)
        print(f"--- {name} vs submission_30 ---")
        evaluate_candidate(cand_path, opp_s30, f"{name}_vs_s30", seeds, workers=4)
