"""
Feature-Based Multi-Database Configuration
=========================================
Each feature has its own dedicated PostgreSQL database.

Features:
- auth_db: Authentication & authorization
- checkout_db: Checkout & cart management
- integration_db: Third-party integrations
- inventory_db: Product inventory & stock
- orders_db: Order management
- performance_db: Analytics & metrics
- products_db: Product catalog

Architecture:
┌─────────────────────────────────────────────────────────────┐
│                    Feature Database Cluster                  │
├─────────────────────────────────────────────────────────────┤
│  auth_db      │ users, sessions, roles, permissions          │
│  checkout_db  │ carts, payments, checkout_sessions           │
│  integration_db│ webhooks, sync_logs, external_apis        │
│  inventory_db │ stock, warehouses, movements, suppliers        │
│  orders_db    │ orders, order_items, shipments               │
│  performance_db│ metrics, events, aggregations              │
│  products_db  │ products, categories, attributes            │
└─────────────────────────────────────────────────────────────┘
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Dict, Optional, List
from functools import lru_cache


class FeatureDatabaseConfig(BaseSettings):
    """
    Configuration for feature-based database architecture.
    Each feature gets its own PostgreSQL database.
    """
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )
    
    PROJECT_NAME: str = "Velox Feature-DB Architecture"
    VERSION: str = "3.0.0-feature-db"
    
    # ==========================================
    # FEATURE DATABASE URLs
    # ==========================================
    
    # Auth Database - User management, sessions, RBAC
    AUTH_DATABASE_URL: str = "postgresql://user:pass@localhost:5432/auth_db"
    
    # Checkout Database - Carts, payments, checkout flow
    CHECKOUT_DATABASE_URL: str = "postgresql://user:pass@localhost:5432/checkout_db"
    
    # Integration Database - Webhooks, third-party sync
    INTEGRATION_DATABASE_URL: str = "postgresql://user:pass@localhost:5432/integration_db"
    
    # Inventory Database - Stock, warehouses, movements
    INVENTORY_DATABASE_URL: str = "postgresql://user:pass@localhost:5432/inventory_db"
    
    # Orders Database - Orders, order items, fulfillment
    ORDERS_DATABASE_URL: str = "postgresql://user:pass@localhost:5432/orders_db"
    
    # Performance Database - Metrics, analytics, events
    PERFORMANCE_DATABASE_URL: str = "postgresql://user:pass@localhost:5432/performance_db"
    
    # Products Database - Product catalog, categories
    PRODUCTS_DATABASE_URL: str = "postgresql://user:pass@localhost:5432/products_db"
    
    # ==========================================
    # CROSS-DATABASE CONFIGURATION
    # ==========================================
    
    # Foreign Data Wrapper (FDW) for cross-db queries
    ENABLE_FDW: bool = True
    FDW_USER: str = "fdw_reader"
    FDW_PASSWORD: str = "fdw_secure_pass"
    
    # Cross-database transaction coordination
    ENABLE_DISTRIBUTED_TRANSACTIONS: bool = True
    TRANSACTION_COORDINATOR_URL: Optional[str] = None
    
    # ==========================================
    # CONNECTION POOL SETTINGS (Per Database)
    # ==========================================
    POOL_SIZE: int = 10
    MAX_OVERFLOW: int = 20
    POOL_TIMEOUT: int = 30
    POOL_RECYCLE: int = 1800
    
    # ==========================================
    # SECURITY
    # ==========================================
    SECRET_KEY: str
    ENCRYPTION_KEY: Optional[str] = None
    
    # Database-level security
    ENABLE_DATABASE_ENCRYPTION: bool = True
    SSL_MODE: str = "require"
    
    # ==========================================
    # MONITORING
    # ==========================================
    ENABLE_FEATURE_DB_MONITORING: bool = True
    HEALTH_CHECK_INTERVAL: int = 30
    
    def get_feature_databases(self) -> Dict[str, str]:
        """Get mapping of feature names to database URLs."""
        return {
            "auth": self.AUTH_DATABASE_URL,
            "checkout": self.CHECKOUT_DATABASE_URL,
            "integration": self.INTEGRATION_DATABASE_URL,
            "inventory": self.INVENTORY_DATABASE_URL,
            "orders": self.ORDERS_DATABASE_URL,
            "performance": self.PERFORMANCE_DATABASE_URL,
            "products": self.PRODUCTS_DATABASE_URL,
        }
    
    def get_database_for_feature(self, feature: str) -> str:
        """Get database URL for a specific feature."""
        databases = self.get_feature_databases()
        if feature not in databases:
            raise ValueError(f"Unknown feature: {feature}. Available: {list(databases.keys())}")
        return databases[feature]
    
    def get_pool_settings(self) -> Dict[str, int]:
        """Get connection pool settings."""
        return {
            "pool_size": self.POOL_SIZE,
            "max_overflow": self.MAX_OVERFLOW,
            "pool_timeout": self.POOL_TIMEOUT,
            "pool_recycle": self.POOL_RECYCLE,
        }


@lru_cache()
def get_feature_db_config() -> FeatureDatabaseConfig:
    """Cached configuration instance."""
    return FeatureDatabaseConfig()


# Global configuration
feature_db_config = get_feature_db_config()


# Feature database naming convention
FEATURE_DATABASE_NAMES = [
    "auth_db",
    "checkout_db",
    "integration_db",
    "inventory_db",
    "orders_db",
    "performance_db",
    "products_db",
]


def validate_feature_db_setup() -> Dict[str, bool]:
    """Validate that all feature databases are configured."""
    config = get_feature_db_config()
    databases = config.get_feature_databases()
    
    results = {}
    for feature, url in databases.items():
        # Check if URL is valid format
        results[feature] = url.startswith("postgresql://") and len(url) > 20
    
    return results
