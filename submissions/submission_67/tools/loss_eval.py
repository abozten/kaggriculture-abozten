"""Run a built agent against the recorded opponent on Sub 67 loss replays.

Usage: python submissions/submission_67/tools/loss_eval.py BUILD REPLAY.json [...]
Uses the official Python interpreter; the opponent is an open-loop recording.
"""
import contextlib
import gzip
import io
import json
import pickle
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'submissions' / 'submission_53' / 'tools'), str(ROOT)]
import gauntlet_fast as GF  # noqa: E402
import fastsim  # noqa: E402
from kaggle_environments.envs.kaggriculture import kaggriculture as K  # noqa: E402


def run(build, path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt', encoding='utf-8') as stream:
        rep = json.load(stream)
    seat = rep['info']['TeamNames'].index('abozten')
    state, env = fastsim.new_state(rep['info']['seed'], 720)
    agent = GF._agent(build)
    n_changed, n_unit_changed = 0, 0
    start = time.time()
    with contextlib.redirect_stderr(io.StringIO()):
        for step in range(1, len(rep['steps'])):
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, seat), pickle.HIGHEST_PROTOCOL))
            action = agent(obs)
            recorded = rep['steps'][step][seat]['action'] or {}
            n_changed += action.get('market') != recorded.get('market')
            n_unit_changed += action.get('farmer') != recorded.get('farmer') or action.get('hands') != recorded.get('hands')
            state[seat].action = action
            state[1-seat].action = rep['steps'][step][1-seat]['action'] or {}
            K.interpreter(state, env)
            state[0].observation.step = step
            if all(s.status != 'ACTIVE' for s in state):
                break
    farms = state[0].observation.farms
    return dict(episode=rep['info']['EpisodeId'], build=build, seat=seat,
                money=[int(f['money']) for f in farms],
                margin=int(farms[seat]['money']-farms[1-seat]['money']),
                recorded_margin=int(rep['rewards'][seat]-rep['rewards'][1-seat]),
                market_changed=n_changed, units_changed=n_unit_changed,
                seconds=round(time.time()-start, 1))


if __name__ == '__main__':
    build = sys.argv[1]
    for arg in sys.argv[2:]:
        print(json.dumps(run(build, Path(arg))), flush=True)
