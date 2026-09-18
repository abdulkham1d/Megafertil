"""Create the demo users used by README/QA: one admin, one consultant.

    manage.py create_demo_users            # passwords from DEMO_*_PASSWORD env vars
    manage.py create_demo_users --reset    # also reset passwords of existing users

Idempotent: existing users are left alone unless --reset. Never run in production.
"""

import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

from core.roles import ADMIN_GROUP, CONSULTANT_GROUP, ensure_roles

User = get_user_model()

DEMO_USERS = (
    ("admin", "DEMO_ADMIN_PASSWORD", ADMIN_GROUP, True),
    ("consultant", "DEMO_CONSULTANT_PASSWORD", CONSULTANT_GROUP, False),
)


class Command(BaseCommand):
    help = "Create demo admin and consultant users (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="reset existing passwords")

    def handle(self, *args, **options):
        ensure_roles()
        for username, env_name, group_name, superuser in DEMO_USERS:
            password = os.environ.get(env_name)
            if not password:
                raise CommandError(f"{env_name} is not set")
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"is_staff": True, "is_superuser": superuser},
            )
            if created or options["reset"]:
                user.set_password(password)
                user.is_staff = True
                user.is_superuser = superuser
                user.save()
            user.groups.set([Group.objects.get(name=group_name)])
            self.stdout.write(f"{'created' if created else 'exists '} {username} ({group_name})")
