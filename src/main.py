import asyncio
import signal
import structlog
from datetime import datetime

from .config import get_settings, Settings
from .database import Database
from .polymarket_client import PolymarketClient
from .detector import InsiderDetector
from .telegram_bot import TelegramAlertBot

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


class InsiderSniffer:
    """Main application orchestrator."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.running = False
        self._shutdown_event = asyncio.Event()

    async def run(self):
        """Run the insider sniffer bot."""
        logger.info("Starting Insider Sniffer...")

        async with Database(self.settings) as database:
            async with PolymarketClient(self.settings) as client:
                # Initialize components
                detector = InsiderDetector(self.settings, client, database)
                telegram_bot = TelegramAlertBot(self.settings, database)

                await telegram_bot.initialize()
                await telegram_bot.start()

                # Send startup message
                await telegram_bot.send_message(
                    f"🚀 *Insider Sniffer Started*\n\n"
                    f"Monitoring Polymarket for insider activity...\n"
                    f"Scan interval: {self.settings.scan_interval_seconds}s"
                )

                self.running = True
                logger.info(
                    "Insider Sniffer running",
                    scan_interval=self.settings.scan_interval_seconds,
                    min_bet_size=self.settings.min_bet_size_usd,
                    max_price=self.settings.max_price_threshold,
                )

                try:
                    await self._run_scan_loop(detector, telegram_bot, database)
                finally:
                    self.running = False
                    await telegram_bot.send_message("🛑 *Insider Sniffer Stopped*")
                    await telegram_bot.stop()

    async def _run_scan_loop(
        self,
        detector: InsiderDetector,
        telegram_bot: TelegramAlertBot,
        database: Database,
    ):
        """Run the main scanning loop."""
        scan_count = 0

        while not self._shutdown_event.is_set():
            try:
                scan_count += 1
                logger.info("Starting scan", scan_number=scan_count)

                # Scan for alerts
                alerts = await detector.scan_for_alerts()

                # Send each alert
                for alert in alerts:
                    await telegram_bot.send_alert(alert)
                    # Small delay between alerts to avoid rate limiting
                    await asyncio.sleep(1)

                # Clear account cache periodically to get fresh data
                if scan_count % 10 == 0:
                    detector.clear_cache()

                # Cleanup old records daily
                if scan_count % (86400 // self.settings.scan_interval_seconds) == 0:
                    await database.cleanup_old_processed_trades()

                logger.info(
                    "Scan complete",
                    scan_number=scan_count,
                    alerts_sent=len(alerts),
                )

            except Exception as e:
                logger.error("Error during scan", error=str(e))

            # Wait for next scan or shutdown
            try:
                await asyncio.wait_for(
                    self._shutdown_event.wait(),
                    timeout=self.settings.scan_interval_seconds,
                )
            except asyncio.TimeoutError:
                # Normal timeout, continue scanning
                pass

    def shutdown(self):
        """Signal the application to shut down."""
        logger.info("Shutdown requested")
        self._shutdown_event.set()


async def main():
    """Entry point."""
    settings = get_settings()
    sniffer = InsiderSniffer(settings)

    # Setup signal handlers
    loop = asyncio.get_event_loop()

    def handle_signal():
        sniffer.shutdown()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, handle_signal)

    await sniffer.run()


def run():
    """Run the application."""
    asyncio.run(main())


if __name__ == "__main__":
    run()
