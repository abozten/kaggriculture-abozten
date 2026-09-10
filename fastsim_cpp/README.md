# fastsim_cpp — bit-exact C++ Kaggriculture simulator, patched for 1.32.7

## Provenance and licence — read before redistributing

The C++ sources are **not ours**. They are Nikita Lugovoy's public port from
[*4000x environment speedup | Kaggriculture*](https://www.kaggle.com/code/nikital7/4000x-environment-speedup-kaggriculture),
pulled with `kaggle kernels pull nikital7/4000x-environment-speedup-kaggriculture`.

**The notebook carries no licence header in the source files, and the Kaggle API
does not report a licence for the kernel.** Check the licence on the notebook
page before redistributing any of this — including before putting it in a public
repository. Using it locally as an offline testing tool is a different question
from shipping it. It is not part of any submission: the competition entry stays
pure Python.

`sim.hpp.upstream` is the unmodified file as published, kept so our patch is
auditable as a diff.

## What we changed, and why it mattered

The upstream port was validated against `kaggle-environments==1.32.6`. We run
**1.32.7**, and the port is **wrong** on that version. Reproduced with the
author's own agents and his own validation recipe:

```
FAIL replay_starter_1.txt  seed=1  first money mismatch at step 97
     cpp money=(3014, 2820)  py money=(3010, 2820)
     cpp inv=9988 9997 9995 9995 9995 9988 9995 9995 10000
     py  inv=9988 9997 9995 9995 9995 9988 9995 9995 10000
```

The signature names the cause: market inventory is identical, so the same units
changed hands, but the money differs — the units were priced differently.

`1.32.7` added a new price shape, `hinge`, and moved **CARROT, TOMATO and EGG**
onto it on the scarcity side:

| product | 1.32.6 below-side | 1.32.7 below-side |
| --- | --- | --- |
| CARROT | `log`, target 0.20 | `hinge`, target 1.00 |
| TOMATO | `linear`, target 0.40 | `hinge`, target 0.40 |
| EGG | `linear`, target 0.40 | `hinge`, target 0.40 |

`hinge` is the only shape that depends on `T` rather than on `x` alone: with
`u = x/T` it is `u + 8*max(0, u-1)^2`. Those three goods sit *below* `I0` for
most of a game, because the town eats them, so the old curve mis-prices them
constantly rather than in some rare corner.

Our patch adds `F_HINGE` and `HINGE_GAIN`, threads `T` through `shape()`, and
updates the three table rows. That is the whole change; `git diff` against
`sim.hpp.upstream` shows it.

**This is worth reporting upstream.** The author explicitly asks for divergence
reports, and anyone tuning a strategy against the unpatched port is pricing
three staples wrong.

## Validation

`validate` replays the exact actions a real Python episode emitted and checks
money and market inventory for **both players at every one of the 719 steps**.
After the patch, on 1.32.7:

```
PASS replay_starter_1.txt  seed=1     719 steps exact   final=(3425, 0)
PASS replay_starter_2.txt  seed=2     719 steps exact   final=(3512, 0)
PASS replay_starter_3.txt  seed=3     719 steps exact   final=(3710, 0)
PASS replay_main_700.txt   seed=700   719 steps exact   final=(192031, 3540)
PASS replay_main_900.txt   seed=900   719 steps exact   final=(136875, 3512)
PASS replay_main_5000.txt  seed=5000  719 steps exact   final=(188245, 3431)
```

The last three are **our own submission 10** against `starter`, so the port
reproduces our agent, not just the built-ins.

## Throughput

Measured here, single core, statically linked, `-O3 -march=native`:

```
5000 episodes in 3.224s  =  1551 eps/sec  (0.645 ms/episode)
```

Against the official Python engine on this machine (~2.5 s/episode with trivial
agents, ~6.2 s with real ones) that is roughly **4,000-9,000x**. The upstream
notebook quotes 0.18-0.30 ms on its hardware; 0.645 ms here is the same order.

For scale: the 192-game gauntlet in `eval_sub10.py` takes ~25 minutes through
Python and would take ~0.12 seconds here.

## Build and run

Needs a C++17 compiler. On this machine, MSYS2 UCRT64 GCC 16.1.0 at
`C:\msys64\ucrt64\bin`. `-static` matters on Windows: without it the binary
needs the UCRT64 runtime DLLs on `PATH` and exits 127.

```
export PATH="/c/msys64/ucrt64/bin:$PATH"
g++ -O3 -march=native -std=c++17 -static -o validate.exe validate.cpp
g++ -O3 -march=native -std=c++17 -static -o bench.exe bench.cpp

# ground truth from the real Python engine, then check the port against it
python export_trace.py --agents starter,random 1 2 3
python export_trace.py --agents ../submissions/submission_10/main.py,starter 700 900 5000
./validate.exe replay_*.txt        # must all say PASS
./bench.exe replay_main_700.txt 5000
```

`export_trace.py` carries one local fix: agent names can be filesystem paths,
which do not survive being interpolated into the output filename, so it uses a
sanitised stem.

## The catch

This runs *actions*, not agents. `validate` and `bench` replay a recorded action
tape. To search over strategies you drive `kag::Sim` from C++ and generate the
actions there — `State` is deliberately trivially copyable so a search can
snapshot and fork episodes. Our Python agents cannot be scored by this without
either reimplementing their policy in C++ or paying Python's cost per step,
which is the whole expense we are trying to avoid.

That is the real boundary: this makes *plan search* cheap, not *Python agent
evaluation*. For the latter, `../fastsim.py` drives the official interpreter
directly — 25x, bit-exact, no compiler — which is the right tool for scoring the
agents we actually submit.
