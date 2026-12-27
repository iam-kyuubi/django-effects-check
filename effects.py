"""What did this change alter in behaviour, and which of it did nobody mention?

  python effects.py init    [--project DIR]                 put the agent's instructions in the project
  python effects.py check   [--project DIR] [--base REV]    run the probes on the old and the new code
  python effects.py report  [--project DIR]                 what the developer reads; exit 1 if something was not mentioned

Run it with the project's own Python (3.12 or newer, with pytest, pytest-django and time-machine installed).
For a dependency upgrade, run it with the new environment's Python and give the old one with --old-python.
Probes are .effects/probes/*.py. "Old" is --base (default HEAD); "new" is the working tree, uncommitted files included.
Your files and branches are not touched: both versions are checked out in a temporary folder.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "gate"))
import probe, run  # noqa: E402

APP = "project"
LOCAL_FILES = (".env", "local_settings.py")  # ignored by git, often needed to import the settings


def die(msg):
    print("effects: " + msg, file=sys.stderr)
    sys.exit(2)


def git(repo, *a, env=None):
    r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, errors="replace", env=env)
    if r.returncode:
        die("git %s: %s" % (" ".join(a[:3]), r.stderr.strip()[-600:]))
    return r.stdout.strip()


def snapshot(repo):
    """The working tree as a commit nobody points to, built in a throwaway index so the real one is left alone."""
    with tempfile.TemporaryDirectory() as t:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(t) / "index"),
               "GIT_AUTHOR_NAME": "effects", "GIT_AUTHOR_EMAIL": "effects@localhost", "GIT_COMMITTER_NAME": "effects", "GIT_COMMITTER_EMAIL": "effects@localhost"}
        git(repo, "read-tree", "HEAD", env=env)
        git(repo, "add", "-A", "--", ".", ":(exclude).effects", env=env)
        tree = git(repo, "write-tree", env=env)
        return git(repo, "commit-tree", tree, "-p", "HEAD", "-m", "effects snapshot", env=env)


def packages(python):
    """Where an interpreter keeps its libraries, and which versions it has."""
    code = "import json,sys,importlib.metadata as m; d={}\nfor x in m.distributions(): d.setdefault((x.metadata['Name'] or '?').lower(), x.version)\nprint(json.dumps([[p for p in sys.path if p.endswith('site-packages')], d]))"
    r = subprocess.run([python, "-c", code], capture_output=True, text=True)
    if r.returncode:
        die("cannot run %s: %s" % (python, r.stderr[-400:]))
    where, got = json.loads(r.stdout)
    return ", ".join(where), got


def settings_of(folder):
    if os.environ.get("DJANGO_SETTINGS_MODULE"):
        return os.environ["DJANGO_SETTINGS_MODULE"]
    for f, pattern in (("pytest.ini", r"DJANGO_SETTINGS_MODULE\s*=\s*([\w.]+)"), ("pyproject.toml", r"DJANGO_SETTINGS_MODULE\s*=\s*[\"']([\w.]+)"),
                       ("setup.cfg", r"DJANGO_SETTINGS_MODULE\s*=\s*([\w.]+)"), ("tox.ini", r"DJANGO_SETTINGS_MODULE\s*=\s*([\w.]+)"),
                       ("manage.py", r"DJANGO_SETTINGS_MODULE[\"']\s*,\s*[\"']([\w.]+)")):
        p = folder / f
        m = p.exists() and re.search(pattern, p.read_text(encoding="utf8", errors="replace"))
        if m:
            return m[1]
    die("cannot tell the settings module; set DJANGO_SETTINGS_MODULE")


def project_of(a):
    folder = Path(a.project).resolve()
    repo = Path(git(folder, "rev-parse", "--show-toplevel")).resolve()
    return repo, folder, folder.relative_to(repo)


def check(a):
    if sys.version_info < (3, 12):
        die("needs Python 3.12 or newer")
    for m in ("pytest", "pytest_django", "time_machine", "django"):
        try:
            __import__(m)
        except ImportError:
            die("%s is not installed in this Python (%s)" % (m, sys.executable))
    repo, folder, sub = project_of(a)
    probes = sorted((folder / ".effects" / "probes").glob("*.py"))
    if not probes:
        die("no probes in .effects/probes (run `init` and follow the instructions it writes)")
    base, head = git(repo, "rev-parse", a.base + "^{commit}"), snapshot(repo)
    files = git(repo, "diff", "--name-only", base, head).splitlines()
    python = {}
    if a.old_python:
        old_python = str(Path(a.old_python).absolute())  # not resolve(): a venv's python is often a link
        libs = dict(old=packages(old_python), new=packages(sys.executable))
        moved = sorted("%s %s -> %s" % (n, libs["old"][1].get(n, "-"), libs["new"][1].get(n, "-"))
                       for n in set(libs["old"][1]) | set(libs["new"][1]) if libs["old"][1].get(n) != libs["new"][1].get(n))
        python = {"old": old_python}
        print("packages that differ: %s" % ("; ".join(moved) or "none"))
        print("their code is in:\n  old %s\n  new %s" % (libs["old"][0], libs["new"][0]))
    elif not files:
        die("nothing differs from " + a.base)
    run.APPS[APP] = dict(python=python, kind="django", settings=settings_of(folder), cwd=sub.as_posix(), env={},
                         copy=[(sub / f).as_posix() for f in LOCAL_FILES if (folder / f).exists()], source=str(repo))
    prep = folder / ".effects" / "prep"  # a shell command each fresh checkout needs, such as creating data folders
    if prep.exists():
        run.APPS[APP]["prep"] = prep.read_text(encoding="utf8").strip()
    out = folder / ".effects" / "out"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    (out / ".gitignore").write_text("*\n")
    run.WORK = Path(tempfile.mkdtemp(prefix="effects-")).resolve()
    results = {}
    try:
        for p in probes:
            c = dict(name=p.stem, round="local", kind="local", app=APP, base=base, head=head, title=p.stem)
            print("running", p.name, flush=True)
            results[p.stem] = probe.one(str(repo), APP, c, p, out / "raw")
    finally:
        for side in ("old", "new"):
            subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(run.WORK / side)], capture_output=True)
        shutil.rmtree(run.WORK, ignore_errors=True)
    (out / "findings.json").write_text(json.dumps(dict(base=base, head=head, files=files, probes=results), indent=1, ensure_ascii=False), encoding="utf8")
    show(results)


def findings(results):
    for stem, r in results.items():
        for p in r.get("probes", []):
            yield stem + "::" + p["probe"].split("::", 1)[-1], p


def broken(results):
    """What was not checked. Silence about these would read as "nothing changed"."""
    out = []
    for stem, r in results.items():
        if r.get("error"):
            out.append("%s did not run: %s" % (stem, r["error"][-800:]))
        elif not r.get("probes"):
            out.append("%s: no test ran. %s" % (stem, " | ".join(t[-800:] for t in list((r.get("bad") or {}).values())[:1])))
    for key, p in findings(results):
        if p["state"] not in ("same", "different"):
            out.append("%s: %s. %s" % (key, p["state"], str(p.get("err") or "")[-600:]))
    return out


def unreached(results):
    """A line counts as checked when any probe ran it."""
    out = {}
    for side in ("o", "n"):
        got = [r["not_reached"].get(side, {}) for r in results.values() if r.get("probes")]
        for f in set().union(*got) if got else ():
            lines = set.intersection(*[set(g.get(f, [])) for g in got])
            if lines:
                out["%s %s" % ("old" if side == "o" else "new", f)] = sorted(lines)
    return out


def lines_of(p):
    both = [("-", x) for x in p["only_old"]] + [("+", x) for x in p["only_new"]]
    return ["    %s %s" % s for s in sorted(both, key=lambda s: (s[1].startswith("..."), probe.rank(s[1])))]


def show(results):
    n = 0
    for key, p in findings(results):
        if p["state"] == "different":
            n += 1
            print("\n## " + key)
            print("\n".join(x[:300] for x in lines_of(p)))
    for x in broken(results):
        print("\nNOT CHECKED " + x)
    for f, v in unreached(results).items():
        print("NOT REACHED %s: lines %s" % (f, v[:40]))
    print("\n%d probes behave differently. Label each in .effects/labels.json, then run `report`." % n)


def report(a):
    _, folder, _ = project_of(a)
    f = folder / ".effects" / "out" / "findings.json"
    if not f.exists():
        die("run `check` first")
    results = json.loads(f.read_text(encoding="utf8"))["probes"]
    lf = folder / ".effects" / "labels.json"
    labels = json.loads(lf.read_text(encoding="utf8")) if lf.exists() else {}
    diff = {k: p for k, p in findings(results) if p["state"] == "different"}
    missing = [k for k in diff if labels.get(k, [""])[0] not in ("announced", "not mentioned")]
    if missing:
        die("these findings have no label in .effects/labels.json:\n  " + "\n  ".join(missing))
    unsaid = 0
    for want, head in (("not mentioned", "Changed and NOT mentioned"), ("announced", "Changed, as announced")):
        by_sentence = {}
        for k in diff:
            if labels[k][0] == want:
                by_sentence.setdefault(labels[k][1], []).append(k)
        if by_sentence:
            print("\n# " + head)
        for sentence, keys in by_sentence.items():
            print("\n* %s  (%d probe%s, e.g. %s)" % (sentence, len(keys), "s" * (len(keys) > 1), keys[0]))
            if want == "not mentioned":
                unsaid += 1
                print("\n".join(x[:200] for x in lines_of(diff[keys[0]])[:6]))
    left = broken(results) + ["changed lines no probe ran, %s: %s" % (k, v[:40]) for k, v in unreached(results).items()]
    if left:
        print("\n# Not checked")
        print("\n".join("* " + x[:400] for x in left))
    else:
        print("\n# Not checked\n* every probe ran and every changed line in a function was reached")
    if not diff and not left:
        print("No difference in what the probes did. This says nothing about behaviour they do not exercise.")
    sys.exit(1 if unsaid else 0)


def init(a):
    _, folder, _ = project_of(a)
    (folder / ".effects" / "probes").mkdir(parents=True, exist_ok=True)
    text = (HERE / "AGENT.md").read_text(encoding="utf8").replace("{effects}", Path(__file__).resolve().as_posix())
    target = folder / ".claude" / "skills" / "effects" / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf8", newline="\n")
    print("wrote %s\nAsk your agent: \"check what your change altered\"." % target)


def main():
    ap = argparse.ArgumentParser(prog="effects")
    ap.add_argument("command", choices=["init", "check", "report"])
    ap.add_argument("--project", default=".", help="folder with manage.py")
    ap.add_argument("--base", default="HEAD", help="the version to compare with")
    ap.add_argument("--old-python", help="Python of an environment with the old packages, to check a dependency upgrade")
    a = ap.parse_args()
    {"init": init, "check": check, "report": report}[a.command](a)


if __name__ == "__main__":
    main()
