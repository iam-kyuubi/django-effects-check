"""Run the probes of one app on both versions and report one finding per probe. usage: probe.py <app> [name ...]
A probe file is probes/<round>-<app>-<i>.py; its first line is `# dir: <folder of the app's tests it lives in>`."""
import ast
import difflib, functools, json, os, re, shutil, subprocess, sys, time, types
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import run

HERE, ROOT = run.HERE, run.ROOT
TICK = True
REINSTALL = {"bugsink": "requirements.txt"}


def executable(path):
    try:
        todo, out = [compile(Path(path).read_text(encoding="utf8"), "x", "exec")], set()
    except (SyntaxError, FileNotFoundError):
        return set()
    while todo:
        c = todo.pop()
        out |= {l for _, _, l in c.co_lines() if l}
        todo += [x for x in c.co_consts if isinstance(x, types.CodeType)]
    return out


def inside(path):
    """Lines inside function bodies. The rest runs when the module loads, before any probe, so no probe can reach it."""
    out = set()
    if not path.exists():
        return out
    for n in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out |= set(range(n.body[0].lineno, n.end_lineno + 1))
    return out


def changed_lines(repo, c, old, new):
    """Changed lines that hold code, per side. Template changes have no Python lines and are listed apart."""
    o, n, other, f = {}, {}, [], None
    for l in run.sh("git", "-C", repo, "diff", "-U0", c["base"], c["head"]).splitlines():
        if l.startswith("diff --git"):
            f = l.split(" b/")[-1]
            if run.TESTY.search(f) or "/migrations/" in f:
                f = None
            elif not f.endswith(".py"):
                if f.endswith((".html", ".txt")):
                    other.append(f)
                f = None
        m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", l)
        if m and f:
            a, b, x, y = int(m[1]), int(m[2] or 1), int(m[3]), int(m[4] or 1)
            o.setdefault(f, set()).update(range(a, a + b)); n.setdefault(f, set()).update(range(x, x + y))
    o = {f: sorted(v & executable(old / f) & inside(old / f)) for f, v in o.items()}
    n = {f: sorted(v & executable(new / f) & inside(new / f)) for f, v in n.items()}
    return {f: v for f, v in o.items() if v}, {f: v for f, v in n.items() if v}, other


def run_probe(app, wt, od, tag, lines, target):
    a = run.APPS[app]
    lp = od / (tag[0] + "-lines.json")
    lp.write_text(json.dumps({str(wt / f): v for f, v in lines.items()}))  # absolute: some apps run from src/
    env = {**os.environ, **a["env"], "GATE_OUT": str(od / (tag + ".jsonl")), "GATE_KIND": a["kind"], "PROBE_LINES": str(lp), "PROBE_REACH": str(od / (tag + "-reach.json")),
           "PYTHONPATH": os.pathsep.join([str(HERE), str(wt), str(wt / "src")]), "PYTHONHASHSEED": "0", "TZ": "UTC", "GATE_SEED": tag[1]}
    env.pop("GATE_TARGETS", None)
    if a["kind"] != "django":
        env["PROBE_TICK"] = "1"
    if a["settings"]:
        env["DJANGO_SETTINGS_MODULE"] = run.settings(app, wt)
    if app == "lnbits":
        shutil.rmtree(wt / "tests/data", ignore_errors=True)
    cmd = [a.get("python", {}).get(wt.name, sys.executable), "-m", "pytest", "-q", "-p", "gate_plugin", "-p", "probe_plugin", "-p", "gate_select", "-p", "no:cacheprovider", "-p", "no:randomly", "-p", "no:xdist", "--no-header",
           "--tb=short", "-o", "python_files=test_zz_probe.py", "-o", "addopts=", target]
    try:
        r = subprocess.run(cmd, cwd=wt / a["cwd"], env=env, capture_output=True, text=True, errors="replace", timeout=400)
        return {"code": r.returncode, "tail": (r.stdout + r.stderr)[-3000:]}
    except subprocess.TimeoutExpired:
        return {"code": -9, "tail": "TIMEOUT"}


def flat(v, path=""):
    if isinstance(v, dict):
        for k in sorted(v):
            yield from flat(v[k], path + "." + str(k))
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from flat(x, "%s[%d]" % (path, i))
    elif isinstance(v, str) and "\n" in v:
        for l in v.splitlines():
            if l.strip():
                yield path + " | " + l.strip()
    else:
        yield "%s = %s" % (path, json.dumps(v, ensure_ascii=False))


SKIP = {"django_session", "django_content_type", "django_migrations", "auth_permission"}


