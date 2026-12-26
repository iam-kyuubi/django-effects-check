"""Run one app's changes inside CI. usage: run.py <app> [index ...]"""
import ast, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = Path(os.environ.get("GATE_WORK", "/tmp/gate"))
CAP, CAPV, TMO = 250, 120, 1500
TESTY = re.compile(r"(^|/)(tests?|testing|tests?_e2e|e2e)(/|$)|(^|/)(test_[^/]*|conftest|tests)\.py$|_tests?\.py$")

APPS = {
    "healthchecks": dict(kind="django", settings="hc.settings", cwd=".", args=["hc"], pyfiles="test_*.py", env=dict(DB="sqlite", SECRET_KEY="dummy-key", GATE_ARGV="test")),
    "linkding": dict(kind="django", settings="bookmarks.settings.dev", cwd=".", args=["bookmarks/tests"], pyfiles="test_*.py", env={}, prep="mkdir -p data/assets"),
    "babybuddy": dict(kind="django", settings="babybuddy.settings.test", cwd=".", args=["api", "babybuddy", "core", "dashboard", "reports"], pyfiles="tests*.py test_*.py", env={}, prep="mkdir -p data"),
    "bugsink": dict(kind="django", settings="bugsink.settings.development", cwd=".", args=["."], pyfiles="test*.py", env=dict(SAMPLES_DIR="/tmp/event-samples")),
    "wger": dict(kind="django", settings="settings.ci old_settings", cwd=".", args=["wger"], pyfiles="test*.py", env=dict(DJANGO_MEDIA_ROOT="/tmp/wger-test"), prep="mkdir -p /tmp/wger-test"),
    "recipes": dict(kind="django", settings="recipes.test_settings", cwd=".", args=["cookbook/tests"], pyfiles="tests.py test_*.py *_tests.py", env=dict(SECRET_KEY="dummy-key")),
    "django-helpdesk": dict(kind="django", settings="tests.test_settings old_settings", cwd=".", args=["tests", "--ignore=tests/e2e"], pyfiles="test*.py", env={}),
    "mealie": dict(kind="sqlalchemy", settings="", cwd=".", args=["tests"], pyfiles="test_*.py", env=dict(PRODUCTION="false")),
    "pretix": dict(kind="django", settings="pretix.testutils.settings", cwd="src", args=[], pyfiles="test_*.py", env={}),
    "paperless-ngx": dict(kind="django", settings="paperless.settings", cwd="src", args=[], pyfiles="test_*.py", env=dict(PAPERLESS_DISABLE_DBHANDLER="true", PAPERLESS_CACHE_BACKEND="django.core.cache.backends.locmem.LocMemCache", PAPERLESS_CHANNELS_BACKEND="channels.layers.InMemoryChannelLayer", PAPERLESS_SECRET_KEY="dummy-key"), prep="mkdir -p data media consume static src/static"),
    "django-allauth": dict(kind="django", settings="tests.regular.settings tests.settings", cwd=".", args=[], pyfiles="test_*.py", env={}),
    "wagtail": dict(kind="django", settings="wagtail.test.settings", cwd=".", args=[], pyfiles="test*.py", env=dict(DATABASE_ENGINE="django.db.backends.sqlite3")),
    "lnbits": dict(kind="sqlalchemy", settings="", cwd=".", args=["tests/api", "tests/unit"], pyfiles="test_*.py", env=dict(LNBITS_DATA_FOLDER="./tests/data", LNBITS_BACKEND_WALLET_CLASS="FakeWallet", PYTHONUNBUFFERED="1", DEBUG="true")),
}


def settings(app, wt):
    """The first settings module this version has. Old versions kept them elsewhere; gate/old_settings.py covers those."""
    names = APPS[app]["settings"].split()
    return next((n for n in names if any((Path(wt) / r / (n.replace(".", "/") + e)).exists() for r in ("", "src") for e in (".py", "/__init__.py"))), names[-1] if names else "")


def sh(*a, cwd=None, check=True, **k):
    r = subprocess.run(a, cwd=cwd, capture_output=True, text=True, errors="replace", **k)
    if check and r.returncode:
        raise RuntimeError("%s\n%s" % (a, (r.stdout + r.stderr)[-1500:]))
    return r.stdout


