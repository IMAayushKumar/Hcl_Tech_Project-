"""Database configuration helper supporting local SQLite and Oracle DB."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class DBConfig:
    """Database connection parameters loaded from environment variables."""

    backend: str = "sqlite"
    sqlite_path: Path = Path("data/processed/inventory_analytics.db")
    oracle_host: str = "localhost"
    oracle_port: int = 1521
    oracle_service_name: str = "ORCLPDB1"
    oracle_user: str = "inventory_user"
    oracle_password: str = ""

    @classmethod
    def from_env(cls, project_root: Path) -> "DBConfig":
        """Build DBConfig from environment variables with safe defaults."""
        backend = os.getenv("DB_BACKEND", "sqlite").lower()
        sqlite_rel = os.getenv("SQLITE_DB_PATH", "data/processed/inventory_analytics.db")
        return cls(
            backend=backend,
            sqlite_path=project_root / sqlite_rel,
            oracle_host=os.getenv("ORACLE_HOST", "localhost"),
            oracle_port=int(os.getenv("ORACLE_PORT", "1521")),
            oracle_service_name=os.getenv("ORACLE_SERVICE_NAME", "ORCLPDB1"),
            oracle_user=os.getenv("ORACLE_USER", "inventory_user"),
            oracle_password=os.getenv("ORACLE_PASSWORD", ""),
        )

    def get_oracle_dsn(self) -> str:
        """Return Oracle Easy Connect DSN string."""
        return f"{self.oracle_host}:{self.oracle_port}/{self.oracle_service_name}"
