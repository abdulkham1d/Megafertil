"""Issue an API token for a service (the agent worker). Prints the secret once.

manage.py create_service_token --name agent-worker
"""

from django.core.management.base import BaseCommand, CommandError

from core.models import ServiceToken


class Command(BaseCommand):
    help = "Create a service token for the internal API and print it once."

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True)

    def handle(self, *args, **options):
        name = options["name"]
        if ServiceToken.objects.filter(name=name).exists():
            raise CommandError(f"token {name!r} already exists; deactivate it in admin first")
        token, raw = ServiceToken.issue(name)
        self.stdout.write(f"{token.name}: {raw}")
        self.stdout.write("Store it in the worker's environment now; it is not shown again.")