def squeeze(v):
    """A mail client shows any run of spaces and new lines as one, so a re-indented template is not a change."""
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v)
    if isinstance(v, dict):
        return {k: squeeze(x) for k, x in v.items()}
    return [squeeze(x) for x in v] if isinstance(v, list) else v


UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SECRET = re.compile(r"[A-Za-z0-9_-]{24,}")


def name_of(u):
    """What a line is called. It must read the same in every run, and say which request it was."""
    label = SECRET.sub("<token>", UUID.sub("<id>", u["label"]))
    req = u.get("req") or {}
    sent = "" if "multipart" in (req.get("ctype") or "") else (req.get("body") or req.get("query") or "")
    sent = re.sub(r'[\s{}"|]', "", SECRET.sub("<token>", UUID.sub("<id>", sent)))[:60]
    return label + (" [%s]" % sent if sent else "")


def rank(f):
    return next((i for i, r in enumerate(FIRST) if r.search(f[:300])), len(FIRST))


def facts(t):
    out = [] if t["outcome"] == "passed" else ["probe itself failed: " + re.sub(r"0x[0-9a-f]+|:\d+:", "", (t["err"] or "")[-300:])]
    seen = Counter()
    for u in t["units"]:
        if u["kind"] == "test":
            continue
        label = name_of(u)
        seen[label] += 1
        p = "%s #%d" % (label, seen[label])
        r = dict(u.get("resp") or {})
        b = r.pop("body", None)
        if isinstance(b, dict) and "t" in b:
            try:
                b = json.loads(b["t"])
            except ValueError:
                b = b["t"]
        h = r.pop("headers", {})
        r["headers"] = {k: v for k, v in h.items() if k in ("content-type", "location", "retry-after", "allow")}
        out += list(flat(r, p + " response")) if u.get("resp") else []
        out += list(flat(b, p + " body")) if b is not None else []
        for k in ("out", "error"):
            if u.get(k) is not None:
                out += list(flat(u[k], p + " " + k))
        out += [p + " mail " + json.dumps(squeeze(m), sort_keys=True, ensure_ascii=False)[:3000] for m in u.get("mail", [])]
        out += [p + " mock " + json.dumps(m, sort_keys=True, ensure_ascii=False)[:3000] for m in u.get("mock", [])]
        for tb, ch in (u.get("rows") or {}).items():
            if tb in SKIP or "skipped" in ch:
                continue
            for k in ("add", "del", "upd"):
                out += ["%s db %s %s %s" % (p, tb, k, json.dumps(x, sort_keys=True, ensure_ascii=False)[:3000]) for x in ch.get(k, [])]
    return out


TOK = re.compile(r"[A-Za-z0-9]+|[^A-Za-z0-9]")


def KEY(f):
    return re.split(r" = | [|] |\s[{]", f, maxsplit=1)[0]


def mask(f, g):
    """Hide the parts that differ and keep the rest of the line: a random value must not take a real field down with it."""
    a, b = TOK.findall(f), TOK.findall(g)
    if len(a) == len(b):  # the usual case, and far cheaper than aligning
        return "".join(p if p == q else "<varies>" for p, q in zip(a, b))
    m = difflib.SequenceMatcher(None, a, b, autojunk=False) if len(a) + len(b) < 4000 else None  # aligning is quadratic
    if not m or m.ratio() < 0.5:
        return KEY(f) + " <varies>"
    out = "".join("".join(a[i1:i2]) if op == "equal" else "<varies>" for op, i1, i2, j1, j2 in m.get_opcodes())
    return re.sub(r"<varies>(?:[_-]?<varies>)+", "<varies>", out)


def steady(x, y):
    """Two runs of the same code with different random seeds. Whatever changes between them is random, so it is masked."""
    if x == y:
        return Counter(x), 0
    out, masked = [], 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [KEY(f) for f in x], [KEY(f) for f in y], autojunk=False).get_opcodes():
        if op != "equal":
            masked += max(i2 - i1, j2 - j1)
            continue
        for f, g in zip(x[i1:i2], y[j1:j2]):
            if f != g:
                masked += 1
                f = mask(f, g)
            out.append(f)
    return Counter(out), masked


def tidy(s):
    """A traceback quotes source lines and line numbers, which change with any edit. Keep what was raised."""
    return re.sub(r"Traceback \(most recent call last\):.*?\n(?=[A-Za-z_.]+(?:Error|Exception|Exit|Warning)?\b[^\n]*(?:\n|$))(?!  )", "Traceback: ", s, flags=re.S) if "Traceback (most" in s else s


