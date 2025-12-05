import aiosqlite
import structlog
from pathlib import Path
from datetime import datetime
from typing import Optional

from .config import Settings

logger = structlog.get_logger()


class Database:
    """SQLite database for tracking processed trades and alerts."""

    def __init__(self, settings: Settings):
        self.db_path = Path(settings.database_path)
        self._connection: Optional[aiosqlite.Connection] = None

    async def __aenter__(self):
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def initialize(self):
        """Initialize database connection and create tables."""
        # Ensure directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._connection = await aiosqlite.connect(self.db_path)

        # Create tables
        await self._connection.executescript("""
            CREATE TABLE IF NOT EXISTS processed_trades (
                trade_id TEXT PRIMARY KEY,
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wallet TEXT NOT NULL,
                trade_id TEXT NOT NULL,
                market_title TEXT,
                outcome TEXT,
                price REAL,
                size_usd REAL,
                upside_multiplier REAL,
                account_age_hours REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS tracked_wallets (
                wallet TEXT PRIMARY KEY,
                first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                total_alerts INTEGER DEFAULT 0,
                notes TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_processed_trades_timestamp
            ON processed_trades(processed_at);

            CREATE INDEX IF NOT EXISTS idx_alerts_wallet
            ON alerts(wallet);

            CREATE INDEX IF NOT EXISTS idx_alerts_created
            ON alerts(created_at);
        """)
        await self._connection.commit()

        logger.info("Database initialized", path=str(self.db_path))

    async def close(self):
        """Close database connection."""
        if self._connection:
            await self._connection.close()
            self._connection = None

    @property
    def connection(self) -> aiosqlite.Connection:
        if self._connection is None:
            raise RuntimeError("Database not initialized")
        return self._connection

    async def is_trade_processed(self, trade_id: str) -> bool:
        """Check if a trade has already been processed."""
        cursor = await self.connection.execute(
            "SELECT 1 FROM processed_trades WHERE trade_id = ?",
            (trade_id,)
        )
        result = await cursor.fetchone()
        return result is not None

    async def mark_trade_processed(self, trade_id: str):
        """Mark a trade as processed."""
        await self.connection.execute(
            "INSERT OR IGNORE INTO processed_trades (trade_id) VALUES (?)",
            (trade_id,)
        )
        await self.connection.commit()

    async def save_alert(
        self,
        wallet: str,
        trade_id: str,
        market_title: str,
        outcome: str,
        price: float,
        size_usd: float,
        upside_multiplier: float,
        account_age_hours: float,
    ):
        """Save an alert to the database."""
        await self.connection.execute(
            """
            INSERT INTO alerts (
                wallet, trade_id, market_title, outcome,
                price, size_usd, upside_multiplier, account_age_hours
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (wallet, trade_id, market_title, outcome, price, size_usd, upside_multiplier, account_age_hours)
        )

        # Update or insert tracked wallet
        await self.connection.execute(
            """
            INSERT INTO tracked_wallets (wallet, total_alerts)
            VALUES (?, 1)
            ON CONFLICT(wallet) DO UPDATE SET
            total_alerts = total_alerts + 1
            """,
            (wallet,)
        )

        await self.connection.commit()

    async def get_wallet_alert_count(self, wallet: str) -> int:
        """Get the number of alerts for a wallet."""
        cursor = await self.connection.execute(
            "SELECT total_alerts FROM tracked_wallets WHERE wallet = ?",
            (wallet,)
        )
        result = await cursor.fetchone()
        return result[0] if result else 0

    async def get_recent_alerts(self, limit: int = 50) -> list[dict]:
        """Get recent alerts."""
        cursor = await self.connection.execute(
            """
            SELECT wallet, trade_id, market_title, outcome,
                   price, size_usd, upside_multiplier, account_age_hours, created_at
            FROM alerts
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,)
        )
        rows = await cursor.fetchall()

        return [
            {
                "wallet": row[0],
                "trade_id": row[1],
                "market_title": row[2],
                "outcome": row[3],
                "price": row[4],
                "size_usd": row[5],
                "upside_multiplier": row[6],
                "account_age_hours": row[7],
                "created_at": row[8],
            }
            for row in rows
        ]

    async def cleanup_old_processed_trades(self, days: int = 7):
        """Remove old processed trade records to keep database size manageable."""
        await self.connection.execute(
            """
            DELETE FROM processed_trades
            WHERE processed_at < datetime('now', '-' || ? || ' days')
            """,
            (days,)
        )
        await self.connection.commit()
        logger.info("Cleaned up old processed trades", older_than_days=days)
