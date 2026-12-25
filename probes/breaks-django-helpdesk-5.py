# dir: tests
import pytest
from django.contrib.auth.models import User
from django.test import Client
from helpdesk.models import KBCategory, KBItem

pytestmark = pytest.mark.django_db


def _setup(slug):
    c = KBCategory.objects.create(title="Printing", slug=slug, description="About printers")
    i = KBItem.objects.create(category=c, title="Jam", question="Paper jam?", answer="Open the tray")
    client = Client()
    client.force_login(User.objects.create_superuser("u", "u@example.com", "pw"))
    return client, c, i


@pytest.mark.parametrize("slug", ["printers", "home_office-2"])
def test_pages(slug):
    client, c, i = _setup(slug)
    client.get("/kb/")
    client.get("/kb/%s/" % slug)
    client.get("/kb/%s" % slug)
    client.get("/kb_iframe/%s/" % slug)
    client.get("/kb/missing/")


@pytest.mark.parametrize("vote", ["up", "down", "sideways"])
def test_vote(vote):
    client, c, i = _setup("printers")
    url = "/kb/%d/vote/%s/" % (i.pk, vote)
    client.get(url)
    client.post(url)
    client.get("/kb/printers/")


def test_vote_from_page():
    client, c, i = _setup("printers")
    client.get("/kb/printers/?kbitem=%d" % i.pk, follow=True)
    client.get("/kb/%d/vote/" % i.pk)
