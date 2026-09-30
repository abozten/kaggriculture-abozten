"""Head-only PPO for the sub 67 worker_hybrid clone, trained on-policy in closed loop.

    python rlhead.py parity --init P.pt --opp whyb=whyb.pt.main.py [--games 8]
    python rlhead.py train RUN --init P.pt --opp whyb=path/main.py:0.5 --opp vit2=path/main.py:0.5 [--hours 3]
    python rlhead.py eval RUN [--ckpt RUN/latest.pt] --init P.pt --opp ... [--seeds 32]
    python rlhead.py export RUN/latest.pt OUT/main.py --init P.pt

Policy. The learner is worker_hybrid itself (entity_bc.Model from the .pt it was exported from, weights rounded to
float16 as in the package). The transformer trunk is frozen; the unit head `u` and market head `m`/`m3` train. The
server keeps each learner turn's head inputs (trunk features) on the GPU, so an update only runs the head MLPs.
Deployment is the same package with new head weights (`export`), decoded exactly as src/agent.py does.

Decisions. The learner agent below is src/agent.py's decoder (legal mask, seed bookkeeping, same-turn sell clamp,
final dump) with sampling: a unit decision whose best legal action has probability < P_ACT is sampled from
softmax(logits / TEMP) over the legal actions; a market key whose gate log-odds b_k = logit(P(count>0)) -
logit(TAU_k) is within BAND of 0 fires with probability sigmoid(BETA b_k) (the count bucket stays the argmax). Every
other decision is the deterministic one. Log-probabilities are exact over the legal set.

Credit. Games run in groups of K on the same (seed, seat, opponent) with the weed/shop draws a function of the seed
alone (thread-safe CRN patch), so group members differ only by the learner's sampling. The advantage of a decision at
step s is the member's reward-to-go margin minus the leave-one-out mean of the other members'. PPO clip, plus KL to the
frozen BC heads on the sampled decisions.

Throughput. One server process owns the GPU and batches every pending forward (learner and packaged opponents) of all
worker processes; workers run games as threads and do only the engine, feature encoding and decoding.
"""
import argparse
import copy
import json
import math
import os
import pickle
import queue
import random
import sys
import threading
import time
import traceback

for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import multiprocessing as mp
from multiprocessing.connection import wait as mp_wait

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EBC = os.path.join(ROOT, 'experiments', 'sub67_entitybc')
# bundle layout (Colab): everything next to this file; repo layout: entity_bc in EBC, fastsim in ROOT
for _p in (ROOT, EBC, HERE):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
_SRC = next(p for p in (os.path.join(HERE, 'src'), os.path.join(EBC, 'src')) if os.path.isdir(p))
os.environ.setdefault('S67_SRC', _SRC)
os.environ.setdefault('S67_NSTYLE', '32')
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import feat as F  # noqa: E402  (bound before any build swaps sys.modules['feat'])
import agent as A  # noqa: E402  (src/agent.py: legal())

NM, NB, NV = F.NM, F.NB, F.NV
DUMP_FROM = A.DUMP_FROM
CFG = dict(K=4, P_ACT=0.75, TEMP=0.5, BETA=6.0, BAND=1.0, LR=3e-4, KL=0.05, CLIP=0.2, EPOCHS=4, MB=8192,
           TARGET_KL=0.03, GROUPS=32, SEED0=931000013)


def _cfg_from_env():
    c = dict(CFG)
    for k in c:
        if 'RL_' + k in os.environ:
            c[k] = type(c[k])(os.environ['RL_' + k])
    return c


C = _cfg_from_env()


# ============================================================ worker side

class RemoteBatcher:
    """lockstep barrier across a worker's game threads; each round goes to the server over a pipe"""

    def __init__(self, conn):
        self.cv = threading.Condition()
        self.conn = conn
        self.alive = 0
        self.pending = []

    def submit(self, req):
        with self.cv:
            slot = {'req': req, 'out': None}
            self.pending.append(slot)
            if len(self.pending) >= self.alive:
                self._run()
            while slot['out'] is None:
                self.cv.wait()
            if isinstance(slot['out'], Exception):
                raise slot['out']
            return slot['out']

    def join(self):
        with self.cv:
            self.alive += 1

    def leave(self):
        with self.cv:
            self.alive -= 1
            if self.pending and len(self.pending) >= self.alive:
                self._run()

    def _run(self):
        batch, self.pending = self.pending, []
        try:
            self.conn.send([s['req'] for s in batch])
            outs = self.conn.recv()
            for s, o in zip(batch, outs):
                s['out'] = o
        except Exception as e:
            for s in batch:
                s['out'] = e
        self.cv.notify_all()


class OppStub:
    """replaces a packaged build's numpy net: its forward goes to the server"""

    def __init__(self, batcher, name):
        self.b, self.name = batcher, name

    def forward(self, grid, g, units):
        return self.b.submit((self.name, None, 0, grid, g, units))


_TL = threading.local()
_LOAD = threading.Lock()
_CODE = {}


