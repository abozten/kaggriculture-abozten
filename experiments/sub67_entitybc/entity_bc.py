"""Matched tile-only / worker-token BC experiment. All candidates remain experimental."""
import base64
import contextlib
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as fn

import base_bc as B

F = B.F
HERE = Path(__file__).resolve().parent
DEFAULT = dict(trunk='vit', d=256, layers=6, heads=8, prev=0,
               temporal='none', L=1, lr=5e-4, seed=0, style=0, hybrid=False)
ARMS = {'tile_vit': dict(DEFAULT, entities=False),
        'worker_vit': dict(DEFAULT, entities=True),
        'tile_hybrid': dict(DEFAULT, entities=False, hybrid=True),
        'worker_hybrid': dict(DEFAULT, entities=True, hybrid=True),
        'worker_small': dict(DEFAULT, entities=True, d=128, layers=4, heads=4)}
# Fine-tune of the live worker_hybrid (upload 56702236): `init` is set to the parent .pt path by the caller.
ARMS['worker_hybrid_ft'] = dict(ARMS['worker_hybrid'], lr=DEFAULT['lr'] / 4, epochs=4)


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding='utf-8')
    os.replace(tmp, path)


def atomic_torch(path, obj):
    tmp = str(path) + '.tmp'
    torch.save(obj, tmp)
    os.replace(tmp, path)


def guard_manifest(path, value):
    path = Path(path)
    if path.exists():
        old = json.loads(path.read_text())
        if old != value:
            raise ValueError('Run inputs changed: use a new RUN_TAG; refusing incompatible resume: ' + str(path))
    else:
        atomic_json(path, value)


class Data(B.Data):
    def __init__(self, *args, target_style=0, **kwargs):
        super().__init__(*args, **kwargs)
        # Both seats stay in the same split. Calibration and reporting never share episodes.
        self.cal_games = [(m['r0'], m['n']) for m in self.metadata
                          if m['ep'] % 40 == 0 and m['style'] == target_style]
        self.val_games = [(m['r0'], m['n']) for m in self.metadata
                          if m['ep'] % 40 == 20 and m['style'] == target_style]
        assert self.train_games and self.cal_games and self.val_games, 'Need nonempty train/calibration/validation splits'
        print('Target-style calibration / validation seat-games:', len(self.cal_games), len(self.val_games), flush=True)


class Trunk(B.Trunk):
    def __init__(self, c, ng):
        super().__init__(c, ng)
        self.entities = c['entities']
        # Also allocated (unused) in the control so every common parameter has identical initialization.
        self.eunit = nn.Embedding(F.MAX_UNITS, 16)
        self.uin = nn.Linear(16 + 2 + 2 * len(F.ITEMS), self.W)
        self.unit_type = nn.Parameter(torch.randn(1, self.W) * 0.02)
        # TransformerEncoder clones initial values; initialize each layer independently.
        for layer in self.enc.layers:
            for name, p in layer.named_parameters():
                if p.ndim > 1:
                    nn.init.xavier_uniform_(p)
                elif name.endswith('bias'):
                    nn.init.zeros_(p)
        self.hybrid = c.get('hybrid', False)
        if self.hybrid:
            cin = self.tin.in_features
            self.local1 = nn.Conv2d(cin, 64, 3, padding=1)
            self.local2 = nn.Conv2d(64, cin, 3, padding=1)

    def forward(self, grid, glob, ut, units):
        b = len(grid)
        g = grid.long()
        x = torch.cat([self.ecls(g[:, 0]).permute(0, 3, 1, 2),
                       self.eocls(g[:, self.ocls]).permute(0, 3, 1, 2),
                       grid[:, self.num_idx].float() / self.scale,
                       self.coords.expand(b, 2, 10, 10)], 1)
        gp = fn.relu(self.gproj(glob.float()))
        if self.hybrid:
            x = x + self.local2(fn.relu(self.local1(x)))
        tiles = self.tin(x.flatten(2).transpose(1, 2)) + self.pos
        tokens = torch.cat([self.gtok(gp)[:, None], tiles], 1)
        mask = None
        slots = None
        if self.entities:
            counts = torch.bincount(ut, minlength=b)
            starts = counts.cumsum(0) - counts
            slots = torch.arange(len(units), device=ut.device) - starts[ut]
            max_units = int(counts.max())
            inv = units[:, 3:].float()
            idx = units[:, 0].long().clamp(max=F.MAX_UNITS - 1)
            ux = torch.cat([self.eunit(idx), units[:, 1:3].float() / 9,
                            inv / 10, torch.log1p(inv)], 1)
            xy = units[:, 2].long() * 10 + units[:, 1].long()
            worker = self.uin(ux) + tiles[ut, xy] + self.unit_type
            padded = worker.new_zeros((b, max_units, self.W))
            padded[ut, slots] = worker
            tokens = torch.cat([tokens, padded], 1)
            mask = torch.cat([torch.zeros(b, 101, dtype=torch.bool, device=ut.device),
                              torch.arange(max_units, device=ut.device)[None] >= counts[:, None]], 1)
        out = self.ln(self.enc(tokens, src_key_padding_mask=mask))
        t = out[:, 1:101]
        h = t.transpose(1, 2).reshape(b, self.W, 10, 10)
        at = out[ut, 101 + slots] if self.entities else h[ut, :, units[:, 2].long(), units[:, 1].long()]
        return at, out[:, 0] + t.mean(1), t.amax(1), gp


