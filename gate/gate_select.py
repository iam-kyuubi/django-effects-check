import json, os, sys
if os.environ.get("GATE_ARGV"):  # some settings files switch to test mode on "manage.py test"
    sys.argv[1:] = [os.environ["GATE_ARGV"]]
def pytest_collection_modifyitems(config, items):
    p = os.environ.get("GATE_SELECT")
    if p:
        with open(p) as f:
            want = set(json.load(f))
        items[:] = [i for i in items if i.nodeid in want]
