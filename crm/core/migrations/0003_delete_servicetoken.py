"""The service tokens served the internal API of the voice agent, removed on 2026-10-15
(owner: the project is the website and its Django admin). Only credentials for that API
are dropped; no content table."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("core", "0002_pgvector")]

    operations = [migrations.DeleteModel(name="ServiceToken")]
