"""
Scheduled or manual AGMARKNET / data.gov.in market price synchronization command.
Usage examples:
  python manage.py sync_market_prices --state Karnataka
  python manage.py sync_market_prices --state "" --commodity Copra --max-pages 5
  python manage.py sync_market_prices --import-file agmarknet_daily.csv
  python manage.py sync_market_prices --show-schedule
"""

from django.core.management.base import BaseCommand, CommandError

from ai_ml.market_sync import import_official_file, sync_market_prices


class Command(BaseCommand):
    help = "Syncs live AGMARKNET market prices from data.gov.in (or official CSV/JSON export) and supports scheduled runs."

    def add_arguments(self, parser):
        parser.add_argument("--state", default="Karnataka", help="Optional state filter (pass empty '' for all states)")
        parser.add_argument("--commodity", default="", help="Optional commodity filter (e.g., Copra, Ragi, Tomato)")
        parser.add_argument("--limit", type=int, default=100, help="Records per API page (1-1000)")
        parser.add_argument("--max-pages", type=int, default=3, help="Maximum API pages to fetch per sync")
        parser.add_argument("--import-file", default="", help="Import an officially downloaded data.gov.in CSV or JSON file")
        parser.add_argument("--with-demo", action="store_true", help="Also refresh flagged demo sample series")
        parser.add_argument("--no-demo", action="store_true", help="Skip refreshing demo market records (default behavior)")
        parser.add_argument("--show-schedule", action="store_true", help="Print cron & Windows Task Scheduler commands")

    def handle(self, *args, **options):
        if options["show_schedule"]:
            self.stdout.write(
                "Linux/macOS Cron (daily at 08:30 IST):\n"
                "  30 8 * * * cd /path/to/agro && python manage.py sync_market_prices --state Karnataka\n\n"
                "Windows Task Scheduler (daily at 08:30):\n"
                '  schtasks /create /tn "AI-KrishiSeva-MarketSync" /tr "python d:\\agro\\manage.py sync_market_prices --state Karnataka" /sc daily /st 08:30\n'
            )
            return

        import_path = (options.get("import_file") or "").strip()
        if import_path:
            try:
                summary = import_official_file(import_path)
            except Exception as exc:
                raise CommandError(f"Failed to import official market file '{import_path}': {exc}")
            self.stdout.write(
                self.style.SUCCESS(
                    f"Official file import done: inserted={summary['live_inserted']}, "
                    f"updated={summary['live_updated']}, skipped={summary['live_skipped']}, "
                    f"live_total={summary['live_records_count']}"
                )
            )
            return

        include_demo = bool(options.get("with_demo")) and not bool(options.get("no_demo"))
        summary = sync_market_prices(
            state_filter=options["state"],
            commodity_filter=options["commodity"],
            include_demo_refresh=include_demo,
            limit=options["limit"],
            max_pages=options["max_pages"],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Market sync done: status={summary['live_api_status']}, "
                f"live_inserted={summary['live_inserted']}, live_updated={summary['live_updated']}, "
                f"demo_added={summary['demo_records_added']}, "
                f"live_total={summary['live_records_count']}, demo_total={summary['demo_records_count']}"
            )
        )
