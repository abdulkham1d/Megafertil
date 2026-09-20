from django.db import migrations

# Phase 3a statuses -> TZ §10 pipeline (docs/DECISIONS.md 2026-09-20). `closed` stays.
FORWARD = {"in_progress": "manager_contacted", "callback": "qualified", "ordered": "order_placed"}
BACKWARD = {
    "test_done": "new",
    "qualified": "callback",
    "manager_contacted": "in_progress",
    "order_placed": "ordered",
    "paid": "ordered",
    "delivered": "ordered",
    "repeat": "ordered",
}


def forward(apps, schema_editor):
    Lead = apps.get_model("leads", "Lead")
    for old, new in FORWARD.items():
        Lead.objects.filter(status=old).update(status=new)


def backward(apps, schema_editor):
    Lead = apps.get_model("leads", "Lead")
    for new, old in BACKWARD.items():
        Lead.objects.filter(status=new).update(status=old)


class Migration(migrations.Migration):
    dependencies = [("leads", "0002_lead_website_fields")]

    operations = [migrations.RunPython(forward, backward)]
