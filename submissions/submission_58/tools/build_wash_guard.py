"""Build isolated wheat-wash guards from the frozen Sub 58 source.

Run from anywhere with ``python submissions/submission_58/tools/build_wash_guard.py``.
The seat-1 version preserves the initial screen artifact. The both-seat version
is the final experimental candidate, packaged with root-level main.py only.
"""

from pathlib import Path
import tarfile


SUB = Path(__file__).resolve().parents[1]
BASE = SUB / "dist" / "main.py"
BUILD = SUB / "build"


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError(f"expected one build anchor, found {source.count(old)}: {old!r}")
    return source.replace(old, new, 1)


source = BASE.read_text(encoding="utf-8")
source = replace_once(
    source,
    "            'repairs': {},\n        }",
    "            'repairs': {},\n"
    "            'wash_hits': [],\n"
    "            'wash_rival': False,\n"
    "            'rival_money': None,\n"
    "        }",
)
anchor = "        x_t = inv - st['prev_inv'] + st['prev_buy'] - st['prev_sell'] + d_prev\n"
source = replace_once(
    source,
    anchor,
    anchor
    + "        rival_money = float(obs['farms'][1 - int(obs['player'])]['money'])\n"
    + "        prev_money = st.get('rival_money')\n"
    + "        if (prev_money is not None and step >= 145 and (step - 1) % 4 == 0\n"
    + "                and (step - 1) % 24 != 0 and st['prev_buy'] >= 40\n"
    + "                and st['prev_sell'] == 0 and abs(x_t) <= 1\n"
    + "                and 40 <= rival_money - prev_money <= 220):\n"
    + "            st['wash_hits'].append(step)\n",
)
anchor = "    st['last_step'] = step\n    st['prev_inv'] = inv\n"
source = replace_once(
    source,
    anchor,
    "    st['wash_hits'] = [t for t in st['wash_hits'] if t >= step - 48]\n"
    "    if len(st['wash_hits']) >= 4:\n"
    "        st['wash_rival'] = True\n"
    "    st['rival_money'] = float(obs['farms'][1 - int(obs['player'])]['money'])\n"
    + anchor,
)

anchor = "    if num_wheat_shops == 0:\n        return 0\n"
for name, condition, min_hits in (
    ("wash_guard", "seat == 1 and st.get('wash_rival')", 4),
    ("wash_guard_both", "st.get('wash_rival')", 4),
    ("wash_guard5", "st.get('wash_rival')", 5),
):
    candidate = replace_once(source, anchor, anchor + f"    if {condition}:\n        return 0\n")
    if min_hits != 4:
        candidate = replace_once(candidate, "if len(st['wash_hits']) >= 4:",
                                 f"if len(st['wash_hits']) >= {min_hits}:")
    path = BUILD / name / "main.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        f.write(candidate)
    print(path)

archive = BUILD / "wash_guard_both" / "submission.tar.gz"
with tarfile.open(archive, "w:gz") as tf:
    tf.add(BUILD / "wash_guard_both" / "main.py", arcname="main.py")
print(archive)

archive5 = BUILD / "wash_guard5" / "submission.tar.gz"
with tarfile.open(archive5, "w:gz") as tf:
    tf.add(BUILD / "wash_guard5" / "main.py", arcname="main.py")
print(archive5)
