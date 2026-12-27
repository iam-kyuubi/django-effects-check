# dir: tests
import json
import os
import socket
import subprocess
import sys
import threading
import time
from importlib import metadata

import pytest
from django.conf import settings
from django.test import RequestFactory, override_settings
from probe_kit import call


class Server:
    def __init__(self, hello=True, delay=0, silent=False, drop=()):
        self.hello, self.delay, self.silent, self.drop = hello, delay, silent, drop
        self.log = []
        self.s = socket.socket()
        self.s.bind(('127.0.0.1', 0))
        self.s.listen(50)
        self.port = self.s.getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            c, _ = self.s.accept()
            threading.Thread(target=self.serve, args=(c,), daemon=True).start()

    def serve(self, c):
        f = c.makefile('rb')
        queued = None
        try:
            while True:
                line = f.readline()
                if not line:
                    return
                args = []
                for _ in range(int(line[1:])):
                    n = int(f.readline()[1:])
                    args.append(f.read(n + 2)[:-2].decode('latin1'))
                cmd = args[0].upper()
                self.log.append(cmd)
                if self.silent:
                    continue
                if cmd in self.drop:
                    c.shutdown(socket.SHUT_RDWR)
                    c.close()
                    return
                reply = {'PING': b'+PONG\r\n', 'GET': b'$-1\r\n', 'INCRBY': b':1\r\n', 'EXISTS': b':1\r\n',
                         'HINCRBYFLOAT': b'$1\r\n1\r\n'}.get(cmd, b'+OK\r\n')
                if cmd == 'GET' and self.hello:
                    reply = b'_\r\n'
                if cmd == 'HELLO':
                    reply = b'%1\r\n$5\r\nproto\r\n:3\r\n' if self.hello else b"-ERR unknown command 'HELLO'\r\n"
                if cmd == 'CLIENT' and args[1].upper() == 'MAINT_NOTIFICATIONS':
                    reply = b'-ERR unknown subcommand\r\n'
                if cmd == 'MULTI':
                    queued = []
                elif cmd == 'EXEC':
                    reply = b'*%d\r\n' % len(queued) + b''.join(queued)
                    queued = None
                elif queued is not None:
                    queued.append(reply)
                    reply = b'+QUEUED\r\n'
                if cmd == 'GET' and self.delay:
                    time.sleep(self.delay)
                c.sendall(reply)
        except (OSError, ValueError):
            pass


def pretix_caches(tmp_path, port, extra=''):
    cfg = tmp_path / ('c%d.cfg' % port)
    cfg.write_text('[redis]\nlocation=redis://127.0.0.1:%d/0\n%s' % (port, extra))
    src = os.path.dirname(os.path.dirname(__import__('pretix').__file__))
    out = subprocess.run(
        [sys.executable, '-c', 'import json, pretix.settings as s; print("@@" + json.dumps(s.CACHES))'],
        env=dict(os.environ, PRETIX_CONFIG_FILE=str(cfg), PYTHONPATH=src), cwd=src, capture_output=True, text=True)
    lines = [x for x in out.stdout.splitlines() if x.startswith('@@')]
    assert lines, out.stderr[-2000:]
    return json.loads(lines[0][2:])


def client(tmp_path, port):
    from django_redis.cache import RedisCache
    conf = pretix_caches(tmp_path, port)['redis']
    cache = RedisCache(conf['LOCATION'], conf)
    return cache, cache.client.get_client()


def timed(fn, limit=100):
    res = {}

    def run():
        t = time.time()
        try:
            res['r'] = 'ok %r' % (fn(),)
        except Exception as e:
            res['r'] = '%s: %s' % (type(e).__name__, str(e)[:80])
        res['t'] = round(time.time() - t)

    th = threading.Thread(target=run, daemon=True)
    th.start()
    th.join(limit)
    return dict(res) or 'still pending after %ss' % limit


def test_versions():
    call('versions', lambda: {p: metadata.version(p) for p in ('redis', 'kombu', 'celery', 'django-redis')})
    call('kombu redis reqs', lambda: [r for r in metadata.requires('kombu') if r.startswith('redis')])
    call('celery redis reqs', lambda: [r for r in metadata.requires('celery') if 'redis' in r])