def crn_patch():
    """weeds and shops a function of the seed alone, per thread (as submission_67/rl/ppo.py)"""
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    if getattr(K, '_rl_crn', False):
        return
    orig = K._spawn_weeds

    def spawn(farm, board_size, weed_chance, rng):
        calls = getattr(_TL, 'calls', None)
        if calls is None:
            calls = _TL.calls = {}
        key = hash(rng.getstate())
        n = calls[key] = calls.get(key, 0) + 1
        if len(calls) > 4096:
            calls.clear(); calls[key] = n
        return orig(farm, board_size, weed_chance, random.Random(hash((key, (n - 1) % 2))))
    K._spawn_weeds = spawn
    K._rl_crn = True


def load_build(path):
    """exec a packaged main.py into a fresh namespace (compiled once per process); returns its namespace"""
    if path not in _CODE:
        with open(path, encoding='utf-8') as f:
            _CODE[path] = compile(f.read(), path, 'exec')
    ns = {}
    exec(_CODE[path], ns)
    return ns


def _softmax(z):
    e = np.exp(z - z.max())
    return e / e.sum()


class Learner:
    """src/agent.py's act() with optional sampling; records the sampled decisions for the update"""

    def __init__(self, batcher, game, style, tau, sample):
        self.b, self.game, self.style, self.sample = batcher, game, style, sample
        self.tau = np.asarray(tau, np.float64)
        self.ltau = np.log(self.tau) - np.log1p(-self.tau)
        self.rng = np.random.default_rng(hash((game['gid'], game['seed'])) % 2 ** 32)
        self.rec = []
        self.n_unit = self.n_mkt = self.dev_unit = self.dev_mkt = 0

    def __call__(self, obs):
        s = self.game['t']
        grid, g, units = F.encode(obs, self.style)
        ul, ml = self.b.submit(('L', self.game['gid'], s, grid, g, units))
        me = obs['player']
        farm = obs['farms'][me]
        invs = obs['private'].get('inventories') or []
        seeds_left = dict(obs['private'].get('seeds') or {})
        pos = [tuple(farm['farmer'])] + [tuple(p) for p in (farm.get('hands') or [])]
        acts, urec = [], []
        for u, p in enumerate(pos):
            inv = invs[u] if u < len(invs) else {}
            lg = A.legal(obs, u, p, inv, seeds_left)
            logit = ul[u].copy()
            logit[~lg] = -1e9
            k = int(logit.argmax())
            if self.sample and lg.sum() > 1:
                z = ul[u].astype(np.float64)[lg]
                if _softmax(z).max() < C['P_ACT']:
                    pt = _softmax(z / C['TEMP'])
                    j = int(self.rng.choice(len(pt), p=pt))
                    kd, k = k, int(np.flatnonzero(lg)[j])
                    self.dev_unit += k != kd
                    urec.append((u, k, float(np.log(pt[j])), np.packbits(lg)))
            a = F.token_action(k, inv)
            if a[0] == 'PLANT':
                if seeds_left.get(a[1], 0) > 0:
                    seeds_left[a[1]] -= 1
                else:
                    a = ['PASS']
            acts.append(a)
        shed = dict(obs['private'].get('shed') or {})
        for u, a in enumerate(acts):
            if tuple(pos[u]) not in F.SHED:
                continue
            inv = invs[u] if u < len(invs) else {}
            if a[0] == 'DROP':
                for it, n in (inv or {}).items():
                    shed[it] = shed.get(it, 0) + n
            elif a[0] == 'PLACE' and a[1] in F.PRODUCTS:
                shed[a[1]] = shed.get(a[1], 0) + min(int(a[2]), (inv or {}).get(a[1], 0))
        mrec = None
        if int(obs.get('step', 0) or 0) >= DUMP_FROM:
            market = [['SELL', p, int(shed[p])] for p in F.PRODUCTS if (shed.get(p, 0) or 0) > 0][:10]
        else:
            e = np.exp(ml - ml.max(1, keepdims=True))
            pr = e / e.sum(1, keepdims=True)
            fire = 1 - pr[:, 0] > self.tau                      # the build's rule, bit for bit
            if self.sample:
                pnz = np.clip(1 - pr[:, 0].astype(np.float64), 1e-9, 1 - 1e-9)
                b = np.log(pnz) - np.log1p(-pnz) - self.ltau
                act = np.abs(b) < C['BAND']
                if act.any():
                    pi = 1 / (1 + np.exp(-C['BETA'] * b))
                    draw = self.rng.random(NM) < pi
                    self.dev_mkt += int(((draw != fire) & act).sum())
                    fire = np.where(act, draw, fire)
                    lp = float(np.sum(np.where(act, np.where(fire, np.log(pi), np.log1p(-pi)), 0.0)))
                    mrec = (np.packbits(act), np.packbits(fire), lp)
            cls = np.where(fire, 1 + pr[:, 1:].argmax(1), 0)
            market = F.market_orders(cls, shed)
        if urec or mrec:
            self.rec.append((s, urec, mrec))
            self.n_unit += len(urec)
            self.n_mkt += 0 if mrec is None else int(np.unpackbits(mrec[0])[:NM].sum())
        return {'farmer': acts[0], 'hands': acts[1:], 'market': market}


