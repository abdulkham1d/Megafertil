"""Compile every locale/*/LC_MESSAGES/django.po to .mo without the gettext binary.

    manage.py compile_translations

Run after editing a .po file (the entrypoint runs it on every container start).
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.mo import POError, compile_file


class Command(BaseCommand):
    help = "Compile .po catalogues to .mo (pure Python)."

    def handle(self, *args, **options):
        compiled = 0
        for locale_dir in settings.LOCALE_PATHS:
            for po in sorted(locale_dir.glob("*/LC_MESSAGES/*.po")):
                try:
                    mo = compile_file(po)
                except POError as exc:
                    raise CommandError(f"{po}: {exc}") from exc
                self.stdout.write(f"{po.relative_to(locale_dir)} -> {mo.name}")
                compiled += 1
        if not compiled:
            self.stdout.write("no catalogues found")
