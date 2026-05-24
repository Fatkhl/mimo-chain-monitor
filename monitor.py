"""
MiMo Chain Monitor - Blockchain transaction monitor
Monitors Ethereum addresses for incoming/outgoing transactions.
"""

import time
import json
import signal
import sys
from datetime import datetime
from typing import Optional

from web3 import Web3
from web3.exceptions import BlockNotFound

from database import TransactionDatabase
from config import Config


class ChainMonitor:
    """
    Monitors Ethereum blockchain for transactions involving watched addresses.
    Uses polling-based approach with configurable intervals.
    """

    def __init__(self, config: Config):
        self.config = config
        self.w3 = Web3(Web3.HTTPProvider(config.rpc_url))
        self.db = TransactionDatabase(config.db_path)
        self.watched_addresses: dict[str, str] = {}  # address -> label
        self.running = False
        self.last_block = 0
        self.poll_interval = config.poll_interval

    def add_address(self, address: str, label: str = ""):
        """Add an Ethereum address to monitor."""
        checksum = self.w3.to_checksum_address(address)
        self.watched_addresses[checksum.lower()] = label or address[:10]
        self.db.add_watched_address(checksum, label)
        print(f"✅ Now monitoring: {checksum} ({label})")

    def remove_address(self, address: str):
        """Remove an address from monitoring."""
        checksum = self.w3.to_checksum_address(address)
        key = checksum.lower()
        if key in self.watched_addresses:
            del self.watched_addresses[key]
            self.db.remove_watched_address(checksum)
            print(f"❌ Stopped monitoring: {checksum}")
        else:
            print(f"⚠️ Address not found: {checksum}")

    def load_watched_addresses(self):
        """Load watched addresses from database."""
        addresses = self.db.get_watched_addresses()
        self.watched_addresses = {addr.lower(): label for addr, label in addresses}
        print(f"📋 Loaded {len(self.watched_addresses)} watched addresses")

    def get_balance(self, address: str) -> dict:
        """Get ETH balance for an address."""
        checksum = self.w3.to_checksum_address(address)
        balance_wei = self.w3.eth.get_balance(checksum)
        balance_eth = self.w3.from_wei(balance_wei, 'ether')
        return {
            "address": checksum,
            "balance_wei": balance_wei,
            "balance_eth": float(balance_eth),
            "timestamp": datetime.utcnow().isoformat(),
        }

    def scan_block(self, block_number: int) -> list[dict]:
        """Scan a block for transactions involving watched addresses."""
        transactions = []
        try:
            block = self.w3.eth.get_block(block_number, full_transactions=True)
        except BlockNotFound:
            return transactions

        for tx in block.transactions:
            from_addr = (tx.get('from', '') or '').lower()
            to_addr = (tx.get('to', '') or '').lower() if tx.get('to') else ''

            # Check if sender or receiver is watched
            direction = None
            matched_addr = None

            if from_addr in self.watched_addresses:
                direction = "OUTGOING"
                matched_addr = from_addr
            elif to_addr in self.watched_addresses:
                direction = "INCOMING"
                matched_addr = to_addr

            if direction:
                tx_data = {
                    "hash": tx['hash'].hex(),
                    "block_number": block_number,
                    "from": from_addr,
                    "to": to_addr,
                    "value_eth": float(self.w3.from_wei(tx['value'], 'ether')),
                    "value_wei": tx['value'],
                    "gas_price": tx.get('gasPrice', 0),
                    "gas": tx.get('gas', 0),
                    "nonce": tx.get('nonce', 0),
                    "direction": direction,
                    "address_label": self.watched_addresses.get(matched_addr, ""),
                    "timestamp": datetime.utcfromtimestamp(block.timestamp).isoformat(),
                    "block_timestamp": block.timestamp,
                }
                transactions.append(tx_data)

                # Store in database
                self.db.insert_transaction(tx_data)

                # Log the transaction
                emoji = "⬆️" if direction == "OUTGOING" else "⬇️"
                print(
                    f"{emoji} {direction} TX: {tx_data['hash'][:16]}... "
                    f"| {tx_data['value_eth']:.6f} ETH "
                    f"| Block #{block_number}"
                )

        return transactions

    def scan_range(self, from_block: int, to_block: int) -> list[dict]:
        """Scan a range of blocks for transactions."""
        all_txs = []
        for block_num in range(from_block, to_block + 1):
            txs = self.scan_block(block_num)
            all_txs.extend(txs)

            # Progress indicator every 100 blocks
            if (block_num - from_block) % 100 == 0 and block_num > from_block:
                print(f"📊 Scanned up to block #{block_num} ({len(all_txs)} txs found)")

        return all_txs

    def start_monitoring(self):
        """Start continuous monitoring loop."""
        if not self.watched_addresses:
            print("⚠️ No addresses to monitor. Add addresses first.")
            return

        self.running = True
        self.last_block = self.w3.eth.block_number
        start_block = max(0, self.last_block - self.config.lookback_blocks)

        print(f"\n🚀 Starting MiMo Chain Monitor")
        print(f"   Network: {self.config.rpc_url}")
        print(f"   Watching {len(self.watched_addresses)} addresses")
        print(f"   Starting from block #{start_block}")
        print(f"   Poll interval: {self.poll_interval}s")
        print(f"   Press Ctrl+C to stop\n")

        # Scan historical blocks first
        if start_block < self.last_block:
            print(f"📜 Scanning historical blocks ({start_block} -> {self.last_block})...")
            self.scan_range(start_block, self.last_block)

        # Main monitoring loop
        try:
            while self.running:
                try:
                    current_block = self.w3.eth.block_number
                    if current_block > self.last_block:
                        new_txs = self.scan_range(self.last_block + 1, current_block)
                        if new_txs:
                            print(f"\n🔔 Found {len(new_txs)} new transactions!")
                            for tx in new_txs:
                                self.send_alert(tx)
                        self.last_block = current_block
                    time.sleep(self.poll_interval)
                except Exception as e:
                    print(f"⚠️ Error scanning: {e}")
                    time.sleep(self.poll_interval * 2)
        except KeyboardInterrupt:
            self.stop_monitoring()

    def stop_monitoring(self):
        """Stop the monitoring loop."""
        self.running = False
        print("\n🛑 Monitoring stopped.")
        stats = self.db.get_stats()
        print(f"📊 Total transactions recorded: {stats['total_transactions']}")
        print(f"   Monitored addresses: {stats['monitored_addresses']}")

    def send_alert(self, tx_data: dict):
        """Send alert for a detected transaction."""
        direction = tx_data["direction"]
        value = tx_data["value_eth"]
        label = tx_data.get("address_label", tx_data["address"][:10])

        alert_msg = (
            f"\n{'='*50}\n"
            f"🔔 TRANSACTION ALERT\n"
            f"{'='*50}\n"
            f"  Direction: {direction}\n"
            f"  Address:   {label}\n"
            f"  Amount:    {value:.6f} ETH\n"
            f"  Hash:      {tx_data['hash']}\n"
            f"  Block:     #{tx_data['block_number']}\n"
            f"  Time:      {tx_data['timestamp']}\n"
            f"{'='*50}\n"
        )
        print(alert_msg)

    def get_transaction_history(self, address: Optional[str] = None, limit: int = 50) -> list:
        """Get transaction history from database."""
        return self.db.get_transactions(address, limit)

    def get_stats(self) -> dict:
        """Get monitoring statistics."""
        db_stats = self.db.get_stats()
        return {
            **db_stats,
            "current_block": self.w3.eth.block_number if self.w3.is_connected() else None,
            "watched_addresses": len(self.watched_addresses),
            "is_running": self.running,
        }


def main():
    """CLI entry point for the chain monitor."""
    config = Config.from_env()

    if not config.rpc_url:
        print("❌ Set ETH_RPC_URL environment variable")
        print("   Example: export ETH_RPC_URL=https://mainnet.infura.io/v3/YOUR_KEY")
        sys.exit(1)

    monitor = ChainMonitor(config)

    # Add some example addresses if none configured
    if len(sys.argv) > 1:
        for addr in sys.argv[1:]:
            monitor.add_address(addr, f"Watched-{addr[:8]}")
    else:
        print("Usage: python monitor.py <address1> [address2] ...")
        print("Or use the Python API to add addresses programmatically.")
        print("\nExample:")
        print("  python monitor.py 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045")
        sys.exit(0)

    monitor.load_watched_addresses()
    monitor.start_monitoring()


if __name__ == "__main__":
    main()