def play(job, batcher, opp_paths, style, tau):
    import fastsim
    from kaggle_environments.envs.kaggriculture import kaggriculture as K
    t0 = time.time()
    ls = job['seat']
    game = {'gid': job['gid'], 't': 0, 'seed': job['seed']}
    learner = Learner(batcher, game, style, tau, sample=job.get('sample', True))

    def packaged(name):
        # the build's act() (its agent() would turn exceptions into silent PASS turns)
        with _LOAD:
            ns = load_build(opp_paths[name])
        ns['_NET'] = OppStub(batcher, name)
        return ns['act']
    agents = [None, None]
    agents[ls] = packaged(job['learner_build']) if job.get('learner_build') else learner
    agents[1 - ls] = packaged(job['opp'])
    state, env = fastsim.new_state(job['seed'], 720)
    M = np.zeros(720, np.float32)
    last = 0
    for step in range(1, 720):
        game['t'] = step
        for i, st in enumerate(state):
            obs = pickle.loads(pickle.dumps(fastsim.agent_view(state, i), pickle.HIGHEST_PROTOCOL))
            st.action = agents[i](obs)
        K.interpreter(state, env)
        state[0].observation.step = step
        f = state[0].observation.farms
        M[step] = f[ls]['money'] - f[1 - ls]['money']
        last = step
        if all(st.status != 'ACTIVE' for st in state):
            break
    M[last + 1:] = M[last]
    f = state[0].observation.farms
    return dict(job, M=M, money=[f[0]['money'], f[1]['money']], rec=learner.rec, n_unit=learner.n_unit,
                n_mkt=learner.n_mkt, dev_unit=learner.dev_unit, dev_mkt=learner.dev_mkt, secs=round(time.time() - t0, 1))


