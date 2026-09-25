#!/usr/bin/env python3
"""Play a logged game again with our units following CP-SAT day schedules (tools/dayprobe.py).

    python tools/schedreplay.py LABOR.jsonl SCHED.jsonl MODE OUT.jsonl [procs]

Same seed, same opponent, our agent still runs live (market orders, hires). On each scheduled day
our units' commands are replaced by the schedule: each unit walks from its real position (x first,
then y) to its next job and acts at its planned turn or later (hand spawn tiles can differ). An optional shed stop PLACEs the most valuable premium item
carried. If the real unit count differs from the schedule's, that day falls back to the agent.
Reports final money and how many scheduled ops were no-ops in the replay (engine hook).
MODE: base (no schedules, parity check vs the logged game), reorder or place.
"""
import contextlib, io, json, os, sys, copy
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(HERE, '..', '..', 'submission_53', 'tools')
PREMIUM = ('MILK', 'WOOL', 'STRAWBERRY')
VALUE = {'MILK': 3, 'WOOL': 2, 'STRAWBERRY': 1}


def commands(units_sched):
    """{unit: (t0, pos0, [(start, loc, op, args)])} -> {unit: [jobs sorted by start]} (t0 kept as key 't0')."""
    return {u: dict(t0=t0, jobs=sorted(([s_, tuple(l), op, a] for s_, l, op, a in js), key=lambda j: j[0]), k=0)
            for u, (t0, p0, js) in units_sched.items()}


def step_cmd(plan, pos, hour):
    """Next command for a unit: walk from its real position to the next job, act at/after its turn."""
    jobs = plan['jobs']
    if plan['k'] >= len(jobs):
        return ['PASS'], None
    s_, loc, op, args = jobs[plan['k']]
    if tuple(pos) != loc:
        if loc[0] != pos[0]:
            return ['EAST' if loc[0] > pos[0] else 'WEST'], None
        return ['SOUTH' if loc[1] > pos[1] else 'NORTH'], None
    if hour < s_:
        return ['PASS'], None
    plan['k'] += 1
    return [op] + list(args), max(0, hour - s_)


def play(job):
    labor_path, idx, sched_path, mode = job
    sys.path.insert(0, G)
    import gauntlet
    from kaggle_environments import make
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    with open(labor_path, encoding='utf-8') as f:
        r = json.loads(f.readlines()[idx])
    seat = r['names'].index('nr4')
    sched = {}
    if mode != 'base':
        for line in open(sched_path, encoding='utf-8'):
            s = json.loads(line)
            if s['seed'] == r['seed'] and s.get(mode, {}).get('schedule'):
                sched[s['day']] = (s['freeze_hour'], commands({int(u): v for u, v in s[mode]['schedule'].items()}))
    stats = defaultdict(int)
    cur = {'farms': None, 'sched_step': set()}
    apply0 = K._apply_unit_action

    def apply(farm, private, idx_, action, board_size, day, tpd, shed_capacity=100):
        watch = cur['farms'] is not None and farm is cur['farms'][seat] and (day, idx_) in cur['sched_step']
        before = copy.deepcopy((farm['tiles'], private)) if watch else None
        res = apply0(farm, private, idx_, action, board_size, day, tpd, shed_capacity)
        if watch and isinstance(action, list) and action and action[0] not in ('PASS', 'NORTH', 'SOUTH', 'EAST', 'WEST'):
            stats['sched_ops'] += 1
            if (farm['tiles'], private) == before:
                stats['sched_noop'] += 1
                stats['noop_' + action[0]] += 1
        return res

    gauntlet._CACHE.clear()
    me = gauntlet._agent('nr4')
    them = gauntlet._agent(r['names'][1 - seat])

    def mine(obs, cfg=None):
        a = me(obs, cfg)
        step = int(obs['step']); day, hour = step // 24, step % 24
        cur['sched_step'] = set()
        F, cmds = sched.get(day, (None, None))
        if not cmds or hour < F:
            return a     # the agent's own commands until the last hand has spawned
        farm = obs['farms'][seat]
        n_units = 1 + len(farm['hands'])
        active = [u for u, c in cmds.items() if c['t0'] <= hour]
        if sorted(active) != list(range(len(active))) or len(active) != n_units:
            stats['fallback_turns'] += 1
            return a
        inv = obs['private'].get('inventories') or []
        out = []
        for u in range(n_units):
            pos = farm['farmer'] if u == 0 else farm['hands'][u - 1]
            c, late = step_cmd(cmds[u], pos, hour)
            if late:
                stats['late_ops'] += 1; stats['late_turns'] += late
            if c[0] == 'SHEDPLACE':
                carry = inv[u] if u < len(inv) else {}
                have = [(it, n) for it, n in carry.items() if it in PREMIUM and n > 0]
                c = ['PLACE', max(have, key=lambda x: VALUE[x[0]] * x[1])[0], 99] if have else ['PASS']
                stats['shed_stops'] += 1
            out.append(c)
            cur['sched_step'].add((day, u))
        if hour == 23:
            stats['unfinished'] += sum(len(c['jobs']) - c['k'] for c in cmds.values())
        a = dict(a); a['farmer'] = out[0]; a['hands'] = out[1:]
        stats['sched_turns'] += 1
        return a

    agents = [mine, them] if seat == 0 else [them, mine]
    K._apply_unit_action = apply
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            env = make('kaggriculture', configuration={'seed': r['seed'], 'episodeSteps': 720}, debug=False)
            interp0 = env.interpreter

            def interp(state, env_):
                cur['farms'] = getattr(state[0].observation, 'farms', None)
                return interp0(state, env_)
            env.interpreter = interp
            env.run(agents)
        m = [env.steps[-1][0]['observation']['farms'][i]['money'] for i in (0, 1)]
        return dict(seed=r['seed'], mode=mode, seat=seat, opp=r['names'][1 - seat], own=m[seat], rival=m[1 - seat],
                    margin=m[seat] - m[1 - seat], logged=[r['money'][seat], r['money'][1 - seat]], days=sorted(sched),
                    same_shops=list(env.steps[-1][0]['observation']['town']['unlocked_shops']) == r['shops'], **stats)
    except Exception:
        import traceback
        return dict(seed=r['seed'], mode=mode, error=traceback.format_exc()[-1200:])
    finally:
        K._apply_unit_action = apply0


if __name__ == '__main__':
    labor, sched, modes, out = sys.argv[1], sys.argv[2], sys.argv[3].split(','), sys.argv[4]
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    n = sum(1 for _ in open(labor, encoding='utf-8'))
    jobs = [(labor, i, sched, m) for m in modes for i in range(n)]
    with ProcessPoolExecutor(procs) as ex, open(out, 'w', encoding='utf-8') as fo:
        for r in ex.map(play, jobs):
            fo.write(json.dumps(r) + '\n'); fo.flush()
            print({k: v for k, v in r.items() if k != 'days'}, flush=True)
