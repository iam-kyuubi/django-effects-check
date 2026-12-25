"""Does the later fix's own test pass before the change, fail on it and pass on the fix? Prints counts only. usage: prove.py <candidate id>"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path
import run

cid = sys.argv[1]
c = next(x for x in json.load(open(run.ROOT / "breaks_candidates.json", encoding="utf8")) if x["id"] == cid)
s = json.load(open(run.ROOT / "breaks_sealed.json"))[cid]
def why(t):
    """Why nothing ran, without naming tests or application code: missing packages and the first error class only."""
    m = re.findall(r"No module named '(\w+)|unrecognized arguments: (\S+)|((?:[A-Z]\w+)(?:Error|Exception|Configured))\b", t)
    return sorted({"".join(x) for x in m})[:6] + [re.sub(r"\S*test\S*", "T", l)[:160] for l in t.splitlines() if l.startswith(("ERROR:", "ImportError: Error", "E   ModuleNotFound", "E   django.core"))][:3]


repo, a = os.environ["GATE_REPO"], run.APPS[c["app"]]
res = {}
for tag, rev in (("before", c["base"]), ("change", c["head"]), ("fix", s["fix"])):
    wt = Path("/tmp/prove") / tag
    run.sh("git", "-C", repo, "worktree", "add", "--detach", "-f", str(wt), rev)
    run.sh("git", "-C", str(wt), "checkout", s["fix"], "--", *s["tests"])
    if a.get("prep"):
        run.sh("bash", "-c", a["prep"], cwd=wt)
    env = {**os.environ, **a["env"], "PYTHONPATH": os.pathsep.join([str(run.HERE), str(wt), str(wt / "src")]), "TZ": "UTC"}
    if a["settings"]:
        env["DJANGO_SETTINGS_MODULE"] = run.settings(c["app"], wt)
    x = Path("/tmp/prove") / (tag + ".xml")
    try:
        py = "/tmp/env-fix/bin/python" if tag == "fix" and Path("/tmp/env-fix").exists() else sys.executable
        r = subprocess.run([py, "-m", "pytest", "-q", "-p", "gate_select", "-p", "no:cacheprovider", "-p", "no:randomly", "-p", "no:xdist", "-o", "addopts=", "-o", "python_files=*.py",
                            "--junitxml", str(x), *[str(wt / t) for t in s["tests"]]], cwd=wt / a["cwd"], env=env, capture_output=True, text=True, errors="replace", timeout=500)
        open("/tmp/prove/log", "a").write(r.stdout[-3000:])
        if not x.exists() or r.returncode not in (0, 1):
            print(tag, "exit", r.returncode, why(r.stdout + r.stderr))
    except subprocess.TimeoutExpired:
        print(tag, "timeout")
    got = {}
    if x.exists():
        import xml.etree.ElementTree as ET
        for t in ET.parse(x).iter("testcase"):
            got[t.get("classname", "") + "::" + t.get("name")] = not any(k.tag in ("failure", "error", "skipped") for k in t)
    res[tag] = got
b, h, f = res["before"], res["change"], res["fix"]
proof = [t for t in f if f[t] and b.get(t) and h.get(t) is False]
out = run.ROOT / "out"; out.mkdir(exist_ok=True)
(out / ("prove-%s.json" % cid)).write_text(json.dumps(dict(id=cid, proven=bool(proof), n=len(proof), ran=[len(b), len(h), len(f)], passed=[sum(b.values()), sum(h.values()), sum(f.values())])))
(out / ("sealed-%s.json" % cid)).write_text(json.dumps(proof))
print(cid, "PROVEN" if proof else "no", len(proof), "ran", len(b), len(h), len(f), "passed", sum(b.values()), sum(h.values()), sum(f.values()))
