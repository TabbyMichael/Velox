from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import OperationalError, DisconnectionError
from app.core.config import settings
import logging

# Enterprise multi-database support (optional import)
try:
    from app.db.enterprise_router import (
        cluster_manager,
        get_routed_session,
        with_tenant_routing,
        DatabaseRole,
        RoutingStrategy
    )
    ENTERPRISE_MODE = True
except ImportError:
    ENTERPRISE_MODE = False

logger = logging.getLogger(__name__)

# FORTIFIED: Connection pool configuration for production workloads
# - pool_size: Number of persistent connections to maintain
# - max_overflow: Additional connections allowed during peak load
# - pool_pre_ping: Test connections before use to detect stale connections
# - pool_recycle: Recycle connections after 30 minutes to prevent stale connections
# - pool_timeout: Seconds to wait for available connection before raising error
engine = create_engine(
    settings.DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,              # Base pool size
    max_overflow=20,           # Additional connections under load
    pool_pre_ping=True,        # Verify connection health before use
    pool_recycle=1800,         # Recycle connections every 30 minutes
    pool_timeout=30,           # Wait up to 30s for available connection
    echo=False,                # Set to True for SQL debugging
)

# /* FORTIFIED: Apply database/session-level timeouts only when supported by the target engine. */
@event.listens_for(engine, "connect")
def set_connection_timeout(dbapi_connection, connection_record):
    """Set session-level timeouts for query and lock waiting."""
    # NOTE: These are PostgreSQL settings. Other engines will error on these statements.
    if engine.dialect.name != "postgresql":
        return

    cursor = dbapi_connection.cursor()
    try:
        # Set statement timeout to 30 seconds (prevents runaway queries)
        cursor.execute("SET statement_timeout = '30s'")
        # Set lock timeout to 10 seconds (prevents indefinite waiting for locks)
        cursor.execute("SET lock_timeout = '10s'")
    finally:
        cursor.close()


# /* FORTIFIED: Provide a DB connectivity + pool sanity check for ops and alerting. */
def check_database_health() -> dict:
    """Check database connectivity and pool health."""
    try:
        with engine.connect() as conn:
            # Test basic connectivity
            conn.execute(text("SELECT 1"))
            
        # Get pool status (SQLAlchemy doesn't expose this directly, estimate based on pool class)
        pool = engine.pool
        pool_status = {
            "pool_size": getattr(pool, 'size', 'N/A'),
            "checked_in": getattr(pool, 'checked_in', 'N/A'),
            "checked_out": getattr(pool, 'checked_out', 'N/A'),
            "overflow": getattr(pool, 'overflow', 'N/A'),
        }
        
        return {
            "status": "healthy",
            "pool": pool_status,
            "error": None
        }
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return {
            "status": "unhealthy",
            "pool": None,
            "error": str(e)
        }


def get_db():
    """FORTIFIED: Database session dependency with proper error handling."""
    session = SessionLocal()
    retry_count = 0
    max_retries = 3
    
    while retry_count < max_retries:
        try:
            yield session
            break
        except (OperationalError, DisconnectionError) as e:
            retry_count += 1
            logger.warning(f"Database connection error (attempt {retry_count}/{max_retries}): {e}")
            session.close()
            session = SessionLocal()
            if retry_count >= max_retries:
                raise
        except Exception as e:
            session.rollback()
            raise
        finally:
            session.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
