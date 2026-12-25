# dir: src/documents/tests
import datetime

import pytest
from django.contrib.auth.models import Permission, User
from rest_framework.test import APIClient

from documents.models import Correspondent, CustomField, CustomFieldInstance, Document, DocumentType, StoragePath, Tag
from documents.templating.filepath import validate_filepath_template_and_render
from probe_kit import call

pytestmark = pytest.mark.django_db

TEMPLATES = [
    "{{ document.title }}-{{ document.id }}-{{ document.pk }}",
    "{{ document.correspondent }}/{{ document.document_type }}",
    "{{ document.correspondent.name }}/{{ document.document_type.name }}/{{ document.storage_path.name }}",
    "{{ document.storage_path }}/{{ document.owner }}/{{ document.owner.username }}",
    "{{ document.owner.first_name }}-{{ document.owner.email }}",
    "{{ document.created.year }}/{{ document.added|datetime('%Y') }}/{{ document.created|localize_date('MMMM', 'de_DE') }}",
    "{{ document.modified.year }}-{{ document.created }}",
    "{% for t in document.tags.all() %}{{ t.name }},{% endfor %}",
    "{% for t in document.tags %}{{ t.name }},{% endfor %}",
    "{{ document.tags.first().name }}",
    "{{ document.archive_serial_number }}-{{ document.page_count }}-{{ document.mime_type }}",
    "{{ document.original_filename }}-{{ document.checksum }}",
    "{{ document.file_type }}-{{ document.get_public_filename() }}",
    "{{ document.custom_fields.all()|length }}",
    "{{ document|get_cf_value('Ref') }}-{{ custom_fields|get_cf_value('Ref') }}",
    "{% for c in document.custom_fields.all() %}{{ c.value }}{% endfor %}",
    "{{ document.content[:10] }}",
    "{{ document.source_type }}-{{ document.storage_type }}-{{ document.is_deleted }}",
    "{{ title }}/{{ correspondent }}/{{ tag_list }}/{{ custom_fields.Ref.value }}",
]


def _doc(owner):
    d = Document.objects.create(title="Bill", content="hello world text", checksum="abc", mime_type="application/pdf", original_filename="in.pdf", archive_serial_number=7,
                                page_count=2, created=datetime.date(2026, 3, 4), owner=owner, correspondent=Correspondent.objects.create(name="Acme"),
                                document_type=DocumentType.objects.create(name="Invoice"), storage_path=StoragePath.objects.create(name="sp", path="x/{{ title }}"))
    d.tags.add(Tag.objects.create(name="blue"), Tag.objects.create(name="red"))
    CustomFieldInstance.objects.create(document=d, field=CustomField.objects.create(name="Ref", data_type="string"), value_text="R-1")
    return d


@pytest.mark.parametrize("i", range(len(TEMPLATES)))
def test_template(i):
    d = _doc(User.objects.create_user("own", "own@example.com", "pw", first_name="Olga"))
    call("render", lambda: str(validate_filepath_template_and_render(TEMPLATES[i], d)))
    call("render no document", lambda: str(validate_filepath_template_and_render(TEMPLATES[i])))


@pytest.mark.parametrize("who", ["admin", "owner", "viewer", "stranger"])
def test_api(who):
    owner = User.objects.create_user("own", password="pw")
    d = _doc(owner)
    user = {"owner": owner, "admin": User.objects.create_superuser("boss", "b@example.com", "pw")}.get(who)
    if user is None:
        user = User.objects.create_user(who, password="pw")
        if who == "viewer":
            from guardian.shortcuts import assign_perm
            assign_perm("view_document", user, d)
    user.user_permissions.add(*Permission.objects.filter(codename__in=["add_storagepath", "view_storagepath", "view_document"]))
    c = APIClient()
    c.force_authenticate(user)
    c.post("/api/storage_paths/test/", {"document": d.pk, "path": "{{ title }}/{{ document.correspondent.name }}"}, format="json")
    c.post("/api/storage_paths/test/", {"document": 9999, "path": "{{ title }}"}, format="json")
