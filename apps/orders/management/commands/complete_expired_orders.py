"""Mark paid/active orders past ends_at as completed and free listings."""

from django.core.management.base import BaseCommand

from apps.orders.services import complete_expired_orders



class Command(BaseCommand):
    help = "Complete rental orders whose ends_at has passed (check-on-read / passive timer)."

    def handle(self, *args, **options):
        count = complete_expired_orders()
        self.stdout.write(self.style.SUCCESS(f"Completed {count} order(s)."))
