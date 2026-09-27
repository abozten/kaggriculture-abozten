#!/usr/bin/env python3
"""Compare Submission66 and Sub65 on recent public episodes for both active bots."""
import contextlib
import csv
import io
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUTDIR = ROOT / 'submissions' / 'submission_66' / 'runs' / 'current_ladder'
REPLAY_DIR = OUTDIR / 'replays'
OUT = OUTDIR / 'submission66_vs_sub65_latest_ladder.jsonl'
SUBMISSIONS = {
    'Sub62': ('56587416', ROOT / 'submissions' / 'submission_62' / 'dist' / 'main.py'),
    'Sub63': ('56589341', ROOT / 'submissions' / 'submission_63' / 'dist' / 'main.py'),
}
BASELINE = ROOT / 'submissions' / 'submission_65' / 'dist' / 'main.py'
CANDIDATE = ROOT / 'submissions' / 'submission_66' / 'dist' / 'main.py'
PER_SOURCE = int(os.environ.get('CURRENT_LADDER_EPISODES_PER_SOURCE', '8'))


def kaggle_env():
    env = dict(os.environ)
    for key in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy'):
        env.pop(key, None)
    return env


def cli(*args):
    result = subprocess.run(['kaggle', *map(str, args)], cwd=ROOT, env=kaggle_env(),
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(f"Kaggle command failed ({result.returncode}): {' '.join(map(str,args))}\n{result.stderr[-1000:]}")
    return result.stdout


def episode_rows(submission_id):
    output = cli('competitions', 'episodes', submission_id, '--format', 'json')
    marker = '\n\nUse "kaggle competitions replay'
    if marker in output:
        output = output.split(marker, 1)[0]
    rows = json.loads(output)
    return [r for r in rows if 'COMPLETED' in r.get('state', '')
            and 'PUBLIC' in r.get('type', '')][:PER_SOURCE]


def download_replay(episode_id):
    path = REPLAY_DIR / f'episode-{episode_id}-replay.json'
    if not path.exists():
        cli('competitions', 'replay', episode_id, '-p', REPLAY_DIR)
    if not path.exists():
        raise FileNotFoundError(path)
    return path


def leaderboard_map():
    import zipfile
    zips = sorted(OUTDIR.glob('kaggriculture*.zip'), key=lambda p: p.stat().st_mtime, reverse=True)
    result = {}
    for archive in zips:
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if not name.lower().endswith('.csv') or 'leaderboard' not in name.lower():
                    continue
                rows = csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig')))
                for row in rows:
                    for user in (row.get('TeamMemberUserNames') or '').split(','):
                        result[user.strip().lower()] = {
                            'rank': row.get('Rank'), 'team': row.get('TeamName'),
                            'rating': row.get('Score')}
                return result
    return result


def read_done():
    if not OUT.exists():
        return {}
    done = {}
    for line in OUT.read_text(encoding='utf-8').splitlines():
        if line.strip():
            row = json.loads(line)
            done[row['episode']] = row
    return done


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    REPLAY_DIR.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / 'submissions' / 'submission_60' / 'tools'))
    import pinned

    leaderboard = leaderboard_map()
    jobs = []
    for source, (submission_id, original_agent) in SUBMISSIONS.items():
        for episode in episode_rows(submission_id):
            jobs.append((source, original_agent, episode))

    done = read_done()
    with OUT.open('a', encoding='utf-8') as f:
        for i, (source, original_agent, episode) in enumerate(jobs, 1):
            episode_id = int(episode['id'])
            if episode_id in done:
                continue
            path = download_replay(episode_id)
            replay = json.loads(path.read_text(encoding='utf-8'))
            names = replay['info']['TeamNames']
            if 'abozten' not in names:
                raise RuntimeError(f'Expected abozten in episode {episode_id}: {names!r}')
            seat = names.index('abozten')
            opponent = names[1 - seat]
            opponent_info = leaderboard.get(opponent.lower(), {})
            base = pinned.run(str(path), seat, str(BASELINE))
            cand = pinned.run(str(path), seat, str(CANDIDATE))
            row = {
                'active_source': source, 'episode': episode_id,
                'created': episode.get('createTime'), 'seat': seat,
                'opponent': opponent, 'opponent_rank': opponent_info.get('rank'),
                'opponent_rating': opponent_info.get('rating'),
                'official_margin_sub62_or_63': replay['rewards'][seat] - replay['rewards'][1-seat],
                'sub65_margin_vs_pinned_actions': base['margin'],
                'sub66_margin_vs_pinned_actions': cand['margin'],
                'candidate_minus_sub65': cand['margin'] - base['margin'],
                'shops_ok': base['shops_ok'] and cand['shops_ok'],
                'tape_mode': 'recorded rival actions held fixed; diagnostic, not closed-loop ladder play',
            }
            # Verify the harness can reproduce the active agent's recorded game on
            # the first sample from each active submission before interpreting tapes.
            if not any(r.get('active_source') == source and r.get('fidelity_check') for r in done.values()):
                original = pinned.run(str(path), seat, str(original_agent))
                row['fidelity_check'] = {
                    'official_margin': row['official_margin_sub62_or_63'],
                    'replayed_margin': original['margin'],
                    'exact': original['margin'] == row['official_margin_sub62_or_63'] and original['shops_ok'],
                }
            f.write(json.dumps(row) + '\n')
            f.flush()
            done[episode_id] = row
            print(json.dumps({'index': i, 'source': source, 'episode': episode_id,
                              'opponent': opponent, 'rank': opponent_info.get('rank'),
                              'sub65': base['margin'], 'sub66': cand['margin'],
                              'delta': cand['margin'] - base['margin']}), flush=True)

    grouped = {}
    for row in done.values():
        grouped.setdefault(row['active_source'], []).append(row)
    for source, rows in grouped.items():
        valid = [r for r in rows if r.get('shops_ok')]
        cand_w = sum(r['sub66_margin_vs_pinned_actions'] > 0 for r in valid)
        base_w = sum(r['sub65_margin_vs_pinned_actions'] > 0 for r in valid)
        print(json.dumps({'summary': source, 'games': len(valid),
                          'sub65_wins_vs_tapes': base_w, 'sub66_wins_vs_tapes': cand_w,
                          'sub66_win_pct': 100*cand_w/len(valid) if valid else None,
                          'mean_margin_delta': sum(r['candidate_minus_sub65'] for r in valid)/len(valid) if valid else None,
                          'shops_ok': all(r.get('shops_ok') for r in valid)}), flush=True)


if __name__ == '__main__':
    main()