def funcs(src):
    out = {}
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    def rec(n, pre):
        for c in ast.iter_child_nodes(n):
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)):
                first = min([c.lineno] + [d.lineno for d in c.decorator_list])
                out[pre + c.name] = (ast.dump(c), first, c.end_lineno)
            elif isinstance(c, ast.ClassDef):
                rec(c, pre + c.name + ".")
            elif isinstance(c, (ast.If, ast.Try, ast.With)):
                rec(c, pre)
    rec(tree, "")
    return out


def targets(repo, c):
    """Changed function ranges on each side. A change outside functions targets the whole file."""
    old, new, names = [], [], []
    for f in c["files"]:
        def show(rev):
            r = subprocess.run(["git", "-C", repo, "show", rev + ":" + f], capture_output=True, text=True)
            return r.stdout if r.returncode == 0 else ""
        a, b = show(c["base"]), show(c["head"])
        fa, fb = funcs(a) or {}, funcs(b) or {}
        ch = [k for k in set(fa) | set(fb) if fa.get(k, (0,))[0] != fb.get(k, (0,))[0]]
        names += ["%s:%s" % (f, k) for k in ch]
        existing = [k for k in ch if k in fa]
        old.append({"file": f, "ranges": [fa[k][1:] for k in existing] or None})
        new.append({"file": f, "ranges": [fb[k][1:] for k in ch if k in fb] or None})
    return old, new, names


def run_tests(app, wt, out, tg, select=None, vary=False, tmo=TMO):
    a = APPS[app]
    env = {**os.environ, **a["env"], "GATE_OUT": str(out), "GATE_TARGETS": str(tg), "GATE_KIND": a["kind"], "GATE_VARY": "1" if vary else "0",
           "PYTHONPATH": os.pathsep.join([str(HERE), str(wt), str(Path(wt) / "src")]), "PYTHONHASHSEED": "0", "TZ": "UTC"}
    if select:
        env["GATE_SELECT"] = str(select)
    if a["settings"]:
        env["DJANGO_SETTINGS_MODULE"] = settings(app, wt)
    if app == "lnbits":
        shutil.rmtree(Path(wt) / "tests/data", ignore_errors=True)
    cmd = [sys.executable, "-m", "pytest", "-q", "-x" if False else "-q", "-p", "gate_plugin", "-p", "gate_select", "-p", "no:cacheprovider", "-p", "no:randomly", "-p", "no:xdist",
           "--no-header", "--tb=short", "-o", "python_files=" + a["pyfiles"], "-o", "addopts=", *a["args"]]
    t = time.time()
    try:
        r = subprocess.run(cmd, cwd=Path(wt) / a["cwd"], env=env, capture_output=True, text=True, errors="replace", timeout=tmo)
        tail, code = (r.stdout + r.stderr)[-2500:], r.returncode
    except subprocess.TimeoutExpired as e:
        tail, code = "TIMEOUT", -9
    return {"code": code, "secs": round(time.time() - t, 1), "tail": tail}


def checkout(repo, c, app):
    old, new = WORK / "old", WORK / "new"
    for d, rev in ((old, c["base"]), (new, c["head"])):
        if not d.exists():
            sh("git", "-C", repo, "worktree", "add", "--detach", "-f", str(d), rev)
        else:
            sh("git", "-C", str(d), "checkout", "-f", "--detach", rev)
        sh("git", "-C", str(d), "clean", "-fdxq", "-e", "node_modules", "-e", "event-samples")
        for f in APPS[app].get("copy", []):  # ignored files the settings need
            shutil.copy(Path(APPS[app]["source"]) / f, d / f)
    if os.environ.get("GATE_TESTS") == "head":  # exploratory run: the change's own tests on both versions
        src, dst, a, b = new, old, c["head"], c["base"]
    else:
        src, dst, a, b = old, new, c["base"], c["head"]
    tree = lambda rev: {p for p in sh("git", "-C", repo, "ls-tree", "-r", "--name-only", rev).splitlines() if TESTY.search(p)}
    ta, tb = tree(a), tree(b)
    ta_l = sorted(ta)
    for i in range(0, len(ta_l), 200):
        sh("git", "-C", str(dst), "checkout", a, "--", *ta_l[i:i + 200])
    for p in tb - ta:
        (dst / p).unlink(missing_ok=True)
    if APPS[app].get("prep"):
        for d in (old, new):
            sh("bash", "-c", APPS[app]["prep"], cwd=d)
    return old, new


def pair(jobs):
    """old and new side by side (2 cores)"""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as ex:
        return list(ex.map(lambda j: run_tests(*j[0], **j[1]), jobs))


