set -euxo pipefail
PROBE_SET=${PROBE_SET:-dev_set.json}
app=$1; mkdir -p /tmp/src
get(){ git clone -q --no-checkout https://github.com/$1 /tmp/src/$app; cd /tmp/src/$app
  git checkout -q $(python3 -c "import json;print([c['head'] for c in ([] if '$PROBE_SET'=='dev_set.json' else json.load(open('$GITHUB_WORKSPACE/$PROBE_SET')))+json.load(open('$GITHUB_WORKSPACE/changes.json'))+json.load(open('$GITHUB_WORKSPACE/round1/changes.json')) if c['app']=='$app'][0])"); }
V(){ uv venv -q --python $1 /tmp/env; export VIRTUAL_ENV=/tmp/env; }
I(){ uv pip install -q "$@"; }
apt(){ sudo apt-get update -qq; sudo apt-get install -y -qq "$@" >/dev/null; }
case $app in
 healthchecks) get healthchecks/healthchecks; apt libcurl4-openssl-dev libssl-dev; V 3.14; I -r requirements.txt -r requirements-dev.txt pytest-django;;
 linkding) get sissbruecker/linkding; V $([ "$PROBE_SET" = v3_set.json ] && echo 3.13 || echo 3.15); uv sync -q --active --no-install-package uwsgi;;
 babybuddy) get babybuddy/babybuddy; V 3.13; I -r requirements.txt pytest pytest-django tblib;;
 bugsink) get bugsink/bugsink; V 3.14; I -r requirements.txt -r requirements.development.txt pytest pytest-django; git clone -q --depth 1 https://github.com/bugsink/event-samples /tmp/event-samples;;
 wger) get wger-project/wger; V 3.14; uv sync -q --active --frozen --group dev; I pytest-django;;
 recipes) get TandoorRecipes/recipes; apt libsasl2-dev libldap2-dev libssl-dev libxml2-dev libxmlsec1-dev libxmlsec1-dev libssl-dev libxslt-dev pkg-config; V 3.12; I -r requirements.txt pytest-django;;
 django-helpdesk) get django-helpdesk/django-helpdesk; V 3.13; uv sync -q --active --all-extras --all-groups || I -e .; I pytest-django;;
 mealie) get mealie-recipes/mealie; apt libsasl2-dev libldap2-dev libssl-dev; V "$(grep -oP 'python *= *"\K[0-9.]+' mise.toml | head -1)"; UV_FROZEN=1 uv sync -q --active --group dev;;
 lnbits) get lnbits/lnbits; V 3.12; UV_FROZEN=1 uv sync -q --active --group dev || UV_FROZEN=1 uv sync -q --active;;
esac
I api-shadow --no-deps; I pytest time-machine
