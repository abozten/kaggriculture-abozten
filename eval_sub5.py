import time
import statistics
from kaggle_environments import make
import submissions.submission_5.main as s5
import submissions.submission_4.main as s4
import submissions.submission_3.main as s3

print("=" * 60)
print("1. RUNNING 10-SEED STANDALONE BENCHMARK (Submission 5 vs Starter)")
print("=" * 60)

seeds = [1000, 1010, 1020, 1030, 1040, 1050, 1060, 1070, 1080, 1090]
scores_s5 = []
latencies = []

for s in seeds:
    env = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    t0 = time.perf_counter()
    env.run([s5.agent, 'starter'])
    dt = time.perf_counter() - t0
    latencies.append((dt / 720) * 1000)
    m = env.steps[-1][0].observation.farms[0]['money']
    scores_s5.append(m)
    print(f"Seed {s}: ${m:,.0f} | Latency: {(dt/720)*1000:.2f} ms/step")

med = statistics.median(scores_s5)
mean_val = statistics.mean(scores_s5)
avg_lat = statistics.mean(latencies)

print("-" * 60)
print(f"Submission 5 Median Score: ${med:,.0f}")
print(f"Submission 5 Mean Score:   ${mean_val:,.0f}")
print(f"Average Step Latency:      {avg_lat:.2f} ms (Budget: 1,000 ms)")
print(f"Scores Distribution:       {[f'${x:,.0f}' for x in sorted(scores_s5)]}")

print("\n" + "=" * 60)
print("2. HEAD-TO-HEAD TOURNAMENT: Submission 5 vs Submission 4 (8 Games)")
print("=" * 60)

h2h_seeds = [100, 200, 300, 400]
s5_v_s4_wins = 0
s4_wins = 0
ties = 0

for s in h2h_seeds:
    # Game A: P0=S5, P1=S4
    envA = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envA.run([s5.agent, s4.agent])
    p0 = envA.steps[-1][0].observation.farms[0]['money']
    p1 = envA.steps[-1][0].observation.farms[1]['money']
    if p0 > p1: s5_v_s4_wins += 1
    elif p1 > p0: s4_wins += 1
    else: ties += 1
    print(f"Seed {s} (P0): S5=${p0:,.0f} vs S4=${p1:,.0f} -> {'S5 WIN' if p0 > p1 else ('S4 WIN' if p1 > p0 else 'TIE')}")

    # Game B: P0=S4, P1=S5
    envB = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envB.run([s4.agent, s5.agent])
    p0_b = envB.steps[-1][0].observation.farms[0]['money']
    p1_b = envB.steps[-1][0].observation.farms[1]['money']
    if p1_b > p0_b: s5_v_s4_wins += 1
    elif p0_b > p1_b: s4_wins += 1
    else: ties += 1
    print(f"Seed {s} (P1): S5=${p1_b:,.0f} vs S4=${p0_b:,.0f} -> {'S5 WIN' if p1_b > p0_b else ('S4 WIN' if p0_b > p1_b else 'TIE')}")

print(f"--> Result vs Sub4: {s5_v_s4_wins} Wins / {s4_wins} Losses / {ties} Ties ({(s5_v_s4_wins/8)*100:.1f}% Win Rate)")

print("\n" + "=" * 60)
print("3. HEAD-TO-HEAD TOURNAMENT: Submission 5 vs Submission 3 (8 Games)")
print("=" * 60)

s5_v_s3_wins = 0
s3_wins = 0
s3_ties = 0

for s in h2h_seeds:
    # Game A: P0=S5, P1=S3
    envA = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envA.run([s5.agent, s3.agent])
    p0 = envA.steps[-1][0].observation.farms[0]['money']
    p1 = envA.steps[-1][0].observation.farms[1]['money']
    if p0 > p1: s5_v_s3_wins += 1
    elif p1 > p0: s3_wins += 1
    else: s3_ties += 1
    print(f"Seed {s} (P0): S5=${p0:,.0f} vs S3=${p1:,.0f} -> {'S5 WIN' if p0 > p1 else ('S3 WIN' if p1 > p0 else 'TIE')}")

    # Game B: P0=S3, P1=S5
    envB = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': s}, debug=True)
    envB.run([s3.agent, s5.agent])
    p0_b = envB.steps[-1][0].observation.farms[0]['money']
    p1_b = envB.steps[-1][0].observation.farms[1]['money']
    if p1_b > p0_b: s5_v_s3_wins += 1
    elif p0_b > p1_b: s3_wins += 1
    else: s3_ties += 1
    print(f"Seed {s} (P1): S5=${p1_b:,.0f} vs S3=${p0_b:,.0f} -> {'S5 WIN' if p1_b > p0_b else ('S3 WIN' if p0_b > p1_b else 'TIE')}")

print(f"--> Result vs Sub3: {s5_v_s3_wins} Wins / {s3_wins} Losses / {s3_ties} Ties ({(s5_v_s3_wins/8)*100:.1f}% Win Rate)")

