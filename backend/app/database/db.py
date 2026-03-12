"""
=============================================================================
Module  : database/db.py
Purpose : Database operations for product storage
=============================================================================
"""

import sqlite3
from datetime import datetime
from typing import Dict, Any, List, Optional
from pathlib import Path

from app.utils.logger import setup_logger

logger = setup_logger("database")

# Database path
DB_PATH = Path(__file__).parent / "products.db"


def init_db():
    """
    Initialize SQLite database with correct schema.
    
    CRITICAL SCHEMA:
    - product_name: TEXT (NEVER brand)
    - price: REAL (float)
    - rating: REAL (float)
    - rating_count: INTEGER
    - brand: TEXT
    - availability: TEXT
    - url: TEXT
    - image_url: TEXT
    - platform: TEXT
    - timestamp: TEXT (ISO 8601)
    """
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create products table with EXACT schema
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT NOT NULL,
            price REAL,
            rating REAL,
            rating_count INTEGER,
            brand TEXT,
            availability TEXT NOT NULL,
            url TEXT NOT NULL,
            image_url TEXT,
            platform TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    
    # Create indexes for performance
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_product_name 
        ON products(product_name)
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_timestamp 
        ON products(timestamp DESC)
    """)
    
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_platform 
        ON products(platform)
    """)
    
    conn.commit()
    conn.close()
    
    logger.info(f"✓ Database initialized: {DB_PATH}")


def save_product_to_db(product: Dict[str, Any]) -> bool:
    """
    Save product to database with schema validation.
    
    CRITICAL: Ensure types match database schema
    
    Args:
        product: Product dictionary with exact schema
    
    Returns:
        bool: True if saved successfully
    """
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # CRITICAL: Type conversion and validation
        cursor.execute("""
            INSERT INTO products (
                product_name, price, rating, rating_count,
                brand, availability, url, image_url,
                platform, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            str(product["product_name"]),                                    # TEXT
            float(product["price"]) if product["price"] is not None else None,  # REAL
            float(product["rating"]) if product["rating"] is not None else None,  # REAL
            int(product["rating_count"]) if product["rating_count"] is not None else None,  # INTEGER
            str(product["brand"]) if product["brand"] else None,              # TEXT
            str(product["availability"]),                                     # TEXT
            str(product["url"]),                                              # TEXT
            str(product["image_url"]) if product["image_url"] else None,      # TEXT
            str(product["platform"]),                                         # TEXT
            str(product["timestamp"]),                                        # TEXT
        ))
        
        conn.commit()
        conn.close()
        
        logger.debug(f"✓ Saved product: {product['product_name'][:50]}")
        return True
        
    except Exception as e:
        logger.error(f"✗ Database save error: {e}", exc_info=True)
        return False


def get_products(limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
    """
    Get products from database with correct types.
    
    Returns:
        List of product dictionaries with exact schema
    """
    
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                id, product_name, price, rating, rating_count,
                brand, availability, url, image_url,
                platform, timestamp, created_at
            FROM products
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
        """, (limit, offset))
        
        rows = cursor.fetchall()
        conn.close()
        
        # Convert to list of dicts with correct types
        products = []
        for row in rows:
            products.append({
                "id": row["id"],
                "product_name": row["product_name"],
                "price": float(row["price"]) if row["price"] is not None else None,
                "rating": float(row["rating"]) if row["rating"] is not None else None,
                "rating_count": int(row["rating_count"]) if row["rating_count"] is not None else None,
                "brand": row["brand"],
                "availability": row["availability"],
                "url": row["url"],
                "image_url": row["image_url"],
                "platform": row["platform"],
                "timestamp": row["timestamp"],
                "created_at": row["created_at"],
            })
        
        return products
        
    except Exception as e:
        logger.error(f"✗ Database query error: {e}", exc_info=True)
        return []


def get_product_history(product_name: str) -> List[Dict[str, Any]]:
    """
    Get price history for a specific product.
    
    CRITICAL: Returns data for graphing (price vs timestamp)
    
    Args:
        product_name: Product name to search for (partial match)
    
    Returns:
        List of records with price and timestamp
    """
    
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                id, product_name, price, rating,
                timestamp, platform
            FROM products
            WHERE product_name LIKE ?
            ORDER BY timestamp ASC
        """, (f"%{product_name}%",))
        
        rows = cursor.fetchall()
        conn.close()
        
        # Convert to list of dicts
        history = []
        for row in rows:
            history.append({
                "id": row["id"],
                "product_name": row["product_name"],
                "price": float(row["price"]) if row["price"] is not None else None,
                "rating": float(row["rating"]) if row["rating"] is not None else None,
                "timestamp": row["timestamp"],
                "platform": row["platform"],
            })
        
        logger.info(f"Retrieved {len(history)} history records for '{product_name}'")
        return history
        
    except Exception as e:
        logger.error(f"✗ History query error: {e}", exc_info=True)
        return []


def get_price_statistics(product_name: str) -> Dict[str, Any]:
    """
    Calculate price statistics for a product.
    
    Returns:
        Dictionary with min, max, avg prices and trend
    """
    
    history = get_product_history(product_name)
    
    if not history:
        return {}
    
    prices = [h["price"] for h in history if h["price"] is not None]
    
    if not prices:
        return {}
    
    stats = {
        "min_price": min(prices),
        "max_price": max(prices),
        "avg_price": sum(prices) / len(prices),
        "data_points": len(prices),
    }
    
    # Calculate trend
    if len(prices) >= 2:
        first_price = prices[0]
        last_price = prices[-1]
        change = ((last_price - first_price) / first_price) * 100
        
        if change > 5:
            stats["trend"] = "rising"
        elif change < -5:
            stats["trend"] = "falling"
        else:
            stats["trend"] = "stable"
    else:
        stats["trend"] = "stable"
    
    return stats


# Initialize database on module import
init_db()