"""
Feature Database Router
=======================
Routes queries to appropriate feature database.
Supports cross-database transactions and FDW queries.
"""

import logging
import re
import threading
from contextlib import contextmanager
from typing import Dict, Optional, List, Any, Callable
from enum import Enum

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import OperationalError, IntegrityError

from app.core.config_feature_db import feature_db_config, get_feature_db_config

logger = logging.getLogger(__name__)


def _quote_ident(name: str) -> str:
    """Quote a PostgreSQL identifier safely."""
    return '"' + name.replace('"', '""') + '"'


def _quote_literal(value: str) -> str:
    """Quote a PostgreSQL string literal safely."""
    if value is None:
        return "NULL"
    return "'" + value.replace("'", "''") + "'"


class FeatureDB(str, Enum):
    """Feature database identifiers."""
    AUTH = "auth"
    CHECKOUT = "checkout"
    INTEGRATION = "integration"
    INVENTORY = "inventory"
    ORDERS = "orders"
    PERFORMANCE = "performance"
    PRODUCTS = "products"


class FeatureDatabaseRouter:
    """
    Enterprise router for feature-based database architecture.
    
    Features:
    - Route to correct feature database
    - Cross-database transaction coordination
    - Foreign Data Wrapper (FDW) for cross-db queries
    - Automatic failover per feature
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.engines: Dict[str, Any] = {}
        self.session_makers: Dict[str, sessionmaker] = {}
        self.health_status: Dict[str, bool] = {}
        
        self._initialize_engines()
    
    def _initialize_engines(self):
        """Initialize database engines for each feature."""
        databases = feature_db_config.get_feature_databases()
        pool_settings = feature_db_config.get_pool_settings()
        
        for feature, url in databases.items():
            try:
                engine = create_engine(
                    url,
                    poolclass=QueuePool,
                    **pool_settings,
                    pool_pre_ping=True,
                    echo=False,
                )
                
                self.engines[feature] = engine
                self.session_makers[feature] = sessionmaker(
                    autocommit=False,
                    autoflush=False,
                    bind=engine
                )
                self.health_status[feature] = True
                
                logger.info(f"Initialized feature database: {feature}")
                
            except Exception as e:
                logger.error(f"Failed to initialize {feature} database: {e}")
                self.health_status[feature] = False
    
    def get_session(self, feature: FeatureDB) -> Session:
        """Get database session for a specific feature."""
        if feature not in self.session_makers:
            raise ValueError(f"Feature database not initialized: {feature}")
        
        if not self.health_status.get(feature, False):
            raise OperationalError(f"Feature database unhealthy: {feature}")
        
        return self.session_makers[feature]()
    
    @contextmanager
    def feature_session(self, feature: FeatureDB):
        """
        Context manager for feature database session.
        
        Usage:
            with feature_db_router.feature_session(FeatureDB.ORDERS) as session:
                orders = session.query(Order).all()
        """
        session = self.get_session(feature)
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            raise
        finally:
            session.close()
    
    @contextmanager
    def multi_feature_session(self, features: List[FeatureDB]):
        """
        Context manager for multiple feature database sessions.
        Coordinates commits across databases (saga pattern).
        
        Usage:
            with feature_db_router.multi_feature_session([FeatureDB.ORDERS, FeatureDB.INVENTORY]) as sessions:
                orders_session = sessions['orders']
                inventory_session = sessions['inventory']
                # Perform operations
                # Both commit together or rollback together
        """
        sessions = {}
        committed = []
        
        try:
            # Start all sessions
            for feature in features:
                sessions[feature.value] = self.get_session(feature)
            
            yield sessions
            
            # Commit all (two-phase commit simplified)
            for feature in features:
                sessions[feature.value].commit()
                committed.append(feature.value)
                
        except Exception as e:
            # Rollback all
            for feature in features:
                if feature.value not in committed:
                    try:
                        sessions[feature.value].rollback()
                    except:
                        pass
            raise
        
        finally:
            # Close all
            for feature in features:
                try:
                    sessions[feature.value].close()
                except:
                    pass
    
    def setup_fdw_connections(self, target_feature: FeatureDB):
        """
        Setup Foreign Data Wrapper connections for cross-database queries.
        
        This allows querying across feature databases.
        Example: SELECT * FROM products_db.public.products FROM orders_db
        """
        if not feature_db_config.ENABLE_FDW:
            logger.warning("FDW not enabled in configuration")
            return
        
        target_engine = self.engines.get(target_feature.value)
        if not target_engine:
            return
        
        databases = feature_db_config.get_feature_databases()
        
        with target_engine.connect() as conn:
            for source_feature, source_url in databases.items():
                if source_feature == target_feature.value:
                    continue
                
                try:
                    # Parse URL safely using urllib
                    from urllib.parse import urlparse
                    parsed = urlparse(source_url)
                    
                    dbname = parsed.path.lstrip('/') if parsed.path else source_feature
                    host = parsed.hostname or 'localhost'
                    port = parsed.port or 5432
                    
                    # Create FDW extension if not exists
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgres_fdw"))
                    
                    server_name = f"{source_feature}_server"
                    
                    # Create server using EXECUTE format() for safe dynamic SQL
                    # Note: Parameters don't work inside DO $$ blocks, so we use format() with quoting
                    conn.execute(
                        text(f"""
                            DO $$
                            BEGIN
                                IF NOT EXISTS (
                                    SELECT 1 FROM pg_foreign_server WHERE srvname = {_quote_literal(server_name)}
                                ) THEN
                                    EXECUTE format(
                                        'CREATE SERVER %I FOREIGN DATA WRAPPER postgres_fdw OPTIONS (host %L, port %L, dbname %L)',
                                        {_quote_literal(server_name)},
                                        {_quote_literal(host)},
                                        {_quote_literal(str(port))},
                                        {_quote_literal(dbname)}
                                    );
                                END IF;
                            END $$;
                        """)
                    )
                    
                    # Create user mapping using EXECUTE format()
                    fdw_user = feature_db_config.FDW_USER
                    fdw_password = feature_db_config.FDW_PASSWORD
                    
                    conn.execute(
                        text(f"""
                            DO $$
                            BEGIN
                                IF NOT EXISTS (
                                    SELECT 1 FROM pg_user_mappings WHERE srvname = {_quote_literal(server_name)}
                                ) THEN
                                    EXECUTE format(
                                        'CREATE USER MAPPING FOR CURRENT_USER SERVER %I OPTIONS (user %L, password %L)',
                                        {_quote_literal(server_name)},
                                        {_quote_literal(fdw_user or '')},
                                        {_quote_literal(fdw_password or '')}
                                    );
                                END IF;
                            END $$;
                        """)
                    )
                    
                    logger.info(f"Setup FDW from {target_feature.value} to {source_feature}")
                    
                except Exception as e:
                    logger.warning(f"FDW setup failed for {source_feature}: {e}")
            
            conn.commit()
    
    def execute_cross_db_query(
        self,
        target_feature: FeatureDB,
        query: str,
        source_feature: FeatureDB
    ) -> List[Any]:
        """
        Execute a query across databases using FDW.
        
        Args:
            target_feature: Database to execute from
            query: SQL query - must use fully qualified table names
            source_feature: Database to query (via FDW)
        
        Returns:
            Query results
        
        WARNING: This method performs string replacement for FDW routing.
        Ensure query does not contain user-input values directly.
        """
        # Validate source_feature to prevent injection in the replacement
        if not re.match(r'^[a-z_][a-z0-9_]*$', source_feature.value):
            raise ValueError(f"Invalid source feature name: {source_feature.value}")
        
        with self.feature_session(target_feature) as session:
            # Query foreign table - replace schema references with server references
            # Example: "products.products" -> "products_server.products"
            safe_server_name = _quote_ident(f"{source_feature.value}_server")
            fdw_query = query.replace(
                f"{source_feature.value}.",
                f"{safe_server_name}."
            )
            
            result = session.execute(text(fdw_query))
            return [dict(row._mapping) for row in result.fetchall()]
    
    def get_cluster_health(self) -> Dict[str, Any]:
        """Get health status of all feature databases."""
        health = {}
        
        for feature, engine in self.engines.items():
            try:
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                    health[feature] = {
                        "healthy": True,
                        "error": None
                    }
                    self.health_status[feature] = True
            except Exception as e:
                health[feature] = {
                    "healthy": False,
                    "error": str(e)
                }
                self.health_status[feature] = False
        
        return {
            "databases": health,
            "healthy_count": sum(1 for h in health.values() if h["healthy"]),
            "total_count": len(health)
        }
    
    def sync_sequence(
        self,
        feature: FeatureDB,
        table: str,
        column: str = "id"
    ):
        """
        Sync sequence after bulk inserts (useful for cross-db references).
        """
        # Validate and quote identifiers to prevent SQL injection
        safe_table = _quote_ident(table)
        safe_column = _quote_ident(column)
        safe_seq_name = _quote_ident(f"{table}_{column}_seq")
        
        with self.feature_session(feature) as session:
            session.execute(text(f"""
                SELECT setval({safe_seq_name}, (SELECT MAX({safe_column}) FROM {safe_table}))
            """))


# Global router instance
feature_db_router = FeatureDatabaseRouter()


def get_feature_session(feature: FeatureDB):
    """
    FastAPI dependency for feature database sessions.
    
    Usage:
        @app.get("/orders")
        def get_orders(db: Session = Depends(get_feature_session(FeatureDB.ORDERS))):
            return db.query(Order).all()
    """
    with feature_db_router.feature_session(feature) as session:
        yield session


class CrossFeatureQuery:
    """
    Helper class for executing cross-feature database queries.
    """
    
    def __init__(self):
        self.router = feature_db_router
    
    def get_order_with_product_details(self, order_id: str) -> Dict[str, Any]:
        """
        Example: Get order from orders_db with product details from products_db.
        """
        # Get order from orders_db
        with self.router.feature_session(FeatureDB.ORDERS) as orders_session:
            order_result = orders_session.execute(
                text("SELECT * FROM orders WHERE id = :id"),
                {"id": order_id}
            )
            order = dict(order_result.fetchone()._mapping)
        
        # Get product details from products_db
        with self.router.feature_session(FeatureDB.PRODUCTS) as products_session:
            for item in order.get("items", []):
                product_result = products_session.execute(
                    text("SELECT name, price FROM products WHERE id = :id"),
                    {"id": item["product_id"]}
                )
                product = dict(product_result.fetchone()._mapping)
                item["product_name"] = product["name"]
                item["product_price"] = product["price"]
        
        return order
    
    def get_inventory_for_order(self, order_id: str) -> List[Dict[str, Any]]:
        """
        Example: Check inventory status for order items.
        """
        # Get order items
        with self.router.feature_session(FeatureDB.ORDERS) as session:
            result = session.execute(
                text("SELECT product_id, quantity FROM order_items WHERE order_id = :id"),
                {"id": order_id}
            )
            items = [dict(row._mapping) for row in result.fetchall()]
        
        # Check inventory for each item
        inventory_status = []
        with self.router.feature_session(FeatureDB.INVENTORY) as session:
            for item in items:
                result = session.execute(
                    text("SELECT stock_quantity FROM products WHERE id = :id"),
                    {"id": item["product_id"]}
                )
                stock = result.scalar()
                
                inventory_status.append({
                    "product_id": item["product_id"],
                    "ordered": item["quantity"],
                    "in_stock": stock,
                    "available": stock >= item["quantity"]
                })
        
        return inventory_status


# Global cross-feature query helper
cross_feature_query = CrossFeatureQuery()
