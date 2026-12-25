"""Settings of two apps before they had a test settings module."""
try:
    import quicktest  # django-helpdesk handed them to settings.configure()

    class Stop(Exception):
        pass

    class Catch:
        def configure(self, **k):
            globals().update({x: v for x, v in k.items() if x.isupper()})
            raise Stop

    quicktest.settings = Catch()
    try:
        quicktest.QuickDjangoTest("helpdesk")
    except Stop:
        pass
except ModuleNotFoundError:
    from wger.settings_global import *  # wger wrote a small file with `wger create-settings`

    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
    SECRET_KEY = "dummy-key"
    SITE_URL = "http://localhost:8000"
    MEDIA_ROOT, MEDIA_URL = "/tmp/wger-test", "/media/"
    RECAPTCHA_PUBLIC_KEY = RECAPTCHA_PRIVATE_KEY = ""
    EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
SECRET_KEY = globals().get("SECRET_KEY") or "dummy-key"
