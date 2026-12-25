"""Selection for PROTOCOL-BREAKS.md. Usage: python -I select_breaks.py <folder with bare clones>
Prints counts only. The fixes go to breaks_sealed.json, which is not opened before scoring."""
import json, re, subprocess, sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date

ns = {}
src = open("select_changes.py", encoding="utf8").read()
exec(src[:src.index("out=[]")].replace("SRC=sys.argv[1]", "SRC=''"), ns)
SKIP, shape = ns["SKIP"], ns["shape"]
FULL = {"healthchecks": "healthchecks/healthchecks", "linkding": "sissbruecker/linkding", "babybuddy": "babybuddy/babybuddy", "bugsink": "bugsink/bugsink", "wger": "wger-project/wger",
        "recipes": "TandoorRecipes/recipes", "django-helpdesk": "django-helpdesk/django-helpdesk", "mealie": "mealie-recipes/mealie", "lnbits": "lnbits/lnbits"}
FIX = re.compile(r"\b(fix(es|ed)?|regression|revert)\b", re.I)
TEST = re.compile(r"(^|/)(tests?)(/|$).*\.py$|(^|/)test_[^/]*\.py$|_tests?\.py$|(^|/)tests\.py$")
E2E = re.compile(r"e2e")


def mk(app):
    d = sys.argv[1] + "/" + app
    git = lambda *a: subprocess.run(["git", "--git-dir", d, *a], capture_output=True).stdout.decode("utf8", "ignore")
    shallow = set(open(d + "/shallow").read().split()) if __import__("os").path.exists(d + "/shallow") else set()
    code = lambda a, b: [f for f in git("diff", "--name-only", "--no-renames", "--diff-filter=AMD", a, b).splitlines() if f.endswith(".py") and not SKIP.search(f) and not TEST.search(f)]
    assert git("rev-parse", "HEAD").strip(), app + ": no clone"
    out, seen, stat = [], set(), Counter()
    for l in git("log", "--no-merges", "--format=%H %cs %s").splitlines():
        h, day, title = l.split(" ", 2)
        if not FIX.search(title) or h in shallow:
            continue
        stat["fix"] += 1
        fs = code(h + "^", h)
        tests = [f for f in git("diff", "--name-only", "--diff-filter=AM", h + "^", h).splitlines() if TEST.search(f) and not E2E.search(f)]
        if not 1 <= len(fs) <= 3 or not tests:
            continue
        stat["with tests"] += 1
        who = Counter()
        for f in fs:
            rng = [(int(m[1]), int(m[2] or 1)) for m in re.finditer(r"^@@ -(\d+)(?:,(\d+))? ", git("diff", "-U0", "--no-renames", h + "^", h, "--", f), re.M)]
            rng = ["-L%d,+%d" % r for r in rng if r[1]]
            if rng:
                cur = None
                for b in git("blame", "-w", "--porcelain", *rng, h + "^", "--", f).splitlines():
                    if re.match(r"[0-9a-f]{40} ", b):
                        cur = b[:40]
                    elif b.startswith("\t") and b.strip() and not b.strip().startswith("#"):
                        who[cur] += 1
        if not who:
            continue
        b, n = who.most_common(1)[0]
        if n * 2 < sum(who.values()) or b in shallow or b in seen:
            continue
        stat["blamed"] += 1
        meta = git("log", "-1", "--format=%P|%cs|%s", b).strip().split("|", 2)
        if " " in meta[0] or not meta[0] or (date.fromisoformat(day) - date.fromisoformat(meta[1])).days > 180:
            continue
        bf = code(meta[0], b)
        num = [x.split("\t") for x in git("diff", "--numstat", "--no-renames", meta[0], b, "--", *bf).splitlines()] if bf else []
        if not 1 <= len(bf) <= 8 or sum(int(x[0]) + int(x[1]) for x in num) > 400 or not sum(int(x[1]) for x in num):
            continue
        if all(shape(git("show", f"{meta[0]}:{f}")) == shape(git("show", f"{b}:{f}")) for f in bf):
            continue
        seen.add(b)
        out.append((dict(app=app, repo=FULL[app], base=meta[0], head=b, date=meta[1], title=meta[2], files=bf), dict(fix=h, tests=tests)))
    return app, stat, out


with ThreadPoolExecutor(4) as ex:
    res = list(ex.map(mk, sys.argv[2:] or FULL))
pub, sealed = [], {}
for app, stat, out in res:
    print(app, dict(stat), "candidates", len(out))
    out.sort(key=lambda x: x[0]["date"], reverse=True)
    for i, (c, s) in enumerate(out):
        c["id"] = f"{app}-{i}"
        pub.append(c); sealed[c["id"]] = s
json.dump(pub, open("breaks_candidates.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)
json.dump(sealed, open("breaks_sealed.json", "w", encoding="utf8"))
print(len(pub), "candidates")