def worker_main(wid, conn, job_q, res_q, threads, opp_paths, style, tau, errlog=None):
    sys.stdout = open(os.devnull, 'w')
    sys.stderr = open(errlog, 'a', buffering=1) if errlog else sys.stdout
    try:
        crn_patch()
        batcher = RemoteBatcher(conn)

        def run():
            while True:
                job = job_q.get()
                if job is None:
                    break
                batcher.join()
                try:
                    r = play(job, batcher, opp_paths, style, tau)
                except Exception:
                    r = dict(job, error=traceback.format_exc()[-1500:])
                batcher.leave()
                res_q.put(r)

        ts = [threading.Thread(target=run, daemon=True) for _ in range(threads)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
    except BaseException:
        sys.stderr.write('%s worker %d died\n%s\n' % (time.ctime(), wid, traceback.format_exc()))
        raise


# ============================================================ server side

def _torch():
    import torch
    torch.backends.cudnn.allow_tf32 = False       # thresholds are fp32-calibrated; keep deploy numerics
    torch.backends.cuda.matmul.allow_tf32 = False
    return torch


def _round16(sd):
    torch = _torch()
    return {k: v.to(torch.float16).to(torch.float32) if v.is_floating_point() else v for k, v in sd.items()}


def load_init(pt):
    """entity_bc .pt -> (blob, Model on cuda with float16-rounded weights, as the exported package holds them)"""
    torch = _torch()
    import entity_bc as E
    blob = torch.load(pt, map_location='cpu', weights_only=False)
    model = E.Model(blob['cfg'], blob['ng'])
    model.load_state_dict(_round16(blob['net']))
    return blob, model.cuda().eval()


class OppNet:
    """a packaged build's net on the GPU (entity/hybrid builds via entity_bc.Model, ViT builds via base_bc.CloneNet)"""

    def __init__(self, weights):
        torch = _torch()
        W = dict(weights)
        heads = int(np.asarray(W.pop('heads', 8)))
        layers = len({k.split('.')[3] for k in W if k.startswith('trunk.enc.layers.')})
        c = dict(trunk='vit', d=W['trunk.pos'].shape[-1], heads=heads, layers=layers, prev=0, temporal='none', L=1)
        if 'entities' in W:
            import entity_bc as E
            c.update(entities=bool(np.asarray(W.pop('entities'))), hybrid=bool(np.asarray(W.pop('hybrid', 0))))
            self.net, self.entity = E.Model(c, W['trunk.gproj.weight'].shape[1]), True
        else:
            import base_bc as B
            self.net, self.entity = B.CloneNet(c, W['trunk.gproj.weight'].shape[1]), False
        self.net.load_state_dict({k: torch.from_numpy(np.asarray(v, np.float32)) for k, v in W.items()})
        self.net.cuda().eval()

    def __call__(self, grid, glob, ut, units):
        ul, ml, _ = self.net(grid, glob, None, None, len(grid), 1, ut, units, None)
        return ul, ml


def _batch(reqs, idx):
    torch = _torch()
    grid = torch.from_numpy(np.stack([reqs[i][3] for i in idx])).cuda()
    glob = torch.from_numpy(np.stack([reqs[i][4] for i in idx]).astype(np.float32)).cuda()
    n = [len(reqs[i][5]) for i in idx]
    units = torch.from_numpy(np.concatenate([reqs[i][5] for i in idx]).astype(np.int64)).cuda()
    ut = torch.repeat_interleave(torch.arange(len(idx)), torch.tensor(n)).cuda()
    return grid, glob, units, ut, n


class Server:
    def __init__(self, init_pt, opp_paths, run=None, ckpt=None):
        torch = _torch()
        self.torch = torch
        self.blob, self.model = load_init(init_pt)
        self.style, self.tau = int(self.blob['cfg']['style']), list(self.blob['tau'])
        self.ltau = torch.tensor(np.log(self.tau) - np.log1p(-np.asarray(self.tau)), device='cuda', dtype=torch.float32)
        for p in self.model.parameters():
            p.requires_grad_(False)
        # trainable heads, and the frozen BC heads they are regularised towards
        self.heads = torch.nn.ModuleDict(dict(u=copy.deepcopy(self.model.u), m=copy.deepcopy(self.model.m),
                                              m3=copy.deepcopy(self.model.m3)))
        for p in self.heads.parameters():
            p.requires_grad_(True)
        self.ref = torch.nn.ModuleDict(dict(u=self.model.u, m=self.model.m, m3=self.model.m3))
        self.opt = torch.optim.Adam(self.heads.parameters(), lr=C['LR'])
        self.it = 0
        path = ckpt or (os.path.join(run, 'latest.pt') if run else None)
        if path and os.path.exists(path):
            ck = torch.load(path, map_location='cuda', weights_only=False)
            self.heads.load_state_dict(ck['heads'])
            if 'opt' in ck and ckpt is None:
                self.opt.load_state_dict(ck['opt'])
            self.it = ck.get('it', 0)
        self.opps = {}
        for name, path in opp_paths.items():
            self.opps[name] = OppNet(load_build(path)['WEIGHTS'])
        self.store = {}           # gid -> {step: (zu fp16 [n, du], zm fp16 [dm])}
        self.run_dir = run
        self.busy = 0.0; self.calls = self.nreq = 0; self.t_mark = time.time()

    # ---------------------------------------------------------------- inference
    def _learner_features(self, grid, glob, ut, units):
        torch = self.torch
        m = self.model
        at, pooled, hmax, gp = m.trunk(grid, glob, ut, units)
        inv = units[:, 3:].float()
        zu = torch.cat([at, pooled[ut], gp[ut], m.eidx(units[:, 0].long().clamp(max=F.MAX_UNITS - 1)),
                        inv / 10, torch.log1p(inv)], 1)
        zm = torch.cat([pooled, hmax, gp], 1)
        return zu, zm

    def _heads(self, heads, zu, zm):
        return heads['u'](zu), heads['m3'](heads['m'](zm)).reshape(-1, NM, NB)

    def infer(self, reqs):
        torch = self.torch
        outs = [None] * len(reqs)
        groups = {}
        for i, r in enumerate(reqs):
            groups.setdefault(r[0], []).append(i)
        with torch.no_grad():
            for name, idx in groups.items():
                grid, glob, units, ut, n = _batch(reqs, idx)
                if name == 'L':
                    zu, zm = self._learner_features(grid, glob, ut, units)
                    ul, ml = self._heads(self.heads, zu, zm)
                    zu16, zm16 = zu.half(), zm.half()
                    o = 0
                    for j, i in enumerate(idx):
                        gid, s = reqs[i][1], reqs[i][2]
                        self.store.setdefault(gid, {})[s] = (zu16[o:o + n[j]], zm16[j])
                        o += n[j]
                else:
                    ul, ml = self.opps[name](grid, glob, ut, units)
                ul = ul.float().cpu().numpy()
                ml = ml.float().cpu().numpy()
                o = 0
                for j, i in enumerate(idx):
                    outs[i] = (ul[o:o + n[j]], ml[j]); o += n[j]
        return outs

    def drop(self, gid):
        self.store.pop(gid, None)

    # ---------------------------------------------------------------- learning
    def update(self, groups):
        torch = self.torch
        U = dict(z=[], lg=[], k=[], lp=[], adv=[])
        Mk = dict(z=[], act=[], fire=[], lp=[], adv=[])
        for g in groups:
            Ms = np.stack([e['M'] for e in g])
            final = Ms[:, -1]
            for i, e in enumerate(g):
                st = self.store.pop(e['gid'], {})
                for s, urec, mrec in e['rec']:
                    if s not in st:
                        continue
                    rtg = final - Ms[:, s - 1]
                    adv = float(rtg[i] - np.delete(rtg, i).mean())
                    zu, zm = st[s]
                    for u, k, lp, lgb in urec:
                        U['z'].append(zu[u]); U['lg'].append(np.unpackbits(lgb)[:NV].astype(bool))
                        U['k'].append(k); U['lp'].append(lp); U['adv'].append(adv)
                    if mrec is not None:
                        Mk['z'].append(zm); Mk['act'].append(np.unpackbits(mrec[0])[:NM].astype(bool))
                        Mk['fire'].append(np.unpackbits(mrec[1])[:NM].astype(bool)); Mk['lp'].append(mrec[2])
                        Mk['adv'].append(adv)
        info = dict(unit_decisions=len(U['k']), market_decisions=len(Mk['lp']))
        if not U['k'] and not Mk['lp']:
            return info
        cuda = lambda a, dt=None: torch.as_tensor(np.asarray(a), device='cuda', dtype=dt)  # noqa: E731
        adv_all = np.array(U['adv'] + Mk['adv'], np.float32)
        scale = float(adv_all.std()) + 1e-6
        info['adv_std'] = scale
        uz = torch.stack(U['z']).float() if U['k'] else None
        if uz is not None:
            ulg, uk = cuda(np.stack(U['lg'])), cuda(U['k'], torch.long)
            ulp, uadv = cuda(U['lp'], torch.float32), cuda(np.array(U['adv'], np.float32) / scale)
        mz = torch.stack(Mk['z']).float() if Mk['lp'] else None
        if mz is not None:
            mact, mfire = cuda(np.stack(Mk['act'])).float(), cuda(np.stack(Mk['fire']))
            mlp, madv = cuda(Mk['lp'], torch.float32), cuda(np.array(Mk['adv'], np.float32) / scale)

        def unit_terms(j):
            logits = self.heads['u'](uz[j]).masked_fill(~ulg[j], -1e9) / C['TEMP']
            logp_all = torch.log_softmax(logits, 1)
            lp = logp_all.gather(1, uk[j][:, None]).squeeze(1)
            with torch.no_grad():
                ref = torch.log_softmax(self.ref['u'](uz[j]).masked_fill(~ulg[j], -1e9) / C['TEMP'], 1)
            p = logp_all.exp()
            kl = (p * (logp_all - ref)).masked_fill(~ulg[j], 0).sum(1).mean()
            return lp, kl

        def gate_pi(heads, z):
            ml = heads['m3'](heads['m'](z)).reshape(-1, NM, NB)
            lse = torch.logsumexp(ml, 2)
            b = torch.logsumexp(ml[:, :, 1:], 2) - ml[:, :, 0] - self.ltau     # logit P(count>0) - logit tau
            return torch.sigmoid(C['BETA'] * b).clamp(1e-6, 1 - 1e-6), lse

        def market_terms(j):
            pi, _ = gate_pi(self.heads, mz[j])
            with torch.no_grad():
                p0, _ = gate_pi(self.ref, mz[j])
            a = mact[j]
            lp = (torch.where(mfire[j], torch.log(pi), torch.log1p(-pi)) * a).sum(1)
            kl = ((pi * (torch.log(pi) - torch.log(p0)) + (1 - pi) * (torch.log1p(-pi) - torch.log1p(-p0))) * a).sum(1).mean()
            return lp, kl

        def ppo(lp, old, adv):
            ratio = torch.exp(lp - old)
            return -torch.min(ratio * adv, ratio.clamp(1 - C['CLIP'], 1 + C['CLIP']) * adv).mean(), (old - lp).mean()

        nu = 0 if uz is None else len(uz)
        nmk = 0 if mz is None else len(mz)
        for ep in range(C['EPOCHS']):
            pu = torch.randperm(nu, device='cuda') if nu else None
            pm = torch.randperm(nmk, device='cuda') if nmk else None
            steps = max(math.ceil(nu / C['MB']), math.ceil(nmk / C['MB']), 1)
            kls = []
            for s in range(steps):
                loss = 0.
                if nu:
                    j = pu[s * nu // steps:(s + 1) * nu // steps]
                    lp, kl = unit_terms(j)
                    pg, akl = ppo(lp, ulp[j], uadv[j])
                    loss = loss + pg + C['KL'] * kl
                    kls.append(float(akl))
                if nmk:
                    j = pm[s * nmk // steps:(s + 1) * nmk // steps]
                    lp, kl = market_terms(j)
                    pg, akl = ppo(lp, mlp[j], madv[j])
                    loss = loss + pg + C['KL'] * kl
                    kls.append(float(akl))
                self.opt.zero_grad(); loss.backward()
                torch.nn.utils.clip_grad_norm_(self.heads.parameters(), 1.0)
                self.opt.step()
            info['approx_kl_ep%d' % ep] = round(float(np.mean(kls)), 5)
            if np.mean(kls) > C['TARGET_KL']:
                break
        with torch.no_grad():
            if nu:
                cur = self.heads['u'](uz).masked_fill(~ulg, -1e9).argmax(1)
                ref = self.ref['u'](uz).masked_fill(~ulg, -1e9).argmax(1)
                info['unit_argmax_changed'] = float((cur != ref).float().mean())
            if nmk:
                pi, _ = gate_pi(self.heads, mz)
                p0, _ = gate_pi(self.ref, mz)
                info['gate_flipped'] = float((((pi > .5) != (p0 > .5)).float() * mact).sum() / mact.sum())
        return info

    def save(self):
        torch = self.torch
        ck = dict(heads=self.heads.state_dict(), opt=self.opt.state_dict(), it=self.it, cfg=C, style=self.style)
        tmp = os.path.join(self.run_dir, 'tmp.pt')
        torch.save(ck, tmp)
        os.replace(tmp, os.path.join(self.run_dir, 'latest.pt'))
        if self.it % 10 == 0:
            torch.save(ck, os.path.join(self.run_dir, 'it%04d.pt' % self.it))


# ============================================================ orchestration

GROUP_TIMEOUT = 1800


def serve(srv, jobs_iter, n_workers, threads, opp_paths, until, on_group, max_groups=None, log=None, run_dir=None):
    ctx = mp.get_context('spawn')
    job_q, res_q = ctx.Queue(), ctx.Queue()
    conns, procs = [None] * n_workers, [None] * n_workers

    def spawn(w):
        a, b = ctx.Pipe()
        err = os.path.join(run_dir, 'worker%d.err' % w) if run_dir else None
        p = ctx.Process(target=worker_main, args=(w, b, job_q, res_q, threads, opp_paths, srv.style, srv.tau, err),
                        daemon=True)
        p.start()
        conns[w], procs[w] = a, p

    def dead(c, e):
        w = conns.index(c)
        if log:
            log.write('%s worker %d pipe error %r (exitcode %s); respawning\n' % (time.ctime(), w, e, procs[w].exitcode))
        try:
            c.close()
        except Exception:
            pass
        if procs[w].is_alive():
            procs[w].kill()
        spawn(w)

    for w in range(n_workers):
        spawn(w)
    inflight = {}
    issued = 0
    target = n_workers * threads + 2 * C['K']
    stop = False

    def top_up():
        nonlocal issued, stop
        while not stop and sum(len(v['todo']) for v in inflight.values()) < target:
            if max_groups is not None and issued >= max_groups:
                stop = True; break
            try:
                grp = next(jobs_iter)
            except StopIteration:
                stop = True; break
            inflight[grp[0]['group']] = dict(todo={j['gid'] for j in grp}, done=[], t0=time.time())
            for j in grp:
                job_q.put(j)
            issued += 1
    top_up()
    last_sweep = time.time()
    while True:
        try:
            ready = mp_wait(conns, timeout=0.05)
        except OSError:
            ready = list(conns)
        if ready:
            time.sleep(0.001)
            reqs, owners = [], []
            for c in list(conns):
                try:
                    if not c.poll():
                        continue
                    rs = c.recv()
                except (EOFError, OSError) as e:
                    dead(c, e); continue
                owners.append((c, len(rs))); reqs += rs
            if reqs:
                ti = time.time()
                outs = srv.infer(reqs)
                srv.busy += time.time() - ti; srv.calls += 1; srv.nreq += len(reqs)
                o = 0
                for c, n in owners:
                    try:
                        c.send(outs[o:o + n])
                    except (EOFError, OSError) as e:
                        dead(c, e)
                    o += n
        while True:
            try:
                r = res_q.get_nowait()
            except queue.Empty:
                break
            g = inflight.get(r['group'])
            if g is None:
                srv.drop(r['gid'])
                continue
            g['todo'].discard(r['gid']); g['done'].append(r)
            if not g['todo']:
                del inflight[r['group']]
                on_group(g['done'])
        if time.time() - last_sweep > 60:
            last_sweep = time.time()
            for k in [k for k, g in inflight.items() if time.time() - g['t0'] > GROUP_TIMEOUT]:
                g = inflight.pop(k)
                for e in g['done']:
                    srv.drop(e['gid'])
                for gid in g['todo']:
                    srv.drop(gid)
                if log:
                    log.write('%s group %s timed out, dropped\n' % (time.ctime(), k))
        if time.time() > until:
            stop = True
        top_up()
        if stop and not inflight:
            break
    for _ in range(n_workers * threads):
        job_q.put(None)
    for p in procs:
        p.join(timeout=30)


def parse_opps(specs):
    """['name=path[:weight]', ...] -> ({name: path}, {name: weight})"""
    paths, weights = {}, {}
    for s in specs:
        name, rest = s.split('=', 1)
        path, _, w = rest.rpartition(':') if rest.rpartition(':')[2].replace('.', '', 1).isdigit() else (rest, '', '1')
        paths[name], weights[name] = os.path.abspath(path), float(w)
    return paths, weights


def job_stream(start, weights, k):
    names, w = zip(*weights.items())
    g = start
    while True:
        rng = random.Random(C['SEED0'] + g)
        seed = rng.randrange(1, 2 ** 31 - 1)
        opp = rng.choices(names, w)[0]
        yield [dict(gid='%d_%d' % (g, i), group=g, seed=seed, opp=opp, seat=g % 2) for i in range(k)]
        g += 1


def train(a):
    os.makedirs(a.run, exist_ok=True)
    paths, weights = parse_opps(a.opp)
    srv = Server(a.init, paths, run=a.run)
    log = open(os.path.join(a.run, 'train.log'), 'a', buffering=1)
    mlog = open(os.path.join(a.run, 'metrics.jsonl'), 'a', buffering=1)
    eplog = open(os.path.join(a.run, 'episodes.jsonl'), 'a', buffering=1)
    json.dump(dict(cfg=C, init=os.path.abspath(a.init), opps=a.opp, workers=a.workers, threads=a.threads),
              open(os.path.join(a.run, 'config.json'), 'w'), indent=1)
    log.write('%s start it=%d workers=%d threads=%d cfg=%s\n' % (time.ctime(), srv.it, a.workers, a.threads, json.dumps(C)))
    buf, last, n_ep = [], [time.time()], [0]

    def on_group(g):
        errs = [e for e in g if 'error' in e]
        for e in g:
            eplog.write(json.dumps({k: v for k, v in e.items() if k not in ('M', 'rec')}
                                   | ({'margin': float(e['M'][-1])} if 'M' in e else {})) + '\n')
            n_ep[0] += 1
        if errs:
            log.write('%s group %d error %s\n' % (time.ctime(), g[0]['group'], errs[0]['error'][-800:]))
            for e in g:
                srv.drop(e['gid'])
            return
        buf.append(sorted(g, key=lambda e: e['gid']))
        if len(buf) >= C['GROUPS']:
            info = srv.update(buf)
            srv.it += 1
            margins = [float(e['M'][-1]) for grp in buf for e in grp]
            by = {}
            for grp in buf:
                by.setdefault(grp[0]['opp'], []).extend(float(e['M'][-1]) for e in grp)
            dt = time.time() - last[0]; last[0] = time.time()
            el = time.time() - srv.t_mark
            info.update(it=srv.it, time=time.ctime(), episodes=n_ep[0], rate_per_min=round(len(margins) / dt * 60, 1),
                        margin=round(float(np.mean(margins)), 1), win=round(float(np.mean([m > 0 for m in margins])), 3),
                        by_opp={k: round(float(np.mean(v))) for k, v in by.items()},
                        sampled_units_per_game=round(float(np.mean([e['n_unit'] for grp in buf for e in grp])), 1),
                        sampled_gates_per_game=round(float(np.mean([e['n_mkt'] for grp in buf for e in grp])), 1),
                        deviations_units_per_game=round(float(np.mean([e['dev_unit'] for grp in buf for e in grp])), 1),
                        deviations_gates_per_game=round(float(np.mean([e['dev_mkt'] for grp in buf for e in grp])), 1),
                        server_busy=round(srv.busy / el, 3), batch=round(srv.nreq / max(1, srv.calls), 1))
            srv.busy = 0.0; srv.calls = srv.nreq = 0; srv.t_mark = time.time()
            mlog.write(json.dumps(info) + '\n')
            log.write('%s it %d eps %d rate %.1f/min margin %+.0f win %.3f dev units %.1f gates %.1f kl %s changed %.4f flipped %.4f busy %.2f batch %.0f\n' % (
                time.ctime(), srv.it, n_ep[0], info['rate_per_min'], info['margin'], info['win'],
                info['deviations_units_per_game'], info['deviations_gates_per_game'], info.get('approx_kl_ep0'),
                info.get('unit_argmax_changed', 0), info.get('gate_flipped', 0), info['server_busy'], info['batch']))
            srv.save()
            buf.clear()

    start = srv.it * C['GROUPS'] + (int(time.time()) % 100000) * 1000     # fresh seeds after a resume
    serve(srv, job_stream(start, weights, C['K']), a.workers, a.threads, paths, time.time() + a.hours * 3600,
          on_group, log=log, run_dir=a.run)
    log.write('%s done it=%d\n' % (time.ctime(), srv.it))


def eval_seeds(n):
    return [int.from_bytes(__import__('hashlib').sha256(f'rlhead-eval-{i}'.encode()).digest()[:4], 'big') % 2147483646 + 1
            for i in range(n)]


def play_det(srv, a, out):
    """deterministic learner (current heads) vs every opponent, eval seeds x both seats -> rows appended to out"""
    paths, _ = parse_opps(a.opp)
    done = set()
    if os.path.exists(out):
        for line in open(out):
            r = json.loads(line)
            if 'error' not in r:
                done.add((r['opp'], r['seed'], r['seat']))
    jobs = [dict(gid='e%d_%s_%d' % (s, o, seat), group=len(done) + i, seed=s, opp=o, seat=seat, sample=False)
            for i, (s, o, seat) in enumerate((s, o, seat) for s in eval_seeds(a.seeds) for o in paths for seat in (0, 1))
            if (o, s, seat) not in done]
    rows = []
    f = open(out, 'a', buffering=1)

    def on_group(g):
        for e in g:
            srv.drop(e['gid'])
            r = {k: v for k, v in e.items() if k not in ('M', 'rec')}
            if 'M' in e:
                r['margin'] = float(e['M'][-1])
            f.write(json.dumps(r) + '\n'); rows.append(r)
    serve(srv, iter([[j] for j in jobs]), a.workers, a.threads, paths, time.time() + 10 ** 6, on_group,
          run_dir=os.path.dirname(out))
    f.close()


def evaluate(a):
    """paired eval: init heads vs checkpoint heads on the same seeds / seats / opponents"""
    paths, _ = parse_opps(a.opp)
    os.makedirs(a.run, exist_ok=True)
    base_out = os.path.join(a.run, 'eval_base_%d.jsonl' % a.seeds)
    srv = Server(a.init, paths)
    play_det(srv, a, base_out)
    ck = a.ckpt or os.path.join(a.run, 'latest.pt')
    tag = os.path.splitext(os.path.basename(ck))[0]
    srv = Server(a.init, paths, ckpt=ck)
    out = os.path.join(a.run, 'eval_%s_%d.jsonl' % (tag, a.seeds))
    play_det(srv, a, out)
    load = lambda p: {(r['opp'], r['seed'], r['seat']): r['margin'] for r in map(json.loads, open(p)) if 'margin' in r}  # noqa: E731
    b, c = load(base_out), load(out)
    summ = {}
    for opp in paths:
        by_seed = {}
        for (o, s, seat), m in c.items():
            if o == opp and (o, s, seat) in b:
                by_seed.setdefault(s, []).append((m, b[(o, s, seat)]))
        d = [np.mean([x - y for x, y in v]) for v in by_seed.values() if len(v) == 2]
        wins = sum(x > 0 for v in by_seed.values() for x, _ in v)
        bwins = sum(y > 0 for v in by_seed.values() for _, y in v)
        if len(d) >= 2:
            boot = np.random.default_rng(7).choice(d, (10000, len(d))).mean(1)
            summ[opp] = dict(seeds=len(d), delta=round(float(np.mean(d))), ci95=[round(float(x)) for x in np.quantile(boot, [.025, .975])],
                             seeds_better=int(sum(x > 0 for x in d)), seeds_worse=int(sum(x < 0 for x in d)),
                             wins=wins, base_wins=bwins, games=2 * len(d))
    res = dict(ckpt=ck, seeds=a.seeds, by_opp=summ)
    json.dump(res, open(os.path.join(a.run, 'eval_%s_%d.summary.json' % (tag, a.seeds)), 'w'), indent=1)
    print(json.dumps(res, indent=1), flush=True)


def parity(a):
    """deterministic learner through the RL decoder vs the plain packaged build of the same .pt (both nets served by the
    same server) in the same seat against the same opponent: final margins must be equal"""
    paths, _ = parse_opps(a.opp)
    assert 'self' in paths, 'parity needs --opp self=<package exported from the --init .pt>'
    srv = Server(a.init, paths)
    others = [o for o in paths if o != 'self'] or ['self']
    jobs = []
    for i in range(a.games):
        base = dict(seed=5000017 + 7919 * i, opp=others[i % len(others)], seat=i % 2, sample=False)
        jobs.append([dict(base, gid='p%d_L' % i, group=i)])
        jobs.append([dict(base, gid='p%d_R' % i, group=a.games + i, learner_build='self')])
    res = {}

    def on_group(g):
        e = g[0]
        srv.drop(e['gid'])
        res[e['gid']] = float(e['M'][-1]) if 'M' in e else e.get('error', '')[-600:]
    serve(srv, iter(jobs), a.workers, a.threads, paths, time.time() + 3600, on_group)
    ok = 0
    for i in range(a.games):
        x, y = res.get('p%d_L' % i), res.get('p%d_R' % i)
        ok += x == y
        print(i, 'rl-decoder', x, 'package', y, 'OK' if x == y else 'DIFF', flush=True)
    print('parity %d/%d' % (ok, a.games), flush=True)
    return ok == a.games


def export(a):
    torch = _torch()
    import entity_bc as E
    blob = torch.load(a.init, map_location='cpu', weights_only=False)
    ck = torch.load(a.ckpt, map_location='cpu', weights_only=False)
    net = dict(blob['net'])
    for k, v in ck['heads'].items():
        assert k in net and net[k].shape == v.shape, k
        net[k] = v.float()
    out_pt = os.path.splitext(a.out)[0] + '.pt'
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    torch.save(dict(blob, net=net), out_pt)
    E.export(out_pt, a.out, src=os.environ['S67_SRC'])
    print('exported', a.out, flush=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('train', 'eval', 'parity'):
        p = sub.add_parser(name)
        if name != 'parity':
            p.add_argument('run')
        p.add_argument('--init', required=True)
        p.add_argument('--opp', action='append', required=True, help='name=path/main.py[:weight]')
        p.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 4) - 2))
        p.add_argument('--threads', type=int, default=6)
        if name == 'train':
            p.add_argument('--hours', type=float, default=3)
        if name == 'eval':
            p.add_argument('--ckpt')
            p.add_argument('--seeds', type=int, default=32)
        if name == 'parity':
            p.add_argument('--games', type=int, default=8)
    p = sub.add_parser('export')
    p.add_argument('ckpt'); p.add_argument('out'); p.add_argument('--init', required=True)
    a = ap.parse_args()
    {'train': train, 'eval': evaluate, 'parity': parity, 'export': export}[a.cmd](a)


if __name__ == '__main__':
    mp.freeze_support()
    main()
