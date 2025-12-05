import structlog
from datetime import datetime
from typing import Optional

from .config import Settings
from .models import Trade, TradeSide, Alert, AccountActivity
from .polymarket_client import PolymarketClient
from .database import Database

logger = structlog.get_logger()


class InsiderDetector:
    """Detects potential insider trading patterns on Polymarket."""

    def __init__(
        self,
        settings: Settings,
        client: PolymarketClient,
        database: Database,
    ):
        self.settings = settings
        self.client = client
        self.database = database
        self._account_cache: dict[str, AccountActivity] = {}

    async def scan_for_alerts(self) -> list[Alert]:
        """Scan recent trades for potential insider activity."""
        alerts = []

        # Fetch recent BUY trades (we're looking for people buying low-probability outcomes)
        trades = await self.client.get_recent_trades(
            limit=self.settings.trades_per_scan,
            side=TradeSide.BUY,
        )

        logger.info("Scanning trades for alerts", trade_count=len(trades))

        for trade in trades:
            # Skip if we've already processed this trade
            if await self.database.is_trade_processed(trade.id):
                continue

            # Check if trade meets our criteria
            alert = await self._evaluate_trade(trade)
            if alert:
                alerts.append(alert)
                await self.database.mark_trade_processed(trade.id)

        logger.info("Scan complete", alerts_generated=len(alerts))
        return alerts

    async def _evaluate_trade(self, trade: Trade) -> Optional[Alert]:
        """Evaluate a trade for insider pattern."""
        # Filter 1: Check if it's a high-upside bet (low price)
        if trade.price > self.settings.max_price_threshold:
            return None

        # Filter 2: Check minimum bet size
        if trade.usd_value < self.settings.min_bet_size_usd:
            return None

        # Filter 3: Check account age
        account_activity = await self._get_account_activity(trade.taker)
        account_age = account_activity.account_age_hours

        if account_age < self.settings.min_account_age_hours:
            return None

        if account_age > self.settings.max_account_age_hours:
            return None

        # This trade matches our criteria - generate alert
        logger.info(
            "Alert triggered",
            wallet=trade.taker,
            market=trade.market_title or trade.market,
            price=trade.price,
            size=trade.usd_value,
            account_age_hours=account_age,
        )

        return Alert(
            wallet=trade.taker,
            trade=trade,
            account_age_hours=account_age,
            upside_multiplier=trade.upside_multiplier,
            market_title=trade.market_title or trade.market,
            outcome=trade.outcome or "Unknown",
        )

    async def _get_account_activity(self, wallet: str) -> AccountActivity:
        """Get account activity with caching."""
        if wallet not in self._account_cache:
            activity = await self.client.get_user_activity(wallet)
            self._account_cache[wallet] = activity

        return self._account_cache[wallet]

    def clear_cache(self):
        """Clear the account activity cache."""
        self._account_cache.clear()
