"""
Configuration module for MiMo Chain Monitor.
"""

import os
from dataclasses import dataclass, field


@dataclass
class Config:
    """Configuration for the chain monitor."""

    # RPC Configuration
    rpc_url: str = ""

    # Database
    db_path: str = "chain_monitor.db"

    # Monitoring
    poll_interval: int = 12  # seconds between polls
    lookback_blocks: int = 100  # blocks to look back on start

    # Alert thresholds
    large_tx_threshold_eth: float = 10.0
    alert_enabled: bool = True

    # Network
    chain_id: int = 1  # 1 = Ethereum mainnet

    @classmethod
    def from_env(cls) -> "Config":
        """Create config from environment variables."""
        return cls(
            rpc_url=os.getenv("ETH_RPC_URL", ""),
            db_path=os.getenv("DB_PATH", "chain_monitor.db"),
            poll_interval=int(os.getenv("POLL_INTERVAL", "12")),
            lookback_blocks=int(os.getenv("LOOKBACK_BLOCKS", "100")),
            large_tx_threshold_eth=float(os.getenv("LARGE_TX_THRESHOLD", "10.0")),
            alert_enabled=os.getenv("ALERT_ENABLED", "true").lower() == "true",
            chain_id=int(os.getenv("CHAIN_ID", "1")),
        )

    @classmethod
    def for_testnet(cls, provider: str = "goerli") -> "Config":
        """Create config for Ethereum testnet."""
        testnet_urls = {
            "goerli": "https://goerli.infura.io/v3/YOUR_KEY",
            "sepolia": "https://sepolia.infura.io/v3/YOUR_KEY",
            "holesky": "https://holesky.infura.io/v3/YOUR_KEY",
        }
        chain_ids = {"goerli": 5, "sepolia": 11155111, "holesky": 17000}
        return cls(
            rpc_url=testnet_urls.get(provider, testnet_urls["goerli"]),
            chain_id=chain_ids.get(provider, 5),
        )

    def validate(self) -> list[str]:
        """Validate configuration and return list of errors."""
        errors = []
        if not self.rpc_url:
            errors.append("RPC URL is required (set ETH_RPC_URL)")
        if self.poll_interval < 1:
            errors.append("Poll interval must be >= 1 second")
        if self.lookback_blocks < 0:
            errors.append("Lookback blocks must be >= 0")
        if self.large_tx_threshold_eth <= 0:
            errors.append("Large TX threshold must be > 0")
        return errors

    def __str__(self) -> str:
        return (
            f"Config(\n"
            f"  rpc_url={self.rpc_url[:30]}...,\n"
            f"  db_path={self.db_path},\n"
            f"  poll_interval={self.poll_interval}s,\n"
            f"  lookback_blocks={self.lookback_blocks},\n"
            f"  large_tx_threshold={self.large_tx_threshold_eth} ETH,\n"
            f"  chain_id={self.chain_id}\n"
            f")"
        )
