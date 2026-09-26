# Whole-game sale-horizon variants of sub 62 (RACE reservation from step 192): fixed horizon or off.
import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
src = open(os.path.join(ROOT, 'submissions', 'submission_62', 'dist', 'main.py'), encoding='utf-8').read()
V = {'hz24': 'V9_RACE_DEFAULT = V9_RACE_MAX = 24', 'hz32': 'V9_RACE_DEFAULT = V9_RACE_MAX = 32',
     'hz60': 'V9_RACE_DEFAULT = V9_RACE_MAX = 60', 'hz72': 'V9_RACE_DEFAULT = V9_RACE_MAX = 72',
     'hzoff': 'V9_RACE_ITEMS = ()'}
for n, patch in V.items():
    d = os.path.join(ROOT, 'submissions', 'submission_63', 'build', n)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'main.py'), 'w', encoding='utf-8').write(src + '\n\n# sub 63 HZ probe\n' + patch + '\n')
    print('built', n)
