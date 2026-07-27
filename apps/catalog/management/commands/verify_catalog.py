"""Verify catalog completeness — catch missing offerings and stale chains."""

from django.core.management.base import BaseCommand

from apps.catalog.services.verify_catalog import verify_catalog


class Command(BaseCommand):
    help = (
        "Verify catalog completeness: every active game/service type has an "
        "active offering, no active offering references an inactive parent."
    )

    def handle(self, *args, **options):
        result = verify_catalog()

        if result.is_clean:
            self.stdout.write(self.style.SUCCESS("Catalog is complete — no gaps found."))
            return

        self.stdout.write(
            self.style.ERROR(f"Found {len(result.gaps)} gap(s):\n")
        )
        self.stdout.write(f"{'Check':<35} {'Model':<15} {'ID':<20} Detail")
        self.stdout.write("-" * 100)
        for gap in result.gaps:
            self.stdout.write(
                f"{gap.check:<35} {gap.model:<15} {gap.identifier:<20} {gap.detail}"
            )

        raise SystemExit(1)
