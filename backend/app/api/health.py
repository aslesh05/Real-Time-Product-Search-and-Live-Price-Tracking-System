"""
=============================================================================
Module  : api/health.py
Purpose : Health check endpoint for load balancers, uptime monitors, and
          Kubernetes liveness/readiness probes.
Layer   : API Layer
=============================================================================
"""

from fastapi import APIRouter
from app.storage.database import get_db_connection
from app.utils.logger import setup_logger

logger = setup_logger("health_api")
router = APIRouter()


@router.get("/health", summary="System Health Check")
async def health_check():
    """
    Returns the operational status of the API and its dependencies.
    - 'api': Always 'ok' if this endpoint is reachable.
    - 'database': Tests a live SQLite connection.
    """
    db_status = "ok"
    try:
        conn = get_db_connection()
        conn.execute("SELECT 1")
        conn.close()
    except Exception as e:
        logger.warning(f"Database health check failed: {e}")
        db_status = f"error: {str(e)}"

    return {
        "status": "ok",
        "api": "ok",
        "database": db_status,
        "version": "1.0.0",
    }