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
        sel = OUT / f"{app}-{i}" / "sel.json"
        if (idx and i not in idx) or not sel.exists():
            continue
        res, t = {"app": app, "i": i}, time.time()
        try:
            a = run.APPS[app]
            _, new = run.checkout(repo, c, app)
            g = ["git", "-C", str(new), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
            run.sh(*g, "add", "-A"); run.sh(*g, "commit", "-q", "--allow-empty", "--no-verify", "-m", "new code, old tests")
            head = run.sh("git", "-C", str(new), "rev-parse", "HEAD").strip()
            clone = Path("/tmp/rd") / f"{app}-{i}"
            shutil.rmtree(clone, ignore_errors=True)
            run.sh("git", "clone", "-q", "--no-checkout", repo, str(clone))
            run.sh("git", "-C", str(clone), "fetch", "-q", repo, c["base"]); run.sh("git", "-C", str(clone), "fetch", "-q", str(new), head)
            run.sh("git", "-C", str(clone), "checkout", "-qf", c["base"])
            prep = a.get("prep", "true")
            cmd = "bash -c '%s; python -m pytest -q -p realdiff_python.pytest_plugin -p gate_select -p no:cacheprovider -p no:randomly -p no:xdist -o addopts= -o \"python_files=%s\" %s'" % (prep, a["pyfiles"], " ".join(a["args"]))
            (clone / ".realdiff").mkdir(exist_ok=True)
            (clone / ".realdiff/config.yml").write_text("language: python\ntest: %s\n" % json.dumps(cmd))
            env = {**os.environ, **a["env"], "GATE_SELECT": str(sel), "PYTHONPATH": str(run.HERE), "REALDIFF_PYTHON": sys.executable, "PYTHONHASHSEED": "0", "TZ": "UTC"}
            if a["settings"]:
                env["DJANGO_SETTINGS_MODULE"] = a["settings"]
            fj = OUT / f"{app}-{i}" / "realdiff.json"
            p = subprocess.run(["/tmp/realdiff/realdiff", str(clone), "--base", c["base"], "--pr", head, "--work", str(clone) + "-w", "--findings", str(fj)],
                               env=env, capture_output=True, text=True, errors="replace", timeout=900)
            res.update(exit=p.returncode, tail=(p.stdout + p.stderr)[-3500:])
            if fj.exists():
                d = json.load(open(fj)); res["keys"] = list(d); res["status"] = d.get("status"); res["counts"] = d.get("counts")
        except subprocess.TimeoutExpired:
            res["exit"] = "timeout"
        except Exception as e:
            res["error"] = repr(e)[-1500:]
        res["secs"] = round(time.time() - t, 1)
        shutil.rmtree(f"/tmp/rd/{app}-{i}-w", ignore_errors=True)
        (OUT / f"{app}-{i}-realdiff.json").write_text(json.dumps(res, indent=1))
        print("RD", app, i, res.get("exit"), res["secs"], res.get("counts"), res.get("error", ""), "\n".join(res.get("tail", "").splitlines()[-14:])[:1300], flush=True)
main()
