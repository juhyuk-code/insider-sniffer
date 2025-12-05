import structlog
from telegram import Update, Bot
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)
from typing import Optional

from .config import Settings
from .models import Alert
from .database import Database

logger = structlog.get_logger()


class TelegramAlertBot:
    """Telegram bot for sending insider trading alerts."""

    def __init__(self, settings: Settings, database: Database):
        self.settings = settings
        self.database = database
        self.bot: Optional[Bot] = None
        self.application: Optional[Application] = None

    async def initialize(self):
        """Initialize the Telegram bot."""
        self.application = (
            Application.builder()
            .token(self.settings.telegram_bot_token)
            .build()
        )
        self.bot = self.application.bot

        # Register command handlers
        self.application.add_handler(CommandHandler("start", self._cmd_start))
        self.application.add_handler(CommandHandler("help", self._cmd_help))
        self.application.add_handler(CommandHandler("status", self._cmd_status))
        self.application.add_handler(CommandHandler("recent", self._cmd_recent))
        self.application.add_handler(CommandHandler("settings", self._cmd_settings))

        logger.info("Telegram bot initialized")

    async def start(self):
        """Start the bot (for receiving commands)."""
        if self.application:
            await self.application.initialize()
            await self.application.start()
            await self.application.updater.start_polling()
            logger.info("Telegram bot started polling")

    async def stop(self):
        """Stop the bot."""
        if self.application:
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()
            logger.info("Telegram bot stopped")

    async def send_alert(self, alert: Alert):
        """Send an alert to the configured chat."""
        if not self.bot:
            logger.error("Bot not initialized")
            return

        try:
            message = alert.format_message()
            await self.bot.send_message(
                chat_id=self.settings.telegram_chat_id,
                text=message,
                parse_mode=ParseMode.MARKDOWN,
                disable_web_page_preview=True,
            )

            # Save alert to database
            await self.database.save_alert(
                wallet=alert.wallet,
                trade_id=alert.trade.id,
                market_title=alert.market_title,
                outcome=alert.outcome,
                price=alert.trade.price,
                size_usd=alert.trade.usd_value,
                upside_multiplier=alert.upside_multiplier,
                account_age_hours=alert.account_age_hours,
            )

            logger.info(
                "Alert sent",
                wallet=alert.wallet,
                market=alert.market_title,
            )

        except Exception as e:
            logger.error("Failed to send alert", error=str(e))

    async def send_message(self, text: str, parse_mode: str = ParseMode.MARKDOWN):
        """Send a generic message to the configured chat."""
        if not self.bot:
            logger.error("Bot not initialized")
            return

        try:
            await self.bot.send_message(
                chat_id=self.settings.telegram_chat_id,
                text=text,
                parse_mode=parse_mode,
                disable_web_page_preview=True,
            )
        except Exception as e:
            logger.error("Failed to send message", error=str(e))

    async def _cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command."""
        await update.message.reply_text(
            "👋 *Welcome to Insider Sniffer!*\n\n"
            "I monitor Polymarket for newly funded accounts making high-upside bets.\n\n"
            "Commands:\n"
            "/help - Show help\n"
            "/status - Show bot status\n"
            "/recent - Show recent alerts\n"
            "/settings - Show current settings",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def _cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command."""
        await update.message.reply_text(
            "*Insider Sniffer Help*\n\n"
            "This bot monitors Polymarket for potential insider trading patterns:\n\n"
            "• Newly funded accounts (< 1 week old)\n"
            "• Making large bets (> $100)\n"
            "• On low-probability outcomes (< 25%)\n\n"
            "*Commands:*\n"
            "/start - Start the bot\n"
            "/help - Show this help\n"
            "/status - Show scanning status\n"
            "/recent - Show recent alerts\n"
            "/settings - Show current detection settings",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def _cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command."""
        recent_alerts = await self.database.get_recent_alerts(limit=10)
        alert_count = len(recent_alerts)

        await update.message.reply_text(
            f"*Bot Status*\n\n"
            f"✅ Bot is running\n"
            f"📊 Alerts in last 24h: {alert_count}\n"
            f"⏱ Scan interval: {self.settings.scan_interval_seconds}s",
            parse_mode=ParseMode.MARKDOWN,
        )

    async def _cmd_recent(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /recent command."""
        alerts = await self.database.get_recent_alerts(limit=5)

        if not alerts:
            await update.message.reply_text("No recent alerts found.")
            return

        message = "*Recent Alerts:*\n\n"
        for alert in alerts:
            wallet = alert["wallet"]
            message += (
                f"• `{wallet[:8]}...{wallet[-6:]}`\n"
                f"  {alert['market_title'][:40]}...\n"
                f"  ${alert['size_usd']:.2f} @ {alert['price']:.2%}\n\n"
            )

        await update.message.reply_text(message, parse_mode=ParseMode.MARKDOWN)

    async def _cmd_settings(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /settings command."""
        await update.message.reply_text(
            f"*Current Settings:*\n\n"
            f"Min bet size: ${self.settings.min_bet_size_usd}\n"
            f"Max price threshold: {self.settings.max_price_threshold:.0%}\n"
            f"Account age range: {self.settings.min_account_age_hours}-{self.settings.max_account_age_hours}h\n"
            f"Scan interval: {self.settings.scan_interval_seconds}s",
            parse_mode=ParseMode.MARKDOWN,
        )
