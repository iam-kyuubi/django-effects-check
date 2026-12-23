# dir: tests
from django.contrib.auth.models import Permission
from django.test import TestCase
from helpdesk import settings as hs
from helpdesk.models import Queue, Ticket
from probe_kit import call
from .helpers import get_user
from helpdesk.models import FollowUp
from helpdesk.update_ticket import update_ticket


class Probe(TestCase):
    def _go(self, title, comment, public=True):
        q = Queue.objects.create(title="Q & A", slug="q", email_address="q@example.com", enable_notifications_on_email_events=True)
        t = Ticket.objects.create(queue=q, title=title, description="d", submitter_email="customer@example.com")
        call("update", update_ticket, get_user("boss", is_staff=True), t, comment=comment, public=public)
        call("stored", lambda: [f.comment for f in FollowUp.objects.all()])

    def test_variable_with_marks(self):
        self._go("O'Brien & Sons <b>", "About {{ ticket.title }} in {{ queue.title }}")

    def test_variable_plain(self):
        self._go("Broken", "About {{ ticket.title }}")

    def test_marks_typed_by_staff(self):
        self._go("Broken", "a < b & c, {% now 'Y' %} <script>x</script>")

    def test_filters(self):
        self._go("A & B", "{{ ticket.title|upper }} {{ ticket.title|escape }} {{ ticket.title|safe }}")
