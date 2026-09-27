"""Store the repo's free-test definition (`website/test_definition.yaml`) as a NEW
`TestDefinition` row: an unapproved draft with the version the file states (B2-1).

A stored row is never overwritten: any edit would void the client's approval, and a
session in progress finishes on the text it started with. The public site keeps serving
the newest approved row until the client approves the new one in admin; only
WEBSITE_TEST_PREVIEW shows the draft before that.

Idempotent: when a row already holds exactly this text, nothing happens. A changed text
must carry a version above every stored one.
"""

from __future__ import annotations

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from website.models import TestDefinition
from website.testing import DEFINITION_PATH, DefinitionError, checksum, parse_definition


class Command(BaseCommand):
    help = "Store the test definition file as a new unapproved draft row when its text changed."

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            default=str(DEFINITION_PATH),
            help="definition YAML to load (default: the repo's website/test_definition.yaml)",
        )

    def handle(self, *args, path: str, **options):
        text = Path(path).read_text(encoding="utf-8")
        try:
            definition = parse_definition(text)
        except DefinitionError as exc:
            raise CommandError(f"invalid definition: {exc}") from exc
        same = TestDefinition.objects.filter(checksum=checksum(text)).order_by("-version").first()
        if same is not None:
            state = "approved" if same.approved else "draft"
            self.stdout.write(f"unchanged: v{same.version} ({state}) already has this text")
            return
        newest = TestDefinition.current()
        if newest is not None and definition.version <= newest.version:
            raise CommandError(
                f"the file says version {definition.version} but v{newest.version} is stored "
                "with a different text: bump `version:` in the file (a stored row is never "
                "overwritten, that would void its approval)"
            )
        row = TestDefinition.objects.create(version=definition.version, yaml_text=text)
        self.stdout.write(
            f"created v{row.version} as an unapproved draft; the public site keeps the "
            "newest approved version until the client approves this one in admin"
        )
