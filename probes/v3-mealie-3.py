# dir: tests/unit_tests
from curl_cffi import CurlOpt
from mealie.pkgs.safehttp.transport import AsyncSafeTransport, SafeTransport
from probe_kit import call


def _options(cls, **k):
    t = cls(**k)
    return {str(getattr(a, "name", a)): str(b) for a, b in dict(t._session.curl_options or {}).items()}


def test_options():
    for cls in (SafeTransport, AsyncSafeTransport):
        call(cls.__name__, _options, cls)
        call(cls.__name__ + " own option", _options, cls, curl_options={CurlOpt.TIMEOUT: 3})
        call(cls.__name__ + " proxy", _options, cls, proxy="http://127.0.0.1:9")
