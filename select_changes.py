"""Pre-registered selection. Newest non-merge commits whose non-test application code really
changed (normalised AST, docstrings and comments ignored). No look at what the change does."""
import ast,json,re,subprocess,sys
APPS={"healthchecks":"healthchecks/healthchecks","linkding":"sissbruecker/linkding","babybuddy":"babybuddy/babybuddy","bugsink":"bugsink/bugsink","mealie":"mealie-recipes/mealie","lnbits":"lnbits/lnbits"}
SKIP=re.compile(r"(^|/)(tests?|testing|docs?|migrations|alembic|scripts?|tools|dev|e2e|settings|locale)(/|$)|(^|/)(test_|conftest|setup\.py|settings|migrations\.py)|_test\.py$|tests\.py$")
def git(r,*a): return subprocess.run(["git","-C","src/"+r,*a],capture_output=True).stdout.decode("utf8","ignore")
def shape(s):
    try:t=ast.parse(s)
    except SyntaxError:return s
    for n in ast.walk(t):
        b=getattr(n,"body",None)
        if isinstance(b,list) and b and isinstance(b[0],ast.Expr) and isinstance(b[0].value,ast.Constant): b.pop(0)
    return ast.dump(t)
out=[]
for app,full in APPS.items():
    k=0
    for l in git(app,"log","--no-merges","-150","--format=%H %cs %s").splitlines():
        h,d,s=l.split(" ",2)
        par=git(app,"rev-parse",h+"^").strip()
        fs=[f for f in git(app,"diff","--name-only","--diff-filter=AMD",par,h).splitlines() if f.endswith(".py") and not SKIP.search(f)]
        fs=[f for f in fs if shape(git(app,"show",f"{par}:{f}"))!=shape(git(app,"show",f"{h}:{f}"))]
        if not fs: continue
        out.append(dict(app=app,repo=full,base=par,head=h,date=d,title=s,files=fs)); k+=1
        if k==5:break
json.dump(out,open("changes.json","w",encoding="utf8"),indent=1,ensure_ascii=False)
for c in out: print(c["app"],c["head"][:7],c["date"],len(c["files"]),c["title"][:90])
print(len(out))
