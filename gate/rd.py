"""Run the released RealDiff on the same change with the same tests. usage: rd.py <app> [index ...]  (after run.py)"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
import run
OUT = run.ROOT / "out"

def main():
    app, idx = sys.argv[1], [int(x) for x in sys.argv[2:]]
    repo = os.environ["GATE_REPO"]
    cs = [c for c in json.load(open(run.ROOT / "changes.json", encoding="utf8")) if c["app"] == app]
    for i, c in enumerate(cs):
        sel = run.ROOT / "sel" / f"{app}-{i}.json"
        (OUT / f"{app}-{i}").mkdir(parents=True, exist_ok=True)
        if (idx and i not in idx) or not sel.exists():
            continue
        res, t = {"app": app, "i": i}, time.time()
        try:
            a = run.APPS[app]
            old, new = run.checkout(repo, c, app)
            # RealDiff refuses a repository with more than one language marker, so hide the front end's from it
            def hide(tree):
                for m in ("package.json", "frontend/package.json", "docs/package.json"):
                    (tree / m).unlink(missing_ok=True)
                if not any((tree / m).exists() for m in ("pyproject.toml", "setup.py", "requirements.txt")):
                    raise RuntimeError("no python marker")
            def commit(tree, msg):
                run.sh("git", "-C", str(tree), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A", "--", ".")
                t = run.sh("git", "-C", str(tree), "write-tree").strip()
                return t
            hide(old); hide(new)
            env0 = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
            b = run.sh("git", "-C", repo, *env0, "commit-tree", commit(old, "o"), "-m", "old").strip()
            head = run.sh("git", "-C", repo, *env0, "commit-tree", commit(new, "n"), "-p", b, "-m", "new code, old tests").strip()
            for n, x in (("rdbase", b), ("rdhead", head)):
                run.sh("git", "-C", repo, "branch", "-f", n, x)
            clone = Path("/tmp/rd") / f"{app}-{i}"
            shutil.rmtree(clone, ignore_errors=True)
            run.sh("git", "clone", "-q", "--no-checkout", repo, str(clone))
            run.sh("git", "-C", str(clone), "checkout", "-qf", b)
            prep = a.get("prep", "true")
            cmd = "bash -c '%s; env | grep REALDIFF_ > /tmp/rd-env.txt; python -c \"import sys;print(sys.monitoring.get_tool(5),sys.path[:4])\" >> /tmp/rd-env.txt 2>&1; python -m pytest -q -p realdiff_python.pytest_plugin -p gate_select -p no:cacheprovider -p no:randomly -p no:xdist -o addopts= -o \"python_files=%s\" %s 2>&1 | tee -a /tmp/rd-py.txt'" % (prep, a["pyfiles"], " ".join(a["args"]))
            (clone / ".realdiff").mkdir(exist_ok=True)
            # its default scope only matches src/, lib/, app/ or test*/, and records nothing in these repositories
            tops = sorted({x.split("/")[0] for x in run.sh("git", "-C", str(clone), "ls-files", "*.py").split() if "/" in x})
            (clone / ".realdiff/config.yml").write_text("test: %s\ninclude_namespaces: %s\n" % (json.dumps(cmd), json.dumps(tops)))
            env = {**os.environ, **a["env"], "GATE_SELECT": str(sel), "PYTHONPATH": str(run.HERE), "REALDIFF_PYTHON": sys.executable, "PYTHONHASHSEED": "0", "TZ": "UTC"}
            if a["settings"]:
                env["DJANGO_SETTINGS_MODULE"] = a["settings"]
            fj = OUT / f"{app}-{i}" / "realdiff.json"
            # v0.4.0 crashes on Python 3.13+ (frame.f_locals is no longer a dict); fix that here to give it a fair run
            rt = Path("/tmp/realdiff/tracers/python/realdiff_python/runtime.py")
            x = rt.read_text()
            rt.write_text(x.replace("dict.get(locals_, name, MISSING)", "dict(locals_).get(name, MISSING)").replace('dict.get(frame.f_locals, "self", MISSING)', 'dict(frame.f_locals).get("self", MISSING)'))
            p = subprocess.run(["/tmp/realdiff/realdiff", str(clone), "--base", b, "--pr", head, "--work", str(clone) + "-w", "--findings", str(fj)],
                               env=env, capture_output=True, text=True, errors="replace", timeout=2400)
            res.update(exit=p.returncode, tail=(p.stdout + p.stderr)[-3500:])
            if fj.exists():
                d = json.load(open(fj)); res["keys"] = list(d); res["status"] = d.get("status"); res["counts"] = d.get("counts")
        except subprocess.TimeoutExpired:
            res["exit"] = "timeout"
        except Exception as e:
            res["error"] = repr(e)[-1500:]
        res["secs"] = round(time.time() - t, 1)
        if os.path.exists("/tmp/rd-py.txt"):
            res["pytest"] = open("/tmp/rd-py.txt", errors="replace").read()[-6000:]
            os.remove("/tmp/rd-py.txt")
        if os.path.exists("/tmp/rd-env.txt"):
            res["env"] = open("/tmp/rd-env.txt").read()[-3000:]
            print(res["env"])
            os.remove("/tmp/rd-env.txt")
        shutil.rmtree(f"/tmp/rd/{app}-{i}-w", ignore_errors=True)
        (OUT / f"{app}-{i}-realdiff.json").write_text(json.dumps(res, indent=1))
        print("RD", app, i, res.get("exit"), res["secs"], res.get("counts"), res.get("error", ""), "\n".join(res.get("tail", "").splitlines()[-14:])[:1300], flush=True)
main()
