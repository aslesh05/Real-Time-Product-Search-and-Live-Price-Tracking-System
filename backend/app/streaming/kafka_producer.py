"""
=============================================================================
Module  : streaming/kafka_producer.py
Purpose : Kafka producer for streaming product data
=============================================================================
"""

import json
from kafka import KafkaProducer
from kafka.errors import KafkaError
from typing import Dict, Any

from app.utils.logger import setup_logger

logger = setup_logger("kafka_producer")

# Kafka Configuration
KAFKA_BOOTSTRAP_SERVERS = ['localhost:9092']
KAFKA_TOPIC = 'product-stream'

# Initialize Kafka Producer
try:
    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode('utf-8'),
        key_serializer=lambda k: k.encode('utf-8') if k else None,
        acks='all',  # Wait for all replicas
        retries=3,
        max_in_flight_requests_per_connection=1,
        compression_type='gzip',
    )
    logger.info(f"✓ Kafka Producer initialized → {KAFKA_BOOTSTRAP_SERVERS}")
except Exception as e:
    logger.error(f"✗ Kafka Producer initialization failed: {e}")
    producer = None


def send_product(product: Dict[str, Any]) -> bool:
    """
    Send product to Kafka topic with EXACT schema validation.
    
    CRITICAL SCHEMA:
    {
        "product_name": string,
        "price": float | None,
        "rating": float | None,
        "rating_count": int | None,
        "brand": string | None,
        "availability": string,
        "url": string,
        "image_url": string | None,
        "platform": string,
        "timestamp": string (ISO 8601)
    }
    
    Args:
        product: Product dictionary matching exact schema
    
    Returns:
        bool: True if sent successfully, False otherwise
    """
    
    if producer is None:
        logger.error("Kafka producer not initialized")
        return False
    
    try:
        # CRITICAL: Validate schema before sending
        required_fields = [
            "product_name", "price", "rating", "rating_count",
            "brand", "availability", "url", "image_url",
            "platform", "timestamp"
        ]
        
        for field in required_fields:
            if field not in product:
                logger.error(f"Missing required field: {field}")
                return False
        
        # CRITICAL: Type validation
        if not isinstance(product["product_name"], str):
            logger.error(f"product_name must be string, got {type(product['product_name'])}")
            return False
        
        if product["price"] is not None and not isinstance(product["price"], (int, float)):
            logger.error(f"price must be float or None, got {type(product['price'])}")
            return False
        
        if product["rating"] is not None and not isinstance(product["rating"], (int, float)):
            logger.error(f"rating must be float or None, got {type(product['rating'])}")
            return False
        
        if product["rating_count"] is not None and not isinstance(product["rating_count"], int):
            logger.error(f"rating_count must be int or None, got {type(product['rating_count'])}")
            return False
        
        # CRITICAL: Ensure types are correct
        validated_product = {
            "product_name": str(product["product_name"]),
            "price": float(product["price"]) if product["price"] is not None else None,
            "rating": float(product["rating"]) if product["rating"] is not None else None,
            "rating_count": int(product["rating_count"]) if product["rating_count"] is not None else None,
            "brand": str(product["brand"]) if product["brand"] else None,
            "availability": str(product["availability"]),
            "url": str(product["url"]),
            "image_url": str(product["image_url"]) if product["image_url"] else None,
            "platform": str(product["platform"]),
            "timestamp": str(product["timestamp"]),
        }
        
        # Use product_name as key for partitioning
        key = validated_product["product_name"][:100]  # Limit key length
        
        # Send to Kafka
        future = producer.send(
            KAFKA_TOPIC,
            key=key,
            value=validated_product
        )
        
        # Block until sent (with timeout)
        record_metadata = future.get(timeout=10)
        
        logger.info(
            f"✓ Sent to Kafka → Topic: {record_metadata.topic}, "
            f"Partition: {record_metadata.partition}, "
            f"Offset: {record_metadata.offset}"
        )
        
        return True
        
    except KafkaError as e:
        logger.error(f"✗ Kafka error: {e}")
        return False
    except Exception as e:
        logger.error(f"✗ Unexpected error sending to Kafka: {e}", exc_info=True)
        return False


def close_producer():
    """Close Kafka producer gracefully"""
    if producer:
        try:
            producer.flush()
            producer.close()
            logger.info("Kafka producer closed")
        except Exception as e:
            logger.error(f"Error closing Kafka producer: {e}")