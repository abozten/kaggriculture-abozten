#!/usr/bin/env python3
"""Replay Sub66 against all nine archived Sub62 clone/similar loss tapes."""
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
FEEDBACK = ROOT / 'submissions' / 'submission_65' / 'runs' / 'v116_clone_loss_feedback.jsonl'
REPLAY_DIR = ROOT / 'submissions' / 'submission_62' / 'runs' / 'official62' / 'losses'
AGENT = pathlib.Path(os.environ.get('SUB66_AGENT_PATH', str(ROOT / 'submissions' / 'submission_66' / 'build' / 'main.py')))
OUT = pathlib.Path(os.environ.get('SUB66_REPLAY_OUT', str(ROOT / 'submissions' / 'submission_66' / 'runs' / 'clone_loss_replays.jsonl')))


def main():
    sys.path.insert(0, str(ROOT / 'submissions' / 'submission_60' / 'tools'))
    import pinned
    source = [json.loads(line) for line in FEEDBACK.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for original in source:
        episode = int(original['episode'])
        replay = REPLAY_DIR / f'episode-{episode}-replay.json'
        payload = json.loads(replay.read_text(encoding='utf-8'))
        seat = payload['info']['TeamNames'].index('abozten')
        row = pinned.run(str(replay), seat, str(AGENT))
        row.update({'episode': episode, 'opponent': original['opponent'],
                    'sub65_margin': original['candidate_margin_v116']})
        rows.append(row)
        print(json.dumps(row), flush=True)
    OUT.write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')


if __name__ == '__main__':
    main()
