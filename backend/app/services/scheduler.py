from apscheduler.schedulers.background import BackgroundScheduler
from app.services.search_service import SearchService
from app.utils.logger import setup_logger
import sqlite3

logger = setup_logger("price_scheduler")

scheduler = BackgroundScheduler()

def get_tracked_products():
    conn = sqlite3.connect("data/price_tracker.db")
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT product_name FROM price_records")
    rows = cursor.fetchall()
    conn.close()
    return [row[0] for row in rows]

def scrape_prices():
    logger.info("Scheduled price scrape started")
    service = SearchService()
    products = get_tracked_products()
    for product in products:
        try:
            logger.info(f"Scraping price for: {product}")
            service.search(product, limit=5)
        except Exception as e:
            logger.error(f"Failed scraping {product}: {e}")
            logger.info("Scheduled scraping finished")

def start_scheduler():
    scheduler.add_job(scrape_prices, trigger="interval", minutes=10, id="price_scraper_job", replace_existing=True)
    scheduler.start()
    scrape_prices()
    logger.info("Price tracking scheduler started")