NOW = re.compile(r"(2026-12-16[T ]10:0[0-4]):\d\d(?:\.\d+)?|(datetime\.datetime\(2026, 12, 16, 10, [0-4])(?:, \d+)*|\b17974152\d\d(?:\.\d+)?\b")
TEMP = re.compile(r"(?<=/)tmp[a-z0-9_]{8}(?![a-z0-9_])")  # tempfile names: random, sometimes with "_" inside
BCRYPT = re.compile(r"(\$2[aby]\$\d\d\$)[./A-Za-z0-9]{53}")  # random salt; the algorithm and cost stay comparable
JWT = re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]+")


def clock(s):
    """Some apps need a clock that moves, so 'now' lands on a slightly different second in every run."""
    return JWT.sub("<token>", NOW.sub(lambda m: (m[1] or m[2] or "") + "<now>", s))


def clean(v):
    if isinstance(v, str):
        v = BCRYPT.sub(r"\1<random>", TEMP.sub("tmp<random>", v))
        return clock(tidy(v)) if TICK else tidy(v)
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    return [clean(x) for x in v] if isinstance(v, list) else v


SITE = re.compile(r"""[^\s"'(]*site-packages[\\/]+""")


def load(p, root=None):
    """The two versions sit in different folders. A message that quotes the folder is not a difference."""
    if not p.exists():
        return {}
    forms = {str(root), Path(str(root)).as_posix(), json.dumps(str(root))[1:-1]} if root else ()  # Windows writes a path three ways
    lines = (functools.reduce(lambda l, f: l.replace(f, "<repo>"), sorted(forms, key=len, reverse=True), l) for l in open(p, encoding="utf8"))
    lines = (SITE.sub("<lib>/", l) for l in lines)  # two environments keep the same library in two places
    return {x["test"].split("::", 1)[-1]: x for x in (clean(json.loads(l)) for l in lines)}


def idle(t):
    """Every call in the probe raised. "Same" would then only mean that the probe itself is wrong, so say that instead."""
    c = [u for u in t["units"] if u["kind"] == "call"]
    return bool(c) and all("raised" in (u.get("out") or {}) for u in c)


def cancel(gone, came):
    """A value found random on one side only is random on the other side too."""
    left = []
    for f in gone:
        for g in came:
            if "<varies>" in f + g and alike(f, g):
                came.remove(g)
                break
        else:
            left.append(f)
    return left, came


@functools.lru_cache(maxsize=None)
def pieces(x):
    return tuple(re.findall(r"<varies>|[A-Za-z0-9]+|[^A-Za-z0-9]", x))


def alike(f, g):
    if f.endswith(" <varies>") or g.endswith(" <varies>"):
        return KEY(f.removesuffix(" <varies>")) == KEY(g.removesuffix(" <varies>"))
    a, b = pieces(f), pieces(g)
    if len(a) == len(b) and all(p == q or "<varies>" in (p, q) for p, q in zip(a, b)):
        return True
    return any(covers(x, y) for x, y in ((f, g), (g, f)))


def covers(x, y):
    """Does y read as x, with something short in each masked place? The ends are checked first: most pairs fail there."""
    parts = x.split("<varies>")
    return len(y) < 4000 and y.startswith(parts[0]) and y.endswith(parts[-1]) and bool(re.fullmatch("[^,{}]*?".join(map(re.escape, parts)), y))


FIRST = [re.compile(x) for x in (r"^probe itself failed| error = | error \| |\.raised = ", r" response\.status = ", r" (mail|mock) \{", r" db \w+ (add|del|upd) ")]
LIMIT, SAME = 40, 3


def brief(lines):
    """What a reader has room for: errors and statuses first, then effects, then content; a long run of alike lines is counted, not listed."""
    out, seen = [], Counter()
    for f in sorted(lines, key=rank):
        shape = (rank(f), re.sub(r"\d+", "N", KEY(f)))
        seen[shape] += 1
        if rank(f) < 2 or seen[shape] <= SAME:
            out.append((shape, f))
    shown = [f for _, f in out[:LIMIT]]
    listed = Counter(shape for shape, _ in out[:LIMIT])
    rest = ["... %d more like: %s" % (n - listed[k], k[1][:200]) for k, n in seen.most_common() if n > listed[k]]
    return shown + rest[:10]


