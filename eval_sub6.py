import time
import statistics
from kaggle_environments import make
import submissions.submission_6.main as s6
import submissions.submission_5.main as s5
import submissions.submission_4.main as s4
import submissions.submission_3.main as s3
import submissions.submission_2.main as s2

h2h_seeds = [100, 200, 300, 400]

print("=" * 60)
print("TOURNAMENT 1: Submission 6 vs Submission 3 (8 Games)")
print("=" * 60)
s6_v_s3 = 0
for s in h2h_seeds:
    envA = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envA.run([s6.agent, s3.agent])
    p0 = envA.steps[-1][0].observation.farms[0]['money']
    p1 = envA.steps[-1][0].observation.farms[1]['money']
    if p0 > p1: s6_v_s3 += 1
    print(f"Seed {s} (P0): S6=${p0:,.0f} vs S3=${p1:,.0f} -> {'S6 WIN' if p0 > p1 else 'S3 WIN'}")

    envB = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envB.run([s3.agent, s6.agent])
    p0_b = envB.steps[-1][0].observation.farms[0]['money']
    p1_b = envB.steps[-1][0].observation.farms[1]['money']
    if p1_b > p0_b: s6_v_s3 += 1
    print(f"Seed {s} (P1): S6=${p1_b:,.0f} vs S3=${p0_b:,.0f} -> {'S6 WIN' if p1_b > p0_b else 'S3 WIN'}")
print(f"--> Win Rate vs S3: {s6_v_s3}/8 ({(s6_v_s3/8)*100:.1f}%)")

print("\n" + "=" * 60)
print("TOURNAMENT 2: Submission 6 vs Submission 4 (8 Games)")
print("=" * 60)
s6_v_s4 = 0
for s in h2h_seeds:
    envA = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envA.run([s6.agent, s4.agent])
    p0 = envA.steps[-1][0].observation.farms[0]['money']
    p1 = envA.steps[-1][0].observation.farms[1]['money']
    if p0 > p1: s6_v_s4 += 1
    print(f"Seed {s} (P0): S6=${p0:,.0f} vs S4=${p1:,.0f} -> {'S6 WIN' if p0 > p1 else 'S4 WIN'}")

    envB = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envB.run([s4.agent, s6.agent])
    p0_b = envB.steps[-1][0].observation.farms[0]['money']
    p1_b = envB.steps[-1][0].observation.farms[1]['money']
    if p1_b > p0_b: s6_v_s4 += 1
    print(f"Seed {s} (P1): S6=${p1_b:,.0f} vs S4=${p0_b:,.0f} -> {'S6 WIN' if p1_b > p0_b else 'S4 WIN'}")
print(f"--> Win Rate vs S4: {s6_v_s4}/8 ({(s6_v_s4/8)*100:.1f}%)")

print("\n" + "=" * 60)
print("TOURNAMENT 3: Submission 6 vs Submission 2 (8 Games)")
print("=" * 60)
s6_v_s2 = 0
for s in h2h_seeds:
    envA = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envA.run([s6.agent, s2.agent])
    p0 = envA.steps[-1][0].observation.farms[0]['money']
    p1 = envA.steps[-1][0].observation.farms[1]['money']
    if p0 > p1: s6_v_s2 += 1
    print(f"Seed {s} (P0): S6=${p0:,.0f} vs S2=${p1:,.0f} -> {'S6 WIN' if p0 > p1 else 'S2 WIN'}")

    envB = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envB.run([s2.agent, s6.agent])
    p0_b = envB.steps[-1][0].observation.farms[0]['money']
    p1_b = envB.steps[-1][0].observation.farms[1]['money']
    if p1_b > p0_b: s6_v_s2 += 1
    print(f"Seed {s} (P1): S6=${p1_b:,.0f} vs S2=${p0_b:,.0f} -> {'S6 WIN' if p1_b > p0_b else 'S2 WIN'}")
print(f"--> Win Rate vs S2: {s6_v_s2}/8 ({(s6_v_s2/8)*100:.1f}%)")

print("\n" + "=" * 60)
print("STANDALONE 10-SEED BENCHMARK (Submission 6 vs Starter)")
print("=" * 60)
bench_seeds = [1000, 1010, 1020, 1030, 1040, 1050, 1060, 1070, 1080, 1090]
scores_s6 = []
for s in bench_seeds:
    env = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    env.run([s6.agent, 'starter'])
    m = env.steps[-1][0].observation.farms[0]['money']
    scores_s6.append(m)
    print(f"Seed {s}: ${m:,.0f}")

print("-" * 60)
print(f"Submission 6 Median Score: ${statistics.median(scores_s6):,.0f}")
print(f"Submission 6 Mean Score:   ${statistics.mean(scores_s6):,.0f}")
print(f"Distribution: {[f'${x:,.0f}' for x in sorted(scores_s6)]}")

