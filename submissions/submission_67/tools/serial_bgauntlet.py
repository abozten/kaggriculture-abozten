"""Serial Windows fallback for bgauntlet when multiprocessing pipes are denied.

    python tools/serial_bgauntlet.py OUT.jsonl CAND1,CAND2 OPP1,OPP2 N_SEEDS [seed_base]

Uses the same official interpreter, packaged agents and GPU forward path as
bgauntlet.py. Output is resumable and includes both seats for every seed.
"""
import json
import os
import sys

import torch

import train  # Import before agent builds replace sys.modules['feat'].
import bgauntlet as BG

BG._tx()  # the ViT builds' torch net, also before the builds' feat swap


def main():
    out, cands, opps, n = sys.argv[1], sys.argv[2].split(','), sys.argv[3].split(','), int(sys.argv[4])
    base = int(sys.argv[5]) if len(sys.argv) > 5 else 424243
    torch.set_num_threads(1)
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False
    seeds = [base + 104729 * i for i in range(n)]
    jobs = ([(c, o, s) for c in cands for o in opps for s in seeds] +
            [(o, c, s) for c in cands for o in opps for s in seeds])
    jobs = list(dict.fromkeys(jobs))
    done = set()
    if os.path.exists(out):
        with open(out, encoding='utf-8') as fo:
            done = {(r['a'], r['b'], r['seed']) for line in fo if (r := json.loads(line)).get('m')}
    jobs = [j for j in jobs if j not in done]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'a', encoding='utf-8', buffering=1) as fo:
        for i, job in enumerate(jobs, 1):
            row = BG._play(job, BG.Batcher(1))
            fo.write(json.dumps(row) + '\n')
            if 'error' in row:
                raise RuntimeError('%s: %s' % (job, row['error']))
            print('%d/%d %s vs %s seed=%d money=%s' % (i, len(jobs), *job, row['m']), flush=True)


if __name__ == '__main__':
    main()
