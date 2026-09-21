import sys
sys.path.insert(0, ".")
from kaggle_environments import make
import submissions.submission_39.main as sub39
import submissions.submission_40.main as sub40

env39 = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': 1000}, debug=True)
env40 = make('kaggriculture', configuration={'episodeSteps': 720, 'seed': 1000}, debug=True)

# Step by step with V54 as opponent
# We can load V54
import other_people.v54.main as v54

env39.reset()
env40.reset()

diff_count = 0
for step in range(720):
    obs39 = env39.steps[-1][0]['observation']
    obs40 = env40.steps[-1][0]['observation']
    
    act39 = sub39.agent(obs39)
    act40 = sub40.agent(obs40)
    
    m39 = act39.get('market', [])
    m40 = act40.get('market', [])
    
    if m39 != m40 and diff_count < 25:
        diff_count += 1
        print(f"Step {step:3d} Market Diff:")
        print(f"  Sub39: {m39}")
        print(f"  Sub40: {m40}")
        
    opp_obs39 = dict(env39.steps[-1][1]['observation'], step=step, player=1)
    opp_act39 = v54.agent(opp_obs39)
    
    opp_obs40 = dict(env40.steps[-1][1]['observation'], step=step, player=1)
    opp_act40 = v54.agent(opp_obs40)
    
    env39.step([act39, opp_act39])
    env40.step([act40, opp_act40])

print(f"Total market diffs seen: {diff_count}")
print(f"Final 39: {env39.steps[-1][0].reward}, Final 40: {env40.steps[-1][0].reward}")
