"""Enable the pgvector extension (PostgreSQL only; no-op on SQLite for local tests).

The embedding column on KBEntry arrives in Phase 1; the extension is created here so
`docker compose up` leaves the database ready for it.
"""

from django.db import migrations


def create_extension(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("CREATE EXTENSION IF NOT EXISTS vector")


def noop(apps, schema_editor):
    pass  # never drop the extension: other schemas may depend on it


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(create_extension, noop)]
