import aiohttp
import structlog
from datetime import datetime
from typing import Optional

from .config import Settings
from .models import Trade, TradeSide, AccountActivity, Market

logger = structlog.get_logger()


class PolymarketClient:
    """Client for interacting with Polymarket APIs."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.data_api = settings.polymarket_data_api
        self.gamma_api = settings.polymarket_gamma_api
        self._session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self):
        self._session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._session:
            await self._session.close()

    @property
    def session(self) -> aiohttp.ClientSession:
        if self._session is None:
            raise RuntimeError("Client not initialized. Use 'async with' context manager.")
        return self._session

    async def get_recent_trades(
        self,
        limit: int = 500,
        offset: int = 0,
        side: Optional[TradeSide] = None,
    ) -> list[Trade]:
        """Fetch recent trades from all markets."""
        params = {
            "limit": limit,
            "offset": offset,
        }
        if side:
            params["side"] = side.value

        url = f"{self.data_api}/trades"

        try:
            async with self.session.get(url, params=params) as response:
                response.raise_for_status()
                data = await response.json()

            trades = []
            for item in data:
                try:
                    trade = self._parse_trade(item)
                    trades.append(trade)
                except Exception as e:
                    logger.warning("Failed to parse trade", error=str(e), trade_data=item)

            logger.info("Fetched trades", count=len(trades))
            return trades

        except aiohttp.ClientError as e:
            logger.error("Failed to fetch trades", error=str(e))
            return []

    async def get_user_activity(self, wallet: str) -> AccountActivity:
        """Get activity history for a wallet to determine account age."""
        url = f"{self.data_api}/activity"
        params = {
            "user": wallet,
            "limit": 1,
            "sortBy": "TIMESTAMP",
            "sortDirection": "ASC",
        }

        try:
            async with self.session.get(url, params=params) as response:
                response.raise_for_status()
                data = await response.json()

            if data:
                first_activity = data[0]
                timestamp_ms = first_activity.get("timestamp")
                if timestamp_ms:
                    first_trade_timestamp = datetime.utcfromtimestamp(timestamp_ms / 1000)
                else:
                    first_trade_timestamp = None
            else:
                first_trade_timestamp = None

            # Get total activity count
            stats_params = {
                "user": wallet,
                "limit": 500,
            }
            async with self.session.get(url, params=stats_params) as response:
                response.raise_for_status()
                all_activity = await response.json()

            total_volume = sum(
                float(a.get("usdcSize", 0) or 0)
                for a in all_activity
                if a.get("type") == "TRADE"
            )

            return AccountActivity(
                wallet=wallet,
                first_trade_timestamp=first_trade_timestamp,
                total_trades=len([a for a in all_activity if a.get("type") == "TRADE"]),
                total_volume_usd=total_volume,
            )

        except aiohttp.ClientError as e:
            logger.error("Failed to fetch user activity", wallet=wallet, error=str(e))
            return AccountActivity(wallet=wallet)

    async def get_market(self, condition_id: str) -> Optional[Market]:
        """Get market details from Gamma API."""
        url = f"{self.gamma_api}/markets"
        params = {"id": condition_id}

        try:
            async with self.session.get(url, params=params) as response:
                response.raise_for_status()
                data = await response.json()

            if data and len(data) > 0:
                market_data = data[0]
                return self._parse_market(market_data)

            return None

        except aiohttp.ClientError as e:
            logger.error("Failed to fetch market", condition_id=condition_id, error=str(e))
            return None

    def _parse_trade(self, data: dict) -> Trade:
        """Parse trade data from API response."""
        # Handle timestamp - API returns milliseconds
        timestamp = data.get("timestamp") or data.get("matchTime")
        if isinstance(timestamp, (int, float)):
            timestamp = datetime.utcfromtimestamp(timestamp / 1000)
        elif isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        else:
            timestamp = datetime.utcnow()

        return Trade(
            id=data.get("id", ""),
            taker=data.get("taker", data.get("trader", "")),
            maker=data.get("maker", ""),
            market=data.get("market", data.get("conditionId", "")),
            asset=data.get("asset", data.get("tokenId", "")),
            side=TradeSide(data.get("side", "BUY")),
            size=float(data.get("size", 0)),
            price=float(data.get("price", 0)),
            timestamp=timestamp,
            transaction_hash=data.get("transactionHash"),
            outcome=data.get("outcome"),
            market_slug=data.get("marketSlug"),
            market_title=data.get("title", data.get("marketTitle")),
            event_slug=data.get("eventSlug"),
        )

    def _parse_market(self, data: dict) -> Market:
        """Parse market data from Gamma API response."""
        import json

        # Parse outcome prices if they're JSON strings
        outcome_prices = data.get("outcomePrices", [])
        if isinstance(outcome_prices, str):
            try:
                outcome_prices = json.loads(outcome_prices)
            except json.JSONDecodeError:
                outcome_prices = []

        # Parse outcomes
        outcomes = data.get("outcomes", [])
        if isinstance(outcomes, str):
            try:
                outcomes = json.loads(outcomes)
            except json.JSONDecodeError:
                outcomes = []

        return Market(
            id=data.get("id", ""),
            condition_id=data.get("conditionId", ""),
            question=data.get("question", ""),
            slug=data.get("slug"),
            end_date_iso=data.get("endDateIso"),
            outcome_prices=[float(p) for p in outcome_prices] if outcome_prices else [],
            outcomes=outcomes,
            tokens=data.get("tokens", []),
            volume=float(data.get("volume", 0)) if data.get("volume") else None,
            liquidity=float(data.get("liquidity", 0)) if data.get("liquidity") else None,
            active=data.get("active", True),
        )