def one(repo, app, i, c, outdir):
    res = {"i": i, **{k: c[k] for k in ("app", "base", "head", "title", "files")}}
    od = outdir / ("%s-%d" % (app, i))
    od.mkdir(parents=True, exist_ok=True)
    try:
        old, new = checkout(repo, c, app)
        tO, tN, names = targets(repo, c)
        res["functions"] = names
        (od / "to.json").write_text(json.dumps(tO)); (od / "tn.json").write_text(json.dumps(tN))
        r0 = run_tests(app, old, od / "full.jsonl", od / "to.json")
        res["record"] = {k: r0[k] for k in ("code", "secs")}
        full = [json.loads(l) for l in open(od / "full.jsonl", encoding="utf8")] if (od / "full.jsonl").exists() else []
        res["full_tests"] = len(full)
        hit = [x["test"] for x in full if x["reached"]]
        res["tests_reaching"] = len(hit)
        if not full or r0["code"] not in (0, 1):
            res["record"]["tail"] = r0["tail"]
        if not hit:
            res["status"] = "no test reaches the change" if full else "tests did not run"
            return res
        step = max(1, len(hit) / CAP)
        hit = [hit[int(j * step)] for j in range(min(CAP, len(hit)))]
        (od / "sel.json").write_text(json.dumps(hit))
        vs = max(1, len(hit) / CAPV)
        (od / "selv.json").write_text(json.dumps([hit[int(j * vs)] for j in range(min(CAPV, len(hit)))]))
        t = time.time()
        runs = {}
        for n in (1, 2):
            a, b = pair([((app, old, od / f"a{n}.jsonl", od / "to.json", od / "sel.json"), {}), ((app, new, od / f"b{n}.jsonl", od / "tn.json", od / "sel.json"), {})])
            runs[f"a{n}"], runs[f"b{n}"] = a, b
        res["recorded_secs"] = round(time.time() - t, 1)
        for k, r in runs.items():
            if r["code"] not in (0, 1):
                res.setdefault("bad_runs", {})[k] = r["tail"][-1200:]
        sys.path.insert(0, str(HERE))
        import compare, rows
        fs = [od / x for x in ("a1.jsonl", "a2.jsonl", "b1.jsonl", "b2.jsonl")]
        res["recorded"] = rows.compare(fs)
        try:
            res["api_shadow"] = compare.api_shadow(fs)
        except Exception as e:
            res["api_shadow"] = {"error": repr(e)}
        if APPS[app]["kind"] == "django":
            for n in (1, 2):
                pair([((app, old, od / f"va{n}.jsonl", od / "to.json", od / "selv.json", True), {}), ((app, new, od / f"vb{n}.jsonl", od / "tn.json", od / "selv.json", True), {})])
            res["varied"] = rows.compare([od / x for x in ("va1.jsonl", "va2.jsonl", "vb1.jsonl", "vb2.jsonl")])
        res["responses"] = compare.compare(fs)["groups"]  # information only, not judged
        res["compare_secs"] = round(time.time() - t, 1)
        res["status"] = "compared" if res["recorded"]["tests"] else "new side did not run"
    except Exception as e:
        res["status"], res["error"] = "error", repr(e)[-1500:]
    return res


def main():
    app, idx = sys.argv[1], [int(x) for x in sys.argv[2:]]
    cs = [c for c in json.load(open(ROOT / "changes.json", encoding="utf8")) if c["app"] == app]
    repo, outdir = os.environ["GATE_REPO"], ROOT / "out"
    outdir.mkdir(exist_ok=True)
    for i, c in enumerate(cs):
        if idx and i not in idx:
            continue
        r = one(repo, app, i, c, outdir)
        (outdir / ("%s-%d.json" % (app, i))).write_text(json.dumps(r, indent=1, default=str))
        g = lambda k: [(x["kind"], x["place"], x["count"]) for x in r.get(k, {}).get("groups", [])]
        print(app, i, c["head"][:7], r["status"], "tests", r.get("full_tests"), "reach", r.get("tests_reaching"), "secs", r.get("record", {}).get("secs"), r.get("compare_secs"), g("recorded"), "V", g("varied"), r.get("error", ""), r.get("record", {}).get("tail", "")[-1500:], json.dumps(r.get("bad_runs", ""))[:1500], flush=True)


if __name__ == "__main__":
    main()
