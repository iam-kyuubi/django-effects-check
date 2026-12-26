"""Run a project's whole test suite on the checkout in the current folder and save which tests passed. usage: suite.py <app> <out.json>"""
import json, os, subprocess, sys
import xml.etree.ElementTree as ET
from pathlib import Path
import run

app, out = sys.argv[1], Path(sys.argv[2])
a, wt = run.APPS[app], Path.cwd()
if a.get("prep"):
    run.sh("bash", "-c", a["prep"], cwd=wt)
env = {**os.environ, **a["env"], "PYTHONPATH": os.pathsep.join([str(run.HERE), str(wt), str(wt / "src")]), "TZ": "UTC"}
if a["settings"]:
    env["DJANGO_SETTINGS_MODULE"] = run.settings(app, wt)
x = Path("/tmp/suite.xml")
cmd = [sys.executable, "-m", "pytest", "-q", "-p", "gate_select", "-p", "no:cacheprovider", "-p", "no:randomly", "-n", "4", "-o", "addopts=", "-o", "python_files=" + a["pyfiles"],
       "--timeout", "300", "--junitxml", str(x), *a["args"]]
try:
    r = subprocess.run(cmd, cwd=wt / a["cwd"], env=env, capture_output=True, text=True, errors="replace", timeout=3000)
    code, tail = r.returncode, (r.stdout + r.stderr)[-2500:]
except subprocess.TimeoutExpired:
    code, tail = -9, "TIMEOUT"
res = {}
if x.exists() and code in (0, 1):
    for t in ET.parse(x).iter("testcase"):
        kinds = {k.tag for k in t}
        if "skipped" not in kinds:
            res[t.get("classname", "") + "::" + t.get("name")] = not kinds & {"failure", "error"}
out.write_text(json.dumps(dict(code=code, tests=res, tail=tail)))
print(app, "exit", code, "ran", len(res), "passed", sum(res.values()))
if not res:
    print(tail)
