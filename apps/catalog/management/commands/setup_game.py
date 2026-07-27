"""Create a Game with Offerings for specified service types (idempotent)."""

from django.core.management.base import BaseCommand

from apps.catalog.services.setup_game import setup_game


class Command(BaseCommand):
    help = "Create a Game and its Offerings in one command. Idempotent — safe to re-run."

    def add_arguments(self, parser):
        parser.add_argument("--slug", required=True, help="Game slug (URL-safe, unique)")
        parser.add_argument("--name", required=True, help="Game display name")
        parser.add_argument(
            "--service-types",
            nargs="+",
            required=True,
            help="Service type codes to create Offerings for (e.g., account_rental)",
        )

    def handle(self, *args, **options):
        try:
            result = setup_game(
                slug=options["slug"],
                name=options["name"],
                service_type_codes=options["service_types"],
            )
        except ValueError as exc:
            self.stderr.write(self.style.ERROR(str(exc)))
            return

        if result.game_created:
            self.stdout.write(
                self.style.SUCCESS(f"Created game '{result.game.slug}' ({result.game.name})")
            )
        else:
            self.stdout.write(f"Game '{result.game.slug}' already exists.")

        for offering, created in result.offerings:
            action = "Created" if created else "Already exists"
            self.stdout.write(
                f"  {action}: offering {offering.game.slug} × {offering.service_type.code}"
            )
