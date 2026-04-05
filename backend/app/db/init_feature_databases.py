"""
Feature Database Initialization Service
=====================================
Initializes and manages the 7 feature-specific PostgreSQL databases.
"""

import logging
from typing import Dict, List, Optional, Any

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.core.config_feature_db import feature_db_config, FEATURE_DATABASE_NAMES
from app.db.feature_schemas import FEATURE_DATABASE_SCHEMAS
from app.db.feature_router import feature_db_router

logger = logging.getLogger(__name__)


class FeatureDatabaseInitializer:
    """
    Manages initialization of all feature databases.
    
    Creates databases, applies schemas, and sets up cross-database connections.
    """
    
    def __init__(self):
        self.config = feature_db_config
        self.schemas = FEATURE_DATABASE_SCHEMAS
    
    def initialize_all_databases(self) -> Dict[str, Any]:
        """
        Initialize all 7 feature databases.
        
        Returns:
            Results per database
        """
        results = {}
        databases = self.config.get_feature_databases()
        
        for feature, url in databases.items():
            try:
                result = self._initialize_feature_database(feature, url)
                results[feature] = result
                logger.info(f"Initialized {feature} database")
            except Exception as e:
                logger.error(f"Failed to initialize {feature} database: {e}")
                results[feature] = {"success": False, "error": str(e)}
        
        # Setup FDW connections after all databases exist
        if self.config.ENABLE_FDW:
            self._setup_cross_database_connections()
        
        return results
    
    def _initialize_feature_database(self, feature: str, url: str) -> Dict[str, Any]:
        """Initialize a single feature database."""
        # Create engine
        engine = create_engine(url, poolclass=NullPool)
        
        try:
            # Apply schema
            schema_sql = self.schemas.get(feature, "")
            
            with engine.connect() as conn:
                # Execute schema SQL
                statements = [s.strip() for s in schema_sql.split(";") if s.strip()]
                
                for statement in statements:
                    if not statement or statement.startswith("--"):
                        continue
                    
                    try:
                        conn.execute(text(statement))
                    except Exception as e:
                        # Check if it's an "already exists" error
                        error_str = str(e).lower()
                        if any(x in error_str for x in ["already exists", "duplicate"]):
                            logger.debug(f"Skipping existing object in {feature}: {e}")
                        else:
                            logger.warning(f"Schema statement failed in {feature}: {e}")
                
                conn.commit()
            
            engine.dispose()
            
            return {
                "success": True,
                "feature": feature,
                "url": url.replace("://", "://***:***@"),  # Mask credentials
                "message": f"{feature} database initialized"
            }
            
        except Exception as e:
            engine.dispose()
            raise
    
    def _setup_cross_database_connections(self):
        """Setup Foreign Data Wrappers for cross-database queries."""
        from app.db.feature_router import FeatureDB
        
        for feature in FeatureDB:
            try:
                feature_db_router.setup_fdw_connections(feature)
                logger.info(f"Setup FDW connections for {feature.value}")
            except Exception as e:
                logger.warning(f"FDW setup failed for {feature.value}: {e}")
    
    def verify_database_health(self) -> Dict[str, Any]:
        """Verify all feature databases are healthy."""
        return feature_db_router.get_cluster_health()
    
    def reset_database(self, feature: str) -> bool:
        """
        Reset a feature database (DROP and recreate).
        
        WARNING: Destroys all data!
        """
        url = self.config.get_database_for_feature(feature)
        
        # Parse URL to get database name
        db_name = url.rsplit("/", 1)[-1]
        
        # Connect to postgres system database
        system_url = url.rsplit("/", 1)[0] + "/postgres"
        engine = create_engine(system_url, poolclass=NullPool)
        
        try:
            with engine.connect() as conn:
                # Terminate connections
                conn.execute(text(f"""
                    SELECT pg_terminate_backend(pid) 
                    FROM pg_stat_activity 
                    WHERE datname = '{db_name}'
                """))
                
                # Drop and recreate
                conn.execute(text(f"DROP DATABASE IF EXISTS {db_name}"))
                conn.execute(text(f"CREATE DATABASE {db_name}"))
                conn.commit()
            
            engine.dispose()
            
            # Re-initialize
            self._initialize_feature_database(feature, url)
            
            logger.info(f"Reset {feature} database")
            return True
            
        except Exception as e:
            logger.error(f"Failed to reset {feature} database: {e}")
            engine.dispose()
            return False
    
    def get_database_statistics(self) -> Dict[str, Any]:
        """Get statistics for all feature databases."""
        stats = {}
        databases = self.config.get_feature_databases()
        
        for feature, url in databases.items():
            try:
                engine = create_engine(url, poolclass=NullPool)
                
                with engine.connect() as conn:
                    # Get table count
                    result = conn.execute(text("""
                        SELECT COUNT(*) 
                        FROM information_schema.tables 
                        WHERE table_schema = 'public'
                    """))
                    table_count = result.scalar()
                    
                    # Get total rows estimate
                    result = conn.execute(text("""
                        SELECT SUM(n_live_tup) 
                        FROM pg_stat_user_tables
                    """))
                    row_count = result.scalar() or 0
                    
                    stats[feature] = {
                        "tables": table_count,
                        "estimated_rows": row_count,
                        "status": "connected"
                    }
                
                engine.dispose()
                
            except Exception as e:
                stats[feature] = {
                    "status": "error",
                    "error": str(e)
                }
        
        return stats


# Global initializer
feature_db_initializer = FeatureDatabaseInitializer()


def init_feature_databases() -> Dict[str, Any]:
    """Convenience function to initialize all feature databases."""
    return feature_db_initializer.initialize_all_databases()


def check_feature_db_health() -> Dict[str, Any]:
    """Check health of all feature databases."""
    return feature_db_initializer.verify_database_health()
