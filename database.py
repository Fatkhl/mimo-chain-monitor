"""
Database module for MiMo Chain Monitor.
SQLite-based storage for transaction data and watched addresses.
"""

import sqlite3
import json
from datetime import datetime
from typing import Optional


class TransactionDatabase:
    """SQLite database for storing blockchain transaction data."""

    def __init__(self, db_path: str = "chain_monitor.db"):
        self.db_path = db_path
        self.init_db()

    def init_db(self):
        """Initialize database tables."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Watched addresses table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS watched_addresses (
                    address TEXT PRIMARY KEY,
                    label TEXT DEFAULT '',
                    added_at TEXT NOT NULL,
                    is_active INTEGER DEFAULT 1
                )
            """)

            # Transactions table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    hash TEXT PRIMARY KEY,
                    block_number INTEGER NOT NULL,
                    from_address TEXT NOT NULL,
                    to_address TEXT,
                    value_eth REAL NOT NULL,
                    value_wei TEXT NOT NULL,
                    gas_price INTEGER,
                    gas INTEGER,
                    nonce INTEGER,
                    direction TEXT NOT NULL,
                    address_label TEXT,
                    timestamp TEXT NOT NULL,
                    block_timestamp INTEGER,
                    detected_at TEXT NOT NULL
                )
            """)

            # Alerts table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tx_hash TEXT NOT NULL,
                    alert_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    acknowledged INTEGER DEFAULT 0,
                    FOREIGN KEY (tx_hash) REFERENCES transactions(hash)
                )
            """)

            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_from ON transactions(from_address)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_to ON transactions(to_address)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_block ON transactions(block_number)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tx_direction ON transactions(direction)")

            conn.commit()

    def add_watched_address(self, address: str, label: str = ""):
        """Add an address to watch."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO watched_addresses (address, label, added_at) VALUES (?, ?, ?)",
                (address, label, datetime.utcnow().isoformat()),
            )
            conn.commit()

    def remove_watched_address(self, address: str):
        """Remove an address from watchlist."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM watched_addresses WHERE address = ?", (address,))
            conn.commit()

    def get_watched_addresses(self) -> list[tuple[str, str]]:
        """Get all watched addresses with labels."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT address, label FROM watched_addresses WHERE is_active = 1"
            )
            return cursor.fetchall()

    def insert_transaction(self, tx_data: dict):
        """Insert a transaction record."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO transactions
                (hash, block_number, from_address, to_address, value_eth, value_wei,
                 gas_price, gas, nonce, direction, address_label, timestamp, block_timestamp, detected_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tx_data["hash"],
                    tx_data["block_number"],
                    tx_data["from"],
                    tx_data.get("to", ""),
                    tx_data["value_eth"],
                    str(tx_data["value_wei"]),
                    tx_data.get("gas_price", 0),
                    tx_data.get("gas", 0),
                    tx_data.get("nonce", 0),
                    tx_data["direction"],
                    tx_data.get("address_label", ""),
                    tx_data["timestamp"],
                    tx_data.get("block_timestamp", 0),
                    datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()

    def get_transactions(
        self, address: Optional[str] = None, limit: int = 50, offset: int = 0
    ) -> list[dict]:
        """Get transactions, optionally filtered by address."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            if address:
                addr_lower = address.lower()
                cursor = conn.execute(
                    """
                    SELECT * FROM transactions
                    WHERE lower(from_address) = ? OR lower(to_address) = ?
                    ORDER BY block_number DESC LIMIT ? OFFSET ?
                    """,
                    (addr_lower, addr_lower, limit, offset),
                )
            else:
                cursor = conn.execute(
                    "SELECT * FROM transactions ORDER BY block_number DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                )

            return [dict(row) for row in cursor.fetchall()]

    def create_alert(self, tx_hash: str, alert_type: str, message: str):
        """Create an alert for a transaction."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO alerts (tx_hash, alert_type, message, created_at) VALUES (?, ?, ?, ?)",
                (tx_hash, alert_type, message, datetime.utcnow().isoformat()),
            )
            conn.commit()

    def get_alerts(self, limit: int = 50, unacknowledged_only: bool = False) -> list[dict]:
        """Get alerts."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM alerts"
            if unacknowledged_only:
                query += " WHERE acknowledged = 0"
            query += " ORDER BY created_at DESC LIMIT ?"
            cursor = conn.execute(query, (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def acknowledge_alert(self, alert_id: int):
        """Mark an alert as acknowledged."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("UPDATE alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
            conn.commit()

    def get_stats(self) -> dict:
        """Get database statistics."""
        with sqlite3.connect(self.db_path) as conn:
            tx_count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            addr_count = conn.execute(
                "SELECT COUNT(*) FROM watched_addresses WHERE is_active = 1"
            ).fetchone()[0]
            alert_count = conn.execute(
                "SELECT COUNT(*) FROM alerts WHERE acknowledged = 0"
            ).fetchone()[0]

            # Get value statistics
            value_stats = conn.execute(
                """
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN direction = 'INCOMING' THEN value_eth ELSE 0 END) as total_in,
                    SUM(CASE WHEN direction = 'OUTGOING' THEN value_eth ELSE 0 END) as total_out
                FROM transactions
                """
            ).fetchone()

            return {
                "total_transactions": tx_count,
                "monitored_addresses": addr_count,
                "unacknowledged_alerts": alert_count,
                "total_eth_received": round(value_stats[1] or 0, 6),
                "total_eth_sent": round(value_stats[2] or 0, 6),
            }

    def export_transactions(self, filepath: str, address: Optional[str] = None):
        """Export transactions to JSON file."""
        transactions = self.get_transactions(address, limit=10000)
        with open(filepath, "w") as f:
            json.dump(transactions, f, indent=2)
        print(f"📁 Exported {len(transactions)} transactions to {filepath}")
