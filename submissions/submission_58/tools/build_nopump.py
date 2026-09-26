import os
base='submissions/submission_58/dist/main.py';out='submissions/submission_58/build/no_pump/main.py'
s=open(base,encoding='utf-8').read();old='_PUMP_FROM, _PUMP_TO, _PUMP_MAX = 144, 710, 90';assert s.count(old)==1
s=s.replace(old,'_PUMP_FROM, _PUMP_TO, _PUMP_MAX = 711, 710, 90')
os.makedirs(os.path.dirname(out),exist_ok=True);open(out,'w',encoding='utf-8').write(s)
print(out)
