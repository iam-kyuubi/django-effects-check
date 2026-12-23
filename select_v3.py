"""Selection for PROTOCOL-V3.md. Usage: python -I select_v3.py <folder with clones>"""
import json, pathlib, re, sys
src = pathlib.Path(__file__).with_name("select_changes.py").read_text(encoding="utf8")
ns = {}
exec(src[:src.index("out=[]")].replace("SRC=sys.argv[1]", "SRC=''"), ns)
import subprocess
APPS = ["healthchecks", "babybuddy", "django-helpdesk", "linkding", "wger", "mealie"]
FULL = {"healthchecks": "healthchecks/healthchecks", "babybuddy": "babybuddy/babybuddy", "django-helpdesk": "django-helpdesk/django-helpdesk", "linkding": "sissbruecker/linkding", "wger": "wger-project/wger", "mealie": "mealie-recipes/mealie"}
used = {c["head"] for f in ("round1/changes.json", "changes.json") for c in json.load(open(f, encoding="utf8"))}
out = []
for app in APPS:
    d = next(p for p in map(pathlib.Path, (f"{r}/{app}{s}" for r in sys.argv[1:] for s in ("/.git", ""))) if p.exists())
    git = lambda *a: subprocess.run(["git", "--git-dir", str(d), *a], capture_output=True).stdout.decode("utf8", "ignore")
    log = [l.split(" ", 2) for l in git("log", "--no-merges", "-1500", "--format=%H %cs %s", "--all").splitlines()]
    last = max(i for i, l in enumerate(log) if l[0] in used)
    k = 0
    for h, day, title in log[last + 1:]:
        par = git("rev-parse", h + "^").strip()
        fs = [f for f in git("diff", "--name-only", "--diff-filter=AMD", par, h).splitlines() if f.endswith(".py") and not ns["SKIP"].search(f)]
        fs = [f for f in fs if ns["shape"](git("show", f"{par}:{f}")) != ns["shape"](git("show", f"{h}:{f}"))]
        if not fs:
            continue
        out.append(dict(app=app, repo=FULL[app], base=par, head=h, date=day, title=title, files=fs, name=f"{app}-{k}", round="v3", kind="unseen")); k += 1
        if k == 4:
            break
json.dump(out, open("v3_set.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)
for c in out: print(c["name"], c["head"][:8], c["date"], len(c["files"]), c["title"][:80])