def test_defaults(tmp_path):
    def info():
        _, rc = client(tmp_path, 1)
        conn = rc.connection_pool.make_connection()
        r = conn.retry
        return {'settings': pretix_caches(tmp_path, 2)['redis']['OPTIONS'],
                'protocol': getattr(conn, 'protocol', None), 'socket_timeout': conn.socket_timeout,
                'connect_timeout': conn.socket_connect_timeout, 'retries': getattr(r, '_retries', None),
                'backoff': type(getattr(r, '_backoff', None)).__name__,
                'backoff_cap': getattr(getattr(r, '_backoff', None), '_cap', None)}
    call('pretix connection defaults', info)


@pytest.mark.parametrize('hello', [True, False])
def test_old_server(tmp_path, hello):
    srv = Server(hello=hello)
    cache, rc = client(tmp_path, srv.port)
    call('cache get', timed, lambda: cache.get('a'))
    call('set', timed, lambda: rc.set('a', '1', ex=10))
    call('incr', timed, lambda: rc.incr('a'))
    call('pipeline', timed, lambda: rc.pipeline().hincrbyfloat('m', 'k', 1).execute())
    call('commands', lambda: sorted(set(srv.log)))


@pytest.mark.parametrize('delay', [7, 13])
def test_slow(tmp_path, delay):
    srv = Server(delay=delay)
    _, rc = client(tmp_path, srv.port)
    call('slow get', timed, lambda: rc.get('a'), 150)
    call('gets sent', lambda: srv.log.count('GET'))


@pytest.mark.parametrize('cmd', ['INCRBY', 'EXEC'])
def test_dropped_reply(tmp_path, cmd):
    srv = Server(drop=(cmd,))
    _, rc = client(tmp_path, srv.port)
    if cmd == 'INCRBY':
        call('incr', timed, lambda: rc.incr('a'))
    else:
        call('metrics pipeline', timed, lambda: rc.pipeline().hincrbyfloat('m', 'k', 1).execute())
    call('times server got it', lambda: srv.log.count(cmd))


def test_refused(tmp_path):
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    _, rc = client(tmp_path, port)
    call('refused incr', timed, lambda: rc.incr('a'))

    def health():
        import django_redis
        from pretix.base.views.health import healthcheck
        orig = django_redis.get_redis_connection
        django_redis.get_redis_connection = lambda *a, **k: rc
        try:
            with override_settings(HAS_REDIS=True):
                return healthcheck(RequestFactory().get('/healthcheck/')).status_code
        finally:
            django_redis.get_redis_connection = orig
    with pytest.MonkeyPatch.context():
        call('healthcheck refused', timed, health)


@pytest.mark.django_db
def test_health_db(tmp_path):
    test_refused(tmp_path)


def test_silent(tmp_path):
    srv = Server(silent=True)
    _, rc = client(tmp_path, srv.port)
    call('silent server incr', timed, lambda: rc.incr('a'), 100)
    call('commands', lambda: len(srv.log))


def test_fake_redis_expiry():
    import tests.control.test_auth as m
    call('file', lambda: (m.__file__, sorted(k for k in vars(m.FakeRedis) if not k.startswith('__'))))

    def storage(**kw):
        f = m.FakeRedis()
        getattr(f, 'set')('k', '1', **kw)
        return f.storage
    call('ex=86400', storage, ex=86400)
    call('no ex', storage)
    call('ex=1', storage, ex=1)


@pytest.mark.parametrize('delay', [3, 7])
def test_slow_control(tmp_path, delay):
    srv = Server(delay=delay)
    _, rc = client(tmp_path, srv.port)
    call('get', timed, lambda: rc.get('a'))


@pytest.mark.django_db
def test_health_silent(tmp_path, monkeypatch):
    from pretix.base.views.health import healthcheck
    srv = Server(silent=True)
    _, rc = client(tmp_path, srv.port)
    monkeypatch.setattr('django_redis.get_redis_connection', lambda *a, **k: rc)
    with override_settings(HAS_REDIS=True):
        call('healthcheck silent', lambda: healthcheck(RequestFactory().get('/healthcheck/')).status_code)
    call('commands', lambda: srv.log)


def test_retry_defaults(tmp_path):
    import redis
    from redis.sentinel import Sentinel

    def r(pool):
        c = pool.connection_class(**pool.connection_kwargs) if 'Sentinel' not in type(pool).__name__ else pool.make_connection()
        return (getattr(c.retry, '_retries', None), c.socket_timeout, c.protocol)
    call('bare Redis()', lambda: redis.Redis().get_retry().__dict__.get('_retries'))
    call('from_url pool', lambda: r(redis.ConnectionPool.from_url('redis://127.0.0.1:1/0')))
    call('sentinel pool', lambda: r(Sentinel([('127.0.0.1', 1)]).master_for('m', redis_class=redis.Redis).connection_pool))
