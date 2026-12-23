import json, os
def pytest_collection_modifyitems(config, items):
    p = os.environ.get("GATE_SELECT")
    if p:
        want = set(json.load(open(p)))
        items[:] = [i for i in items if i.nodeid in want]
