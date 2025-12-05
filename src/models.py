from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class TradeSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class Trade(BaseModel):
    """Represents a trade from the Polymarket Data API."""

    id: str
    taker: str = Field(description="Wallet address of the taker")
    maker: str = Field(description="Wallet address of the maker")
    market: str = Field(description="Condition ID of the market")
    asset: str = Field(description="Token ID")
    side: TradeSide
    size: float = Field(description="Number of tokens traded")
    price: float = Field(description="Price per token (0-1)")
    timestamp: datetime
    transaction_hash: Optional[str] = None
    outcome: Optional[str] = None
    market_slug: Optional[str] = None
    market_title: Optional[str] = None
    event_slug: Optional[str] = None

    @property
    def usd_value(self) -> float:
        """Calculate USD value of the trade."""
        return self.size * self.price

    @property
    def potential_payout(self) -> float:
        """Calculate potential payout if outcome wins."""
        return self.size

    @property
    def upside_multiplier(self) -> float:
        """Calculate the potential upside multiplier."""
        if self.price > 0:
            return 1 / self.price
        return 0


class AccountActivity(BaseModel):
    """Represents activity history for an account."""

    wallet: str
    first_trade_timestamp: Optional[datetime] = None
    total_trades: int = 0
    total_volume_usd: float = 0

    @property
    def account_age_hours(self) -> float:
        """Calculate account age in hours from first trade."""
        if self.first_trade_timestamp:
            delta = datetime.utcnow() - self.first_trade_timestamp
            return delta.total_seconds() / 3600
        return 0


class Market(BaseModel):
    """Represents a market from the Gamma API."""

    id: str
    condition_id: str
    question: str
    slug: Optional[str] = None
    end_date_iso: Optional[str] = None
    outcome_prices: list[float] = Field(default_factory=list)
    outcomes: list[str] = Field(default_factory=list)
    tokens: list[dict] = Field(default_factory=list)
    volume: Optional[float] = None
    liquidity: Optional[float] = None
    active: bool = True


class Alert(BaseModel):
    """Represents an alert to be sent."""

    wallet: str
    trade: Trade
    account_age_hours: float
    upside_multiplier: float
    market_title: str
    outcome: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    def format_message(self) -> str:
        """Format alert as Telegram message."""
        return (
            f"🚨 *New Insider Alert*\n\n"
            f"*Wallet:* `{self.wallet[:8]}...{self.wallet[-6:]}`\n"
            f"*Account Age:* {self.account_age_hours:.1f} hours\n\n"
            f"*Market:* {self.market_title}\n"
            f"*Bet:* {self.outcome}\n"
            f"*Size:* ${self.trade.usd_value:,.2f}\n"
            f"*Price:* {self.trade.price:.2%}\n"
            f"*Potential Payout:* ${self.trade.potential_payout:,.2f}\n"
            f"*Upside:* {self.upside_multiplier:.1f}x\n\n"
            f"[View Market](https://polymarket.com/event/{self.trade.event_slug or self.trade.market_slug})"
        )
