# dir: tests
from django.contrib.auth.models import Permission
from django.test import TestCase
from helpdesk import settings as hs
from helpdesk.models import Queue, Ticket
from probe_kit import call
from .helpers import get_user
from helpdesk.models import TicketCC
from helpdesk.templated_email import send_templated_mail
from helpdesk.update_ticket import update_ticket


class Probe(TestCase):
    def _go(self, comment):
        q = Queue.objects.create(title="Q", slug="q", email_address="q@example.com", enable_notifications_on_email_events=True)
        t = Ticket.objects.create(queue=q, title="Broken", description="d", submitter_email="customer@example.com", assigned_to=get_user("owner", is_staff=True))
        TicketCC.objects.create(ticket=t, email="cc@example.com", can_view=True)
        call("update", update_ticket, get_user("boss", is_staff=True), t, comment=comment, public=True)

    def test_html(self):
        self._go('<a href="http://evil.example">click</a> <img src=x>')

    def test_lines_and_marks(self):
        self._go("one\r\ntwo & three\nfour")

    def test_plain(self):
        self._go("all fine")

    def test_context_kept(self):
        c = {"comment": "a <b>\r\nc", "ticket": {"title": "T"}, "queue": {"title": "Q"}}
        call("send", send_templated_mail, "updated_cc", c, "x@example.com", sender="q@example.com")
        call("context after", lambda: str(c["comment"]))
