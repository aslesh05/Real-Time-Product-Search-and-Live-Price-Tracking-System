"""
=============================================================================
Module  : streaming/kafka_consumer.py
Purpose : Kafka consumer for processing product stream
=============================================================================
"""

import json
from datetime import datetime
from kafka import KafkaConsumer
from kafka.errors import KafkaError

from app.utils.logger import setup_logger
from app.database.db import save_product_to_db

logger = setup_logger("kafka_consumer")

# Kafka Configuration
KAFKA_BOOTSTRAP_SERVERS = ['localhost:9092']
KAFKA_TOPIC = 'product-stream'
KAFKA_GROUP_ID = 'product-consumer-group'


def start_consumer():
    """
    Start Kafka consumer and process messages.
    
    CRITICAL: Parse JSON correctly and maintain schema
    """
    
    try:
        consumer = KafkaConsumer(
            KAFKA_TOPIC,
            bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
            group_id=KAFKA_GROUP_ID,
            auto_offset_reset='earliest',
            enable_auto_commit=True,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            key_deserializer=lambda k: k.decode('utf-8') if k else None,
        )
        
        logger.info(f"✓ Kafka Consumer started → Topic: {KAFKA_TOPIC}")
        logger.info("Waiting for messages...")
        
        for message in consumer:
            try:
                # CRITICAL: Parse JSON from Kafka
                product = message.value
                
                logger.info("=" * 70)
                logger.info("📦 New Product Streamed")
                logger.info("=" * 70)
                
                # CRITICAL: Validate schema
                if not isinstance(product, dict):
                    logger.error(f"Invalid message format: {type(product)}")
                    continue
                
                # Log exact values with types
                logger.info(f"Product Name : {product.get('product_name')} (type: {type(product.get('product_name'))})")
                logger.info(f"Price        : {product.get('price')} (type: {type(product.get('price'))})")
                logger.info(f"Rating       : {product.get('rating')} (type: {type(product.get('rating'))})")
                logger.info(f"Rating Count : {product.get('rating_count')} (type: {type(product.get('rating_count'))})")
                logger.info(f"Brand        : {product.get('brand')} (type: {type(product.get('brand'))})")
                logger.info(f"Availability : {product.get('availability')}")
                logger.info(f"Platform     : {product.get('platform')}")
                logger.info(f"Timestamp    : {product.get('timestamp')}")
                logger.info(f"URL          : {product.get('url')[:80]}...")
                logger.info("=" * 70)
                
                # CRITICAL: Save to database with correct types
                try:
                    save_product_to_db(product)
                    logger.info("✓ Saved to database")
                except Exception as e:
                    logger.error(f"✗ Database save failed: {e}", exc_info=True)
                
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error: {e}")
            except Exception as e:
                logger.error(f"Error processing message: {e}", exc_info=True)
        
    except KafkaError as e:
        logger.error(f"Kafka consumer error: {e}")
    except KeyboardInterrupt:
        logger.info("\nConsumer stopped by user")
    finally:
        if 'consumer' in locals():
            consumer.close()
            logger.info("Kafka consumer closed")


if __name__ == "__main__":
    start_consumer()