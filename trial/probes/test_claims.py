# dir: documents/tests
import logging
from pathlib import Path

import pytest
from django.contrib.auth.models import User
from probe_kit import call

from documents.file_handling import generate_filename
from documents.models import Correspondent, CustomField, CustomFieldInstance
from documents.models import Document, DocumentType, Note, StoragePath, Tag
from documents.templating.environment import JinjaEnvironment
from documents.templating.filepath import validate_filepath_template_and_render as render


def make(owner=None, path=None, **kw):
    c = Correspondent.objects.create(name="Acme")
    t = DocumentType.objects.create(name="Invoice")
    d = Document.objects.create(
        title="Doc", mime_type="application/pdf", checksum="1", owner=owner,
        correspondent=c, document_type=t, storage_path=path, **kw,
    )
    d.tags.add(Tag.objects.create(name="red"))
    Note.objects.create(document=d, note="hello", user=owner)
    f = CustomField.objects.create(name="N", data_type=CustomField.FieldDataType.INT)
    CustomFieldInstance.objects.create(document=d, field=f, value_int=4)
    return Document.objects.get(pk=d.pk)


REMOVED = [
    "{{ document.tags.all() | list | length }}",
    "{% for t in document.tags.all() %}{{ t.name }}{% endfor %}",
    "{{ document.storage_path.name }}",
    "{{ document.correspondent.slug }}",
    "{{ document.correspondent.match }}",
    "{{ document.storage_type }}",
    "{{ document.file_type }}",
    "{{ document.created_date }}",
    "{{ document.notes.all() | list | length }}",
    "{{ document.custom_fields.all() | list | length }}",
    "{{ document.title }}",
]

OBJS = [
    "{{ document.correspondent }}",
    "{{ document.document_type }}",
    "{{ document.storage_path }}",
    "{{ document.owner }}",
    "{% if document.correspondent == 'Acme' %}yes{% else %}no{% endif %}",
    "{% if document.correspondent|string == 'Acme' %}yes{% else %}no{% endif %}",
    "{% if document.owner|string == 'bob' %}yes{% else %}no{% endif %}",
    "{% if 'Acme' in document.correspondent|string %}yes{% else %}no{% endif %}",
]


@pytest.mark.django_db
def test_render_removed(settings, caplog):
    u = User.objects.create_user("bob")
    sp = StoragePath.objects.create(name="SPname", path="x/{{ title }}")
    d = make(owner=u, path=sp)
    for e in REMOVED:
        caplog.clear()
        call("render " + e, render, e, d)
        call("log " + e, lambda: [r.levelname + " " + r.getMessage() for r in caplog.records])


@pytest.mark.django_db
def test_render_objects(settings):
    u = User.objects.create_user("bob")
    sp = StoragePath.objects.create(name="SPname", path="x/{{ title }}")
    d = make(owner=u, path=sp)
    for e in OBJS:
        call("render " + e, render, e, d)
        settings.FILENAME_FORMAT = None
        sp.path = e
        d.storage_path = sp
        call("filename " + e, lambda: str(generate_filename(d)))


@pytest.mark.django_db
def test_move(settings, tmp_path):
    for n in ("ORIGINALS_DIR", "ARCHIVE_DIR", "THUMBNAIL_DIR"):
        p = tmp_path / n
        p.mkdir()
        setattr(settings, n, p.resolve())
    settings.MEDIA_ROOT = tmp_path.resolve()
    settings.MEDIA_LOCK = tmp_path / "lock"
    settings.FILENAME_FORMAT = "{{ document.file_type }}x/{{ title }}"
    (settings.ORIGINALS_DIR / ".pdfx").mkdir()
    (settings.ORIGINALS_DIR / ".pdfx" / "Doc.pdf").write_text("a")
    d = Document.objects.create(title="Doc", mime_type="application/pdf", checksum="9",
                                filename=".pdfx/Doc.pdf")
    d.save()
    d.refresh_from_db()
    call("filename after save", lambda: d.filename)
    call("files", lambda: sorted(str(p.relative_to(settings.ORIGINALS_DIR)) for p in settings.ORIGINALS_DIR.rglob("*.pdf")))


@pytest.mark.django_db
def test_validate_api(client):
    admin = User.objects.create_superuser("admin", password="p")
    client.force_login(admin)
    for i, e in enumerate(REMOVED + [
        "{{ document.storage_path.name | default('z') }}",
        "{% if title == 'nomatch' %}{{ document.file_type }}{% endif %}ok",
        "{{ document.owner.username }}",
        "{{ document.correspondent }}",
    ]):
        sp = StoragePath.objects.create(name=f"s{i}", path=e)
        call("patch unchanged " + e, client.patch, f"/api/storage_paths/{sp.pk}/",
             {"path": e}, content_type="application/json")
        call("patch name only " + e, client.patch, f"/api/storage_paths/{sp.pk}/",
             {"name": f"n{i}"}, content_type="application/json")


@pytest.mark.django_db
def test_security(monkeypatch, caplog):
    d = make()
    for label in ("normal", "sandbox block removed"):
        if label != "normal":
            monkeypatch.setattr(JinjaEnvironment, "is_safe_callable", lambda self, o: True)
        for e in ("{{ document.save() }}", "{{ document.delete() }}"):
            if label != "normal" and "delete" in e:
                continue
            caplog.clear()
            call(label + " " + e, render, e, d)
            call(label + " log " + e, lambda: [r.getMessage() for r in caplog.records])


@pytest.mark.django_db
def test_endpoint_forbidden(client):
    owner = User.objects.create_user("o")
    other = User.objects.create_superuser("adm") if False else User.objects.create_user("x")
    from django.contrib.auth.models import Permission
    other.user_permissions.add(*Permission.objects.filter(codename__endswith="storagepath"))
    d = make(owner=owner)
    client.force_login(other)
    call("test other", client.post, "/api/storage_paths/test/",
         {"document": d.pk, "path": "{{ title }}"}, content_type="application/json")
