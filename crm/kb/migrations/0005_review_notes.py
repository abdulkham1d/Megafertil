from django.db import migrations


def fill_review_notes(apps, schema_editor):
    """Entries flagged before Phase 3b-1 have no note yet: fill it from the owner's list
    (CLAUDE.md §9) without touching notes an admin already wrote."""
    from kb.ingest.classify import REVIEW_NOTES

    KBEntry = apps.get_model("kb", "KBEntry")
    for entry in KBEntry.objects.filter(needs_review=True, review_note=""):
        note = REVIEW_NOTES.get(entry.number)
        if note:
            entry.review_note = note
            entry.save(update_fields=["review_note"])


class Migration(migrations.Migration):
    dependencies = [("kb", "0004_kbentry_review_note_kbreviewevent")]

    operations = [migrations.RunPython(fill_review_notes, migrations.RunPython.noop)]
