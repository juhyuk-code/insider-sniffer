# Insider Sniffer

A Telegram bot that monitors Polymarket for potential insider trading patterns by detecting newly funded accounts making high-upside bets.

## Features

- **Real-time Monitoring**: Continuously scans Polymarket trades for suspicious activity
- **New Account Detection**: Identifies accounts less than 1 week old
- **High Upside Filter**: Flags bets on low-probability outcomes (< 25%) with significant size
- **Telegram Alerts**: Instant notifications with trade details and market links
- **Persistent Storage**: SQLite database tracks processed trades and alert history

## How It Works

The bot identifies potential "insider" activity by looking for:
1. **Newly funded accounts** - Wallets with their first trade within the past week
2. **High-upside bets** - Purchases of outcome tokens priced below 25% (4x+ potential return)
3. **Significant size** - Trades above a minimum USD threshold (default $100)

## Setup

### Prerequisites

- Python 3.9+
- Telegram Bot Token (from [@BotFather](https://t.me/botfather))
- Telegram Chat ID (your user ID or group chat ID)

### Installation

1. Clone the repository:
```bash
git clone https://github.com/your-repo/insider-sniffer.git
cd insider-sniffer
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your settings
```

### Configuration

Edit `.env` with your settings:

| Variable | Description | Default |
|----------|-------------|---------|
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather | Required |
| `TELEGRAM_CHAT_ID` | Chat ID for alerts | Required |
| `MIN_BET_SIZE_USD` | Minimum bet size to trigger alert | 100 |
| `MAX_PRICE_THRESHOLD` | Maximum token price (0.25 = 4x upside) | 0.25 |
| `MIN_ACCOUNT_AGE_HOURS` | Minimum account age | 0 |
| `MAX_ACCOUNT_AGE_HOURS` | Maximum account age to be "new" | 168 (1 week) |
| `SCAN_INTERVAL_SECONDS` | How often to scan | 60 |

### Getting Your Telegram Chat ID

1. Start a chat with [@userinfobot](https://t.me/userinfobot)
2. It will reply with your user ID
3. Use this as `TELEGRAM_CHAT_ID`

For group chats, add the bot to the group and use the group's chat ID (usually negative).

## Usage

### Running the Bot

```bash
python run.py
```

### Telegram Commands

- `/start` - Start the bot and see welcome message
- `/help` - Show help information
- `/status` - Show bot status and recent alert count
- `/recent` - Show 5 most recent alerts
- `/settings` - Show current detection settings

### Alert Format

When a suspicious trade is detected, you'll receive an alert like:

```
🚨 New Insider Alert

Wallet: 0x1234...abcdef
Account Age: 12.5 hours

Market: Will Bitcoin reach $100k by end of 2024?
Bet: Yes
Size: $5,000.00
Price: 15.00%
Potential Payout: $33,333.33
Upside: 6.7x

[View Market](https://polymarket.com/event/...)
```

## Architecture

```
insider-sniffer/
├── src/
│   ├── __init__.py
│   ├── config.py          # Settings management
│   ├── models.py          # Data models
│   ├── polymarket_client.py  # Polymarket API client
│   ├── detector.py        # Insider detection logic
│   ├── database.py        # SQLite persistence
│   ├── telegram_bot.py    # Telegram bot implementation
│   └── main.py            # Main orchestrator
├── run.py                 # Entry point
├── requirements.txt
├── .env.example
└── README.md
```

## API References

This bot uses the following Polymarket APIs:
- [Data API](https://data-api.polymarket.com) - Trade and activity data
- [Gamma API](https://gamma-api.polymarket.com) - Market metadata

## Disclaimer

This tool is for informational and educational purposes only. Trading on prediction markets involves risk. The detection of "insider" patterns does not guarantee that any activity is actually insider trading or that following these signals will be profitable. Always do your own research and trade responsibly.

## License

MIT
