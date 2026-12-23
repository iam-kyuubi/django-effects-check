"""Known-answer check on two toy apps written for this purpose. Fails loudly if the recorder is blind or noisy."""
import json, os, subprocess, sys, textwrap
from pathlib import Path
import run
W = Path(os.environ.get("GATE_WORK", "/tmp/gate")); W.mkdir(parents=True, exist_ok=True)
w = lambda p, s: (p.parent.mkdir(parents=True, exist_ok=True), p.write_text(textwrap.dedent(s)))
def git(r, *a): return subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], check=True, capture_output=True, text=True).stdout.strip()

DJ_VIEW = """
import uuid
from django.core.mail import send_mail
from django.db import models
from django.http import JsonResponse
from decimal import Decimal
from django.utils import timezone
class Invoice(models.Model):
    total = models.DecimalField(max_digits=9, decimal_places=2)
    status = models.CharField(max_length=30, default="paid")
    touched = models.DateTimeField(null=True)
    ref = models.CharField(max_length=40, default="")
    class Meta: app_label = "shop"
def refund(request, pk):
    inv = Invoice.objects.get(pk=pk)
    amount = Decimal(request.POST["amount"])
    inv.touched = timezone.now(); inv.ref = str(uuid.uuid4())
    %s
    inv.save()
    return JsonResponse({"ok": True, "at": timezone.now().isoformat()})
"""
OLD = 'inv.status = "refunded" if amount == inv.total else "partially_refunded"\n    if amount < inv.total: send_mail("Partial refund", "hi", "a@example.invalid", ["b@example.invalid"])'
SAME = 'full = amount == inv.total\n    inv.status = "refunded" if full else "partially_refunded"\n    if amount < inv.total: send_mail("Partial refund", "hi", "a@example.invalid", ["b@example.invalid"])'
NEW = 'inv.status = "refunded"'
EDGE = 'inv.status = "refunded" if amount == inv.total else ("odd" if amount < 0 else "partially_refunded")\n    if amount < inv.total: send_mail("Partial refund", "hi", "a@example.invalid", ["b@example.invalid"])'

def django_repo(r, new, direct=False):
    r.mkdir(parents=True)
    git(r, "init", "-q", "-b", "main")
    w(r / "shop/__init__.py", ""); w(r / "shop/models.py", "from .views import Invoice\n")
    w(r / "shop/settings.py", 'SECRET_KEY="x"\nINSTALLED_APPS=["shop"]\nROOT_URLCONF="shop.urls"\nDATABASES={"default":{"ENGINE":"django.db.backends.sqlite3","NAME":":memory:"}}\nDEFAULT_AUTO_FIELD="django.db.models.BigAutoField"\nUSE_TZ=True\nMIDDLEWARE=[]\n')
    w(r / "shop/urls.py", "from django.urls import path\nfrom .views import refund\nurlpatterns=[path('i/<int:pk>/refund', refund)]\n")
    w(r / "shop/tests/__init__.py", "")
    w(r / "shop/tests/test_refund.py", """
        from django.test import TestCase
        from shop.models import Invoice
        class T(TestCase):
            def test_partial(self):
                i = Invoice.objects.create(total="100.00")
                r = self.client.post(f"/i/{i.pk}/refund", {"amount": "30.00"})
                self.assertEqual(r.json()["ok"], True)
            def test_direct(self):  # no HTTP request: only the test-level unit can see this
                from django.test import RequestFactory
                from shop.views import refund
                i = Invoice.objects.create(total="100.00")
                refund(RequestFactory().post("/x", {"amount": "30.00"}), i.pk)
    """.replace("def test_partial", "def skip_partial" if direct else "def test_partial"))
    w(r / "shop/views.py", DJ_VIEW % OLD); git(r, "add", "."); git(r, "commit", "-qm", "old"); a = git(r, "rev-parse", "HEAD")
    w(r / "shop/views.py", DJ_VIEW % new); git(r, "add", "."); git(r, "commit", "-qm", "new")
    return {"app": "toy", "base": a, "head": git(r, "rev-parse", "HEAD"), "title": "toy", "files": ["shop/views.py"]}

FA = """
from fastapi import FastAPI
from sqlalchemy import create_engine, text
app = FastAPI()
eng = create_engine("sqlite:///./toy.db")
with eng.begin() as c: c.execute(text("create table if not exists inv(id integer primary key, status text)")); c.execute(text("delete from inv")); c.execute(text("insert into inv values (1,'paid')"))
@app.post("/refund/{i}")
def refund(i: int, amount: float):
    s = %s
    with eng.begin() as c: c.execute(text("update inv set status=:s where id=:i"), {"s": s, "i": i})
    return {"ok": True}
"""
def fa_repo(r):
    r.mkdir(parents=True); git(r, "init", "-q", "-b", "main")
    w(r / "tests/test_a.py", "from fastapi.testclient import TestClient\nfrom main import app\ndef test_a():\n    assert TestClient(app).post('/refund/1?amount=3').status_code==200\n")
    w(r / "main.py", FA % '"partial" if amount < 100 else "refunded"'); git(r, "add", "."); git(r, "commit", "-qm", "old"); a = git(r, "rev-parse", "HEAD")
    w(r / "main.py", FA % '"refunded"'); git(r, "add", "."); git(r, "commit", "-qm", "new")
    return {"app": "toyfa", "base": a, "head": git(r, "rev-parse", "HEAD"), "title": "toy", "files": ["main.py"]}

run.APPS["toy"] = dict(kind="django", settings="shop.settings", cwd=".", args=["shop"], pyfiles="test_*.py", env={})
run.APPS["toyfa"] = dict(kind="sqlalchemy", settings="", cwd=".", args=["tests"], pyfiles="test_*.py", env={})
bad = 0
base = run.WORK
def case(name, c, repo, want_rec, want_var):
    global bad
    run.WORK = base / name; run.WORK.mkdir(parents=True)
    r = run.one(str(repo), c["app"], 0, c, base / "selfout" / name)
    rec = sorted({g["kind"] for g in r.get("recorded", {}).get("groups", [])}); var = sorted({g["kind"] for g in r.get("varied", {}).get("groups", [])})
    ash = r.get("api_shadow", {}).get("routes")
    units = r.get("recorded", {}).get("info", {}).get("units", 0)
    kinds = [s["request"] for g in r.get("recorded", {}).get("groups", []) for s in g["samples"]]
    fails = r.get("recorded", {}).get("outcomes", {}).get("old", {}).get("failed", 0)
    ok = (units >= 1 or name == "direct") and not fails and (not want_rec or any(("whole test" if name == "direct" else "refund") in k for k in kinds)) and rec == want_rec and (want_var is None or var == want_var) and ash == {}
    bad += not ok
    print("PASS" if ok else "FAIL", name, r["status"], "recorded", rec, "varied", var, "api-shadow", ash)
    if not ok:
        print(json.dumps(r, indent=1, default=str)[:5000])
for name, new, a, b in (("effect", NEW, ["database", "email"], ["database", "email"]), ("same", SAME, [], []), ("edge", EDGE, [], ["database"]), ("direct", NEW, ["database", "email"], None)):
    rp = base / ("repo-" + name); c = django_repo(rp, new, direct=name == "direct"); case(name, c, rp, a, b)
rp = base / "repo-fa"; c = fa_repo(rp); case("fastapi", c, rp, ["database"], None)
sys.exit(bad)
