# dir: webhooks
from datetime import timedelta
from unittest.mock import patch
from django.db import DatabaseError, connection, transaction
from django.test import TestCase
from django.utils import timezone
from core import models
from probe_kit import call
from webhooks.models import WebhookEndpoint


class Probe(TestCase):
    def _child(self, name="A"):
        with transaction.atomic():
            c = models.Child.objects.create(first_name=name, last_name="X", birth_date=timezone.now().date() - timedelta(days=9))
            n = models.Child.objects.count()
        return c.pk, n

    def test_no_endpoint(self):
        call("save", self._child)

    def test_lookup_fails(self):
        def boom(*a, **k):
            raise DatabaseError("no such table")
        with patch.object(WebhookEndpoint.objects, "filter", boom):
            call("save", self._child)

    def test_lookup_fails_and_aborts_the_transaction(self):
        def boom(*a, **k):
            connection.needs_rollback = True  # what a database such as PostgreSQL does after a failed statement
            raise DatabaseError("current transaction is aborted")
        with patch.object(WebhookEndpoint.objects, "filter", boom):
            call("save", self._child)
        call("saved", lambda: models.Child.objects.count())