def compare(od, old=None, new=None):
    a1, a2, b1, b2 = (load(od / (x + ".jsonl"), old if x[0] == "o" else new) for x in ("o1", "o2", "n1", "n2"))
    out = []
    for name in sorted(set(a1) | set(b1)):
        if not all(name in x for x in (a1, a2, b1, b2)):
            out.append({"probe": name, "state": "did not run everywhere"}); continue
        (A, na), (B, nb) = steady(facts(a1[name]), facts(a2[name])), steady(facts(b1[name]), facts(b2[name]))
        noisy = na + nb
        gone, came = cancel(list((A - B).elements()), list((B - A).elements()))
        bad = [x[name]["outcome"] != "passed" for x in (a1, b1)]
        state = "probe broken" if all(bad) else ("different" if gone or came else ("nothing worked" if idle(a1[name]) and idle(b1[name]) else "mostly random, not compared" if noisy > sum(A.values()) else "same"))
        out.append({"probe": name, "state": state, "facts": sum(A.values()), "noisy": noisy, "only_old": brief(gone), "only_new": brief(came), "n": len(gone) + len(came), "err": [x[name]["err"] for x in (a1, b1)] if any(bad) else None})
    return out


def one(repo, app, c, src, outdir):
    res = {k: c[k] for k in ("name", "round", "kind", "app", "base", "head", "title")}
    od = outdir / src.stem
    od.mkdir(parents=True, exist_ok=True)
    try:
        old, new = run.checkout(repo, c, app)
        m = re.match(r"# dir: (\S+)", src.read_text(encoding="utf8"))
        d = m[1] if m else "."
        for w in (old, new):
            (w / d).mkdir(parents=True, exist_ok=True)
            shutil.copy(src, w / d / "test_zz_probe.py")
        if app in REINSTALL:  # this app's dependencies moved between the changes we look at
            run.sh("uv", "pip", "install", "-q", "--python", sys.executable, "-r", REINSTALL[app], cwd=new)
        lo, ln, res["templates"] = changed_lines(repo, c, old, new)
        t = time.time()
        target = os.path.relpath(d, run.APPS[app]["cwd"]) + "/test_zz_probe.py"  # some apps run pytest from src/
        runs = {}
        for n in "12":
            with ThreadPoolExecutor(1) as ex:  # one at a time: both versions may write the same file under /tmp
                x = ex.submit(run_probe, app, old, od, "o" + n, lo, target); y = ex.submit(run_probe, app, new, od, "n" + n, ln, target)
                runs["o" + n], runs["n" + n] = x.result(), y.result()
        res["secs"] = round(time.time() - t, 1)
        res["bad"] = {k: r["tail"] for k, r in runs.items() if r["code"] not in (0, 1)}
        global TICK
        TICK = run.APPS[app]["kind"] != "django"  # only these run with a moving clock
        res["probes"] = compare(od, old, new)
        res["not_reached"] = {}
        for side, want in (("o1", lo), ("n1", ln)):
            p = od / (side + "-reach.json")
            got = json.loads(p.read_text()) if p.exists() else {}
            root = str(old if side == "o1" else new) + os.sep
            got = {k.removeprefix(root).replace(os.sep, "/"): v for k, v in got.items()}
            m = {f: sorted(set(v) - set(got.get(f, []))) for f, v in want.items()}
            res["not_reached"][side[0]] = {f: v for f, v in m.items() if v}
        res["changed"] = [sum(map(len, lo.values())), sum(map(len, ln.values()))]
    except Exception as e:
        res["error"] = repr(e)[-1500:]
    return res


def main():
    app, only = sys.argv[1], sys.argv[2:]
    repo, outdir = os.environ["GATE_REPO"], ROOT / "out"
    outdir.mkdir(exist_ok=True)
    for c in json.load(open(ROOT / os.environ.get("PROBE_SET", "dev_set.json"), encoding="utf8")):
        src = ROOT / "probes" / ("%s-%s.py" % (c["round"], c["name"]))
        if c["app"] != app or not src.exists() or (only and src.stem not in only):
            continue
        r = one(repo, app, c, src, outdir)
        (outdir / (src.stem + ".json")).write_text(json.dumps(r, indent=1, ensure_ascii=False))
        print("\n@@", r["kind"], src.stem, r["title"][:70], "| secs", r.get("secs"), "| changed", r.get("changed"), "| not reached", r.get("not_reached"), r.get("error", ""))
        for k, v in (r.get("bad") or {}).items():
            print("  BAD", k, v[-1500:])
        for p in r.get("probes", []):
            print("  --", p["probe"], p["state"], "facts", p.get("facts"), "noisy", p.get("noisy"), "n", p.get("n"))
            for s, k in (("-", "only_old"), ("+", "only_new")):
                for x in p.get(k, [])[:5]:
                    print("      ", s, x[:330])
            if p.get("err"):
                print("       ERR", str(p["err"])[:900])
        sys.stdout.flush()


if __name__ == "__main__":
    main()