class Model(nn.Module):
    def __init__(self, c, ng):
        super().__init__()
        self.c = c
        self.trunk = Trunk(c, ng)
        w = c['d']
        self.eidx = nn.Embedding(F.MAX_UNITS, 16)
        self.u = B._mlp(2 * w + 64 + 16 + 2 * len(F.ITEMS), 256, F.NV)
        self.m = nn.Sequential(nn.Linear(2 * w + 64, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU())
        self.m3 = nn.Linear(256, F.NM * F.NB)

    def forward(self, grid, glob, pm, pbag, n, length, ut, units, pul):
        assert length == 1
        at, pooled, hmax, gp = self.trunk(grid, glob, ut, units)
        inv = units[:, 3:].float()
        z = torch.cat([at, pooled[ut], gp[ut], self.eidx(units[:, 0].long().clamp(max=F.MAX_UNITS - 1)),
                       inv / 10, torch.log1p(inv)], 1)
        ul = self.u(z)
        ml = self.m3(self.m(torch.cat([pooled, hmax, gp], 1))).reshape(-1, F.NM, F.NB)
        return ul, ml, None


def amp_dtype(dev):
    return torch.bfloat16 if str(dev).startswith('cuda') and torch.cuda.is_bf16_supported() else torch.float16


def run_batch(net, d, starts, length, train):
    assert length == 1
    rows = starts
    ut, ix = d.units_of(rows)
    gr = rows.to(d.G.device)
    amp = torch.autocast('cuda', dtype=amp_dtype(d.dev)) if train and str(d.dev).startswith('cuda') else contextlib.nullcontext()
    with amp:
        ul, ml, _ = net(d.G[gr].to(d.dev), d.Gl[gr].to(d.dev), None, None,
                       len(rows), 1, ut, d.U[ix], None)
    return rows, ut, ix, ul.float(), ml.float(), None


B._run = run_batch


def evaluate(net, d, cfg, batch, calibration=False):
    old = d.val_games
    try:
        if calibration:
            d.val_games = d.cal_games
        return B.evaluate(net, d, cfg, turns_per_batch=batch, collect=calibration)
    finally:
        d.val_games = old


def train(d, name, cfg, out, provenance, epochs=12, batch=256, log_every=100):
    epochs = cfg.get('epochs', epochs)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(provenance=provenance, cfg=cfg, epochs=epochs, batch=batch, ng=d.NG,
                    games=[{k: m[k] for k in ('ep', 'seat', 'style')} for m in d.metadata])
    guard_manifest(out / (name + '.manifest.json'), manifest)
    result_path, checkpoint = out / (name + '.json'), out / (name + '.ckpt')
    if result_path.exists():
        assert (out / (name + '.pt')).exists(), 'Finished metrics without policy file'
        print(name, 'already complete', flush=True)
        return json.loads(result_path.read_text())
    log = open(out / (name + '.log'), 'a', buffering=1)

    def say(s):
        print(s, flush=True)
        log.write(s + '\n')

    torch.manual_seed(cfg['seed'])
    net = Model(cfg, d.NG).to(d.dev)
    count = sum(n for _, n in d.train_games)
    steps = math.ceil(count / batch)
    opt = torch.optim.AdamW(net.parameters(), lr=cfg['lr'], weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, cfg['lr'], total_steps=steps * epochs, pct_start=0.05)
    scaler = torch.amp.GradScaler('cuda', enabled=str(d.dev).startswith('cuda') and amp_dtype(d.dev) == torch.float16)
    history, start = [], 0
    if checkpoint.exists():
        ck = torch.load(checkpoint, map_location=d.dev, weights_only=False)
        net.load_state_dict(ck['net']); opt.load_state_dict(ck['opt']); sched.load_state_dict(ck['sched'])
        scaler.load_state_dict(ck['scaler'])
        history, start = ck['hist'], ck['epoch'] + 1
        say(f'{name}: resume at epoch {start}')
    elif cfg.get('init'):
        net.load_state_dict(torch.load(cfg['init'], map_location=d.dev, weights_only=False)['net'])
        say(f'{name}: init from {cfg["init"]}')
    precision = str(amp_dtype(d.dev)) if str(d.dev).startswith('cuda') else 'float32 (CPU)'
    say(f'{name}: {sum(p.numel() for p in net.parameters()):,} allocated parameters; {count:,} training turns; precision {precision}')
    for epoch in range(start, epochs):
        net.train()
        t0 = time.time()
        order = torch.from_numpy(B.epoch_starts(d.train_games, 1, np.random.default_rng(1000 + epoch))).to(d.dev)
        su = sm = 0.
        for i in range(steps):
            rows, _, ix, ul, ml, _ = run_batch(net, d, order[i * batch:(i + 1) * batch], 1, True)
            lu = fn.cross_entropy(ul, d.UL[ix], label_smoothing=0.02)
            lm = fn.cross_entropy(ml.reshape(-1, F.NB), d.M[rows].reshape(-1), label_smoothing=0.02)
            opt.zero_grad(set_to_none=True)
            scaler.scale(lu + .5 * lm).backward()
            scaler.unscale_(opt)
            nn.utils.clip_grad_norm_(net.parameters(), 1.)
            scale_before = scaler.get_scale()
            scaler.step(opt); scaler.update()
            if scaler.get_scale() >= scale_before:
                sched.step()
            su += lu.item(); sm += lm.item()
            if (i + 1) % log_every == 0 or i + 1 == steps:
                elapsed = time.time() - t0
                eta = elapsed / (i + 1) * (steps - i - 1)
                say(f'{name} epoch {epoch + 1}/{epochs} {i + 1}/{steps}: {min((i + 1) * batch, count) / elapsed:.0f} turns/s, epoch ETA {eta / 60:.1f} min')
        ev = evaluate(net, d, cfg, batch)
        history.append(dict(epoch=epoch, train_lu=su / steps, train_lm=sm / steps, seconds=time.time() - t0, **ev))
        atomic_torch(checkpoint, dict(net=net.state_dict(), opt=opt.state_dict(), sched=sched.state_dict(),
                                     scaler=scaler.state_dict(), hist=history, epoch=epoch))
        say(f'{name}: {json.dumps(history[-1])}')
    ev = evaluate(net, d, cfg, batch)
    cal_ev, p, t = evaluate(net, d, cfg, batch, calibration=True)
    tau = B.calibrate(p, t)
    atomic_torch(out / (name + '.pt'), dict(cfg=cfg, ng=d.NG, tau=tau, net=net.state_dict(),
                                          manifest_sha256=digest(out / (name + '.manifest.json'))))
    result = dict(name=name, cfg=cfg, final=ev, calibration=cal_ev, tau=tau, hist=history,
                  params=sum(p.numel() for p in net.parameters()), status='experimental_not_promoted')
    atomic_json(result_path, result)
    log.close()
    return result


def restyle(pt, d, style, output, batch=256):
    """copy of a finished .pt that plays `style`, with market thresholds calibrated on that style's calibration games"""
    blob = torch.load(pt, map_location=d.dev, weights_only=False)
    cfg = dict(blob['cfg'], style=style)
    net = Model(blob['cfg'], blob['ng']).to(d.dev)
    net.load_state_dict(blob['net'])
    old = d.cal_games
    try:
        d.cal_games = [(m['r0'], m['n']) for m in d.metadata if m['ep'] % 40 == 0 and m['style'] == style]
        assert d.cal_games, f'no calibration games for style {style}'
        cal_ev, p, t = evaluate(net, d, cfg, batch, calibration=True)
    finally:
        d.cal_games = old
    atomic_torch(output, dict(blob, cfg=cfg, tau=B.calibrate(p, t)))
    return cal_ev


def export(pt, output, src=None, half=True):
    src = Path(src or os.environ['S67_SRC'])
    blob = torch.load(pt, map_location='cpu', weights_only=False)
    w = {k: v.float().numpy().astype(np.float16 if half else np.float32) for k, v in blob['net'].items()}
    w['heads'] = np.array(blob['cfg']['heads'], np.float32)
    w['entities'] = np.array(int(blob['cfg']['entities']), np.float32)
    w['hybrid'] = np.array(int(blob['cfg'].get('hybrid', False)), np.float32)
    buf = io.BytesIO(); np.savez_compressed(buf, **w)
    feat = (src / 'feat.py').read_text(encoding='utf-8')
    feat = feat.replace("N_STYLE = int(__import__('os').environ.get('S67_NSTYLE', N_STYLE))", 'N_STYLE = 32')
    feat = feat.replace("OPP_DETAIL = int(__import__('os').environ.get('S67_OPP_DETAIL', '0'))", 'OPP_DETAIL = 0')
    agent = (src / 'agent.py').read_text(encoding='utf-8')
    agent = agent.replace('STYLE = 14\n', f"STYLE = {blob['cfg']['style']}\n")
    agent = agent.replace('TAU = None ', 'TAU = %r ' % blob['tau'])
    assert 'TAU = [' in agent and blob['ng'] == 184
    code = '\n'.join([
        '"""Experimental worker-token BC. Not promoted. Self-contained NumPy inference."""',
        'import base64 as _b64, io as _io, sys as _sys, types as _types', 'import numpy as _np',
        '_SRC = ' + repr({'feat': feat, 'net': (HERE / 'np_policy.py').read_text()}),
        'for _n, _s in _SRC.items():', '    _m = _types.ModuleType(_n)', '    _sys.modules[_n] = _m',
        '    exec(compile(_s, _n + ".py", "exec"), _m.__dict__)',
        '_W = _np.load(_io.BytesIO(_b64.b64decode(' + repr(base64.b64encode(buf.getvalue()).decode()) + ')))',
        'WEIGHTS = {k: _W[k].astype(_np.float32) for k in _W.files}', 'del _W', agent])
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text(code, encoding='utf-8')
    return str(output)


def parity(pt, d, count=32):
    from np_policy import NpNet
    blob = torch.load(pt, map_location='cpu', weights_only=False)
    model = Model(blob['cfg'], blob['ng']).eval()
    model.load_state_dict(blob['net'])
    w = {k: v.numpy() for k, v in blob['net'].items()}
    w.update(heads=np.array(blob['cfg']['heads']), entities=np.array(blob['cfg']['entities']),
             hybrid=np.array(blob['cfg'].get('hybrid', False)))
    exact = NpNet(w)
    packed = NpNet({k: v.astype(np.float16).astype(np.float32) for k, v in w.items()})
    available = np.concatenate([np.arange(r, r + n) for r, n in d.val_games])
    rows = available[np.linspace(0, len(available) - 1, min(count, len(available)), dtype=int)]
    report = dict(turns=len(rows), unit_max_abs=0., market_max_abs=0., half_unit_argmax_flips=0, half_market_class_flips=0)
    with torch.no_grad():
        for r in rows:
            grid, glob = d.G[r].cpu().numpy(), d.Gl[r].cpu().numpy()
            st, n = int(d.start[r]), int(d.counts[r])
            units = d.U[st:st + n].cpu().numpy()
            a, m, _ = model(torch.tensor(grid)[None], torch.tensor(glob)[None], None, None, 1, 1,
                             torch.zeros(n, dtype=torch.long), torch.tensor(units), None)
            a, m = a.numpy(), m[0].numpy()
            na, nm = exact.forward(grid, glob, units)
            ha, hm = packed.forward(grid, glob, units)
            report['unit_max_abs'] = max(report['unit_max_abs'], float(np.abs(a - na).max()))
            report['market_max_abs'] = max(report['market_max_abs'], float(np.abs(m - nm).max()))
            np.testing.assert_allclose(a, na, atol=1e-3, rtol=1e-4)
            np.testing.assert_allclose(m, nm, atol=1e-3, rtol=1e-4)
            report['half_unit_argmax_flips'] += int((a.argmax(1) != ha.argmax(1)).sum())
            def decisions(v):
                pr = np.exp(v - v.max(1, keepdims=True)); pr /= pr.sum(1, keepdims=True)
                return np.where(1 - pr[:, 0] > np.array(blob['tau']), 1 + pr[:, 1:].argmax(1), 0)
            report['half_market_class_flips'] += int((decisions(m) != decisions(hm)).sum())
    return report
