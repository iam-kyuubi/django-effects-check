# dir: tests
from django.test import TestCase
from helpdesk.models import Queue, Ticket, TicketCC
from helpdesk.update_ticket import update_ticket
from probe_kit import call
from .helpers import get_user


class Probe(TestCase):
    def _update(self, public):
        q = Queue.objects.create(title="Q", slug="q", email_address="q@example.com", enable_notifications_on_email_events=True)
        t = Ticket.objects.create(queue=q, title="Broken", description="d", submitter_email="customer@example.com")
        TicketCC.objects.create(ticket=t, email="outside@example.com", can_view=True)
        TicketCC.objects.create(ticket=t, user=get_user("plain"), can_view=True)
        TicketCC.objects.create(ticket=t, user=get_user("colleague", is_staff=True), can_view=True)
        call("update", update_ticket, get_user("boss", is_staff=True), t, comment="the customer is late on payments", public=public)

    def test_private(self):
        self._update(False)

    def test_public(self):
        self._update(True)
