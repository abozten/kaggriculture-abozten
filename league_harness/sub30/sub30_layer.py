"""Final seed feasibility guard: one missing seed must not cancel all plantings."""
_SUB30_PARENT = agent
_SUB30_REPORT = {'seed_shortfall_turns': 0, 'seed_requests_deferred': 0}


def agent(observation, configuration=None):
    result = _SUB30_PARENT(observation, configuration)
    seeds = dict(observation['private']['seeds'])
    workers = [result.get('farmer', ['PASS']), *result.get('hands', [])]
    short = False
    for actor, command in enumerate(workers):
        if command[:1] != ['PLANT'] or len(command) < 2:
            continue
        crop = command[1]
        # Another worker may harvest this tile earlier in this same turn.
        # Preserve terrain decisions; enforce only the engine's seed limit.
        if seeds.get(crop, 0) > 0:
            seeds[crop] -= 1
        else:
            workers[actor] = ['PASS']
            short = True
            _SUB30_REPORT['seed_requests_deferred'] += 1
    if short:
        _SUB30_REPORT['seed_shortfall_turns'] += 1
    result['farmer'], result['hands'] = workers[0], workers[1:]
    return result


agent.telemetry = _SUB30_REPORT
agent = globals().pop('agent')
