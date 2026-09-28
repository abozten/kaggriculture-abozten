"""Rebuild full replay JSONs from compact DSM tapes (scratch/dsm_bc/tapes/*.json.gz: seed + both seats' actions)
by stepping the engine; TeamNames become 'DSM' for the DSM seat(s) and 'OPP' otherwise. Games whose final
money does not match the tape are reported and skipped.

    python submissions/submission_52/tools/tape2replay.py OUT_DIR N [first=0] [workers=6]
"""
import contextlib, glob, gzip, io, json, os, sys
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
TAPES = os.path.join(ROOT, 'scratch', 'dsm_bc', 'tapes')


def one(arg):
    path, out = arg
    from kaggle_environments import make
    tape = json.load(gzip.open(path, 'rt', encoding='utf-8'))
    dest = os.path.join(out, f"episode-{tape['ep']}-replay.json")
    if os.path.exists(dest):
        return 'skip', tape['ep']
    seats = tape['dsm_seat'] if isinstance(tape['dsm_seat'], list) else [tape['dsm_seat']]
    acts = tape['actions']
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        env = make('kaggriculture', configuration={'seed': tape['seed'], 'episodeSteps': 720}, debug=False)
        env.reset()
        for t in range(1, len(acts)):
            env.step([acts[t][0], acts[t][1]])
            if env.done:
                break
    money = [env.steps[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
    if money != tape['money']:
        return 'mismatch', (tape['ep'], money, tape['money'])
    r = env.toJSON()
    r['info'] = dict(r.get('info') or {}, TeamNames=['DSM' if i in seats else 'OPP' for i in (0, 1)],
                     EpisodeId=tape['ep'], OppNames=tape['names'], seed=tape['seed'])
    json.dump(r, open(dest, 'w', encoding='utf-8'))
    return 'ok', tape['ep']


def main():
    out, n = sys.argv[1], int(sys.argv[2])
    first = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 6
    os.makedirs(out, exist_ok=True)
    paths = sorted(glob.glob(os.path.join(TAPES, '*.json.gz')), reverse=True)[first:first + n]   # newest episodes first
    with ProcessPoolExecutor(workers) as ex:
        for res in ex.map(one, [(p, out) for p in paths]):
            print(*res, flush=True)


if __name__ == '__main__':
    main()
