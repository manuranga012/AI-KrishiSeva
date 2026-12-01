"""
Scheduled or manual market price synchronization command for AI-KrishiSeva.
Usage: python manage.py sync_market_prices [--state Karnataka] [--no-demo]
"""

from django.core.management.base import BaseCommand

from ai_ml.market_sync import sync_market_prices


class Command(BaseCommand):
    help = "Syncs official data.gov.in/Agmarknet market prices (when configured) and deduplicated sample series."

    def add_arguments(self, parser):
        parser.add_argument("--state", default="Karnataka", help="Optional state filter for data.gov.in API")
        parser.add_argument("--no-demo", action="store_true", help="Skip refreshing demo market records")

    def handle(self, *args, **options):
        summary = sync_market_prices(
            state_filter=options["state"],
            include_demo_refresh=not options["no_demo"],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Market sync done: status={summary['live_api_status']}, "
                f"live_inserted={summary['live_inserted']}, demo_added={summary['demo_records_added']}, "
                f"total_records={summary['total_records']}"
            )
        )
