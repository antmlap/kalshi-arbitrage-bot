# Kalshi Arbitrage Bot

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Code Style](https://img.shields.io/badge/Code%20Style-PEP%208-orange.svg)](https://www.python.org/dev/peps/pep-0008/)

A Python scanner for Kalshi prediction markets. It filters markets by liquidity, checks for price gaps and crossed quotes, and ranks candidates after estimated fees. By default, it reports the results without placing orders.

## Features

- Compare combined YES and NO prices with 100¢.
- Detect crossed quotes where a bid exceeds the ask on the same side.
- Estimate fees and rank candidates by net amount or net amount per day until expiration.
- Run a single scan or repeat it at a configurable interval.

## Architecture

- **`bot.py`** - Main orchestration layer that coordinates scanning and execution
- **`kalshi_client.py`** - API abstraction layer with rate limiting, retry logic, and error handling
- **`arbitrage_analyzer.py`** - Business logic for detecting probability-based arbitrage
- **`trade_executor.py`** - Orderbook analysis and trade execution engine
- **`fee_calculator.py`** - Fee calculation module with tiered fee structure support

## Quick Start

```bash
# Clone the repository
git clone https://github.com/antmlap/kalshi-arbitrage-bot.git
cd kalshi-arbitrage-bot

# Install dependencies
pip install -r requirements.txt

# Inspect the available options without contacting the API
python bot.py --help
```

## Setup

### Prerequisites

- Python 3.8+
- pip (Python package manager)

### Installation

1. Clone or download this repository

2. Install the dependencies.
```bash
pip install -r requirements.txt
```

3. To customize the scanner, copy the example configuration.
```bash
# Copy the example file
cp .env.example .env
```

Leave real credentials unset. The fallback REST client in [kalshi_client.py](kalshi_client.py) puts the configured API secret directly in a request header. The scan commands below make network requests and depend on the endpoint returning compatible data.

The scanner reads these settings from `.env`.

```
KALSHI_API_BASE_URL=https://api.elections.kalshi.com/trade-api/v2
MIN_PROFIT_PER_DAY=0.1
MAX_POSITION_SIZE=1000
```

### Optional Configuration

- `MIN_PROFIT_PER_DAY` — Minimum estimated amount per day for price gaps (default $0.10)
- `MAX_POSITION_SIZE` — Quantity cap for crossed quotes (default 1,000 contracts)
- `MIN_PROFIT_CENTS` — Minimum gross spread in cents before fees for crossed quotes (default 2)

## Usage

### Single Scan

Run both checks once.
```bash
python bot.py
```

The scanner displays up to ten candidates from each category. Amounts reflect the model's assumptions about prices, quantities and fees. The program does not track realized returns.

Display all candidates.
```bash
python bot.py --all
```

Increase the market limit.
```bash
python bot.py --limit 500
```

### Continuous Monitoring

Repeat scans with a five-minute delay.
```bash
python bot.py --continuous
```

Set the interval to 60 seconds.
```bash
python bot.py --continuous --interval 60
```

### Automatic Trade Execution

The experimental `--auto-execute` flag can submit orders for crossed quotes. [trade_executor.py](trade_executor.py) sends separate buy and sell requests without verifying fills. A success message reflects the API responses alone.

### Single-check scans

```bash
# Only immediate trades
python bot.py --trades-only

# Only arbitrage opportunities
python bot.py --arbitrage-only
```

### Command Line Options

```
--continuous       Run continuous scanning mode
--interval N       Scan interval in seconds (default: 300)
--limit N          Maximum number of markets to scan (default: 100)
--all              Display all opportunities (not just top 10)
--auto-execute     Attempt order submission for crossed quotes (off by default)
--trades-only      Scan ONLY for immediate trade opportunities
--arbitrage-only   Scan ONLY for arbitrage opportunities
--min-liquidity N   Minimum liquidity in cents (default: 10000 = $100)
--max-scans N      Maximum number of scans in continuous mode
```

## How It Works

### 1. Arbitrage Opportunities

The scanner checks whether YES and NO bids sum to more than 100¢ or asks sum to less than 100¢. It can also fall back to midpoint prices, which may be unavailable for execution.

**Example**
- YES contracts trading at 52¢
- NO contracts trading at 50¢
- Total of 102¢, a 2¢ gap before fees

**How it works**
1. Fetches active markets from Kalshi API
2. Calculates total probability (YES price + NO price)
3. Identifies markets where total ≠ 100%
4. Calculates gross profit and net profit (after fees)
5. Ranks by profit per day based on expiration date

### 2. Immediate Trade Opportunities

This check looks for bids above asks on the same side of a market.

**Example**
- YES bid of 44¢
- YES ask of 42¢
- The 2¢ spread meets the default threshold. For 100 contracts, the fee model estimates 3.01 USD in fees against a gross spread of 2.00 USD, so the scanner drops this candidate.

**How it works**
1. Scans orderbooks for profitable spreads
2. Identifies cases where bid > ask
3. Calculates net profit after fees
4. Ranks remaining candidates by estimated net amount

## Fee Structure

The local [fee model](fee_calculator.py) uses the following assumptions.
- 3.5% rate for prices from 40¢ up to but excluding 60¢
- 1% rate for prices below 5¢ or from 95¢ through 99¢
- Maker fee assumption of half the estimated taker fee

Actual fees may vary. Check Kalshi's official fee schedule for precise values.

## Limitations

The price-sum check can assign unequal quantities to opposite outcomes while calculating its gross estimate from a fixed base quantity. The displayed estimate can therefore differ from the payoff implied by those quantities. A quote can also change before either order fills.

## Technical Details

### Error Handling

The client spaces out requests and retries once after an HTTP 429 response. It uses the server's `Retry-After` value when available.

### Performance Considerations

- Filter markets by liquidity before detailed analysis.
- Space out requests for order book data.

### Security

The client reads environment variables. Git ignores the local `.env` file. See [Setup](#setup) for the limitations of the REST client.

## Testing

For a small scan, run `python bot.py --limit 10 --min-liquidity 1000` without `--auto-execute`. Check the reported quotes and fee estimates against the inputs.

## Disclaimer

This bot is for educational and informational purposes only. Trading involves risk, and past performance does not guarantee future results.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Author

**Anthony Lapsley**
