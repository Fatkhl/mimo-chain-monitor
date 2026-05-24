# MiMo Chain Monitor

A blockchain transaction monitor built with web3.py. Monitors Ethereum addresses for incoming and outgoing transactions, stores them in SQLite, and sends real-time alerts.

Built as part of the **MiMo V2.5** project suite.

## Features

- 🔍 Monitor multiple Ethereum addresses simultaneously
- ⬇️ Detect incoming and outgoing transactions
- 💾 Store transaction history in SQLite database
- 🔔 Real-time alerts for new transactions
- 📊 Transaction statistics and reporting
- 🔄 Configurable polling interval
- 📁 Export transactions to JSON

## Installation

```bash
git clone https://github.com/Fatkhl/mimo-chain-monitor.git
cd mimo-chain-monitor
pip install -r requirements.txt
```

## Configuration

Set your Ethereum RPC URL:

```bash
export ETH_RPC_URL=https://mainnet.infura.io/v3/YOUR_PROJECT_ID
```

Optional environment variables:
- `DB_PATH` - SQLite database path (default: `chain_monitor.db`)
- `POLL_INTERVAL` - Seconds between block polls (default: `12`)
- `LOOKBACK_BLOCKS` - Historical blocks to scan on start (default: `100`)
- `LARGE_TX_THRESHOLD` - ETH amount for large TX alerts (default: `10.0`)

## Usage

### Command Line

```bash
# Monitor specific addresses
python monitor.py 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045

# Monitor multiple addresses
python monitor.py 0xABC... 0xDEF... 0x123...
```

### Python API

```python
from monitor import ChainMonitor
from config import Config

config = Config.from_env()
monitor = ChainMonitor(config)

# Add addresses to watch
monitor.add_address("0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045", "Vitalik")
monitor.add_address("0x...", "My Wallet")

# Check balance
balance = monitor.get_balance("0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045")
print(f"Balance: {balance['balance_eth']} ETH")

# Start monitoring
monitor.start_monitoring()

# Get transaction history
history = monitor.get_transaction_history(limit=100)
for tx in history:
    print(f"{tx['direction']} - {tx['value_eth']} ETH - {tx['hash']}")
```

## Database Schema

### Watched Addresses
- `address` - Ethereum address (primary key)
- `label` - Human-readable label
- `added_at` - Timestamp when added
- `is_active` - Whether monitoring is active

### Transactions
- `hash` - Transaction hash
- `block_number` - Block number
- `from_address` / `to_address` - Sender/receiver
- `value_eth` / `value_wei` - Transaction value
- `direction` - INCOMING or OUTGOING
- `timestamp` - Block timestamp

## License

MIT
