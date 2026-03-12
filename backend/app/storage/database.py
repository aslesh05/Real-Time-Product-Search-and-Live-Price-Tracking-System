"""
=============================================================================
Module  : storage/database.py
Purpose : SQLite-based storage layer for product price records.

          Provides:
          - Database initialization (schema creation)
          - Connection factory
          - StorageService class for CRUD operations

Architecture Note:
  This module uses SQLite as a lightweight prototype storage.
  In a production Big Data system, this would be replaced by:
  - Apache Hive / Parquet files on HDFS  (Hadoop ecosystem)
  - Apache Iceberg tables                (data lakehouse)
  - ClickHouse / TimescaleDB            (time-series at scale)
  - Amazon S3 + AWS Glue + Athena       (cloud-native)

  The interface (insert, query) is intentionally kept generic so
  swapping backends requires only changing this file.

Layer: Storage Layer
=============================================================================
"""

import sqlite3
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from app.utils.logger import setup_logger

logger = setup_logger("database")

# ---------------------------------------------------------------------------
# Database file path — stored in project root for easy inspection
# ---------------------------------------------------------------------------
DB_DIR  = os.path.join(os.path.dirname(__file__), "..", "..", "data")
DB_PATH = os.path.join(DB_DIR, "price_tracker.db")


def init_db() -> None:
    """
    Create database directory and tables if they don't already exist.
    Called once at application startup (see main.py lifespan).

    Schema Design:
    - price_records : Time-series table. One row per (product, timestamp).
      Optimized for both recent lookups (by timestamp) and product history queries.
    """
    os.makedirs(DB_DIR, exist_ok=True)

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS price_records (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name   TEXT    NOT NULL,
                platform       TEXT    NOT NULL DEFAULT 'Amazon India',
                price          REAL,               -- NULL if price not shown
                availability   TEXT    DEFAULT 'Unknown',
                url            TEXT    DEFAULT 'N/A',
                price_category TEXT,
                timestamp      TEXT    NOT NULL,   -- ISO 8601 string
                created_at     TEXT    DEFAULT (datetime('now'))
            )
        """)

        # Index on (product_name, timestamp) for fast history queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_product_timestamp
            ON price_records (product_name, timestamp)
        """)

        # Index on timestamp alone for time-range scans
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp
            ON price_records (timestamp)
        """)

        conn.commit()
        logger.info(f"Database initialized at: {DB_PATH}")
    except sqlite3.Error as e:
        logger.error(f"Database initialization failed: {e}")
        raise
    finally:
        conn.close()


def get_db_connection() -> sqlite3.Connection:
    """
    Opens and returns a SQLite connection with row_factory set to
    sqlite3.Row so columns can be accessed by name (dict-like access).
    """
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row   # Enables column-name access: row["price"]
    conn.execute("PRAGMA journal_mode=WAL")  # Write-Ahead Logging for concurrency
    return conn


class StorageService:
    """
    Provides database operations for price records.
    All methods open/close their own connections (stateless).
    """

    def insert_records(self, records: List[Any]) -> int:
        """
        Bulk-inserts a list of ProductRecord objects into the database.
        Uses executemany() for efficiency (one round-trip per batch).

        Returns the number of records successfully inserted.
        """
        if not records:
            logger.info("No records to insert.")
            return 0

        rows = [
            (
                r.product_name,
                r.platform,
                r.price,
                r.availability,
                r.url,
                r.price_category,
                r.timestamp,
            )
            for r in records
        ]

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.executemany(
                """
                INSERT INTO price_records
                    (product_name, platform, price, availability, url, price_category, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.commit()
            inserted = cursor.rowcount
            logger.info(f"Inserted {inserted} records into database.")
            return inserted
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Failed to insert records: {e}")
            raise
        finally:
            conn.close()

    def get_latest_by_query(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Retrieves the most recently scraped records matching `query`.
        Uses LIKE search on product_name (case-insensitive).
        """
        search_pattern = f"%{query}%"
        conn = get_db_connection()
        try:
            cursor = conn.execute(
                """
                SELECT product_name, platform, price, availability, url,
                       price_category, timestamp
                FROM price_records
                WHERE LOWER(product_name) LIKE LOWER(?)
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (search_pattern, limit),
            )
            rows = [dict(row) for row in cursor.fetchall()]
            return rows
        finally:
            conn.close()

    def get_history_by_product(
        self, product_name: str, days: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Retrieves all price snapshots for a product within the past `days` days.
        Matches product_name with a LIKE query for flexibility.
        """
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        search_pattern = f"%{product_name}%"

        conn = get_db_connection()
        try:
            cursor = conn.execute(
                """
                SELECT product_name, platform, price, availability, url,
                       price_category, timestamp
                FROM price_records
                WHERE LOWER(product_name) LIKE LOWER(?)
                  AND timestamp >= ?
                ORDER BY timestamp ASC
                """,
                (search_pattern, cutoff),
            )
            rows = [dict(row) for row in cursor.fetchall()]
            return rows
        finally:
            conn.close()