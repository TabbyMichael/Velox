"""
Enterprise Multi-Database Configuration
======================================
Senior-level configuration for multi-database Smokeshop architecture.
Supports: primary/replicas, sharding, tenant isolation, and failover.
"""

from pydantic_settings import BaseSettings
from typing import Optional, Dict, List
from functools import lru_cache
import os


class DatabaseNode:
    """Represents a single database node in the cluster."""
    def __init__(
        self,
        name: str,
        url: str,
        role: str = "primary",  # primary, replica, analytics
        shard_key: Optional[str] = None,
        weight: int = 1,
        region: str = "us-east-1",
        is_active: bool = True
    ):
        self.name = name
        self.url = url
        self.role = role
        self.shard_key = shard_key
        self.weight = weight
        self.region = region
        self.is_active = is_active


class Settings(BaseSettings):
    PROJECT_NAME: str = "Velox Smoke Shop Enterprise API"
    VERSION: str = "2.0.0-enterprise"
    API_V1_STR: str = "/api/v1"
    
    # ==========================================
    # ENTERPRISE MULTI-DATABASE CONFIGURATION
    # ==========================================
    
    # Primary database (write operations)
    DATABASE_URL: str  # Legacy support - maps to primary
    
    # Feature Database URLs (multi-database architecture)
    AUTH_DATABASE_URL: Optional[str] = None
    CHECKOUT_DATABASE_URL: Optional[str] = None
    INTEGRATION_DATABASE_URL: Optional[str] = None
    INVENTORY_DATABASE_URL: Optional[str] = None
    ORDERS_DATABASE_URL: Optional[str] = None
    PERFORMANCE_DATABASE_URL: Optional[str] = None
    PRODUCTS_DATABASE_URL: Optional[str] = None
    
    # Multi-database cluster configuration (JSON or env vars)
    # Format: {"primary": "postgres://...", "replica_1": "postgres://...", "shard_1": "postgres://..."}
    DATABASE_CLUSTER_CONFIG: Optional[str] = None
    
    # Individual database URLs (for explicit configuration)
    DB_PRIMARY_URL: Optional[str] = None
    DB_REPLICA_1_URL: Optional[str] = None
    DB_REPLICA_2_URL: Optional[str] = None
    DB_ANALYTICS_URL: Optional[str] = None
    
    # Sharding configuration
    SHARD_COUNT: int = 4  # Number of logical shards
    SHARD_MAPPING: Optional[str] = None  # JSON mapping of tenant_id -> shard
    
    # Database routing strategy
    DB_ROUTING_STRATEGY: str = "round_robin"  # round_robin, weighted, geographic
    
    # Connection pool settings per database role
    POOL_SIZE_PRIMARY: int = 20
    POOL_SIZE_REPLICA: int = 30
    POOL_SIZE_ANALYTICS: int = 10
    MAX_OVERFLOW: int = 30
    POOL_TIMEOUT: int = 30
    POOL_RECYCLE: int = 1800
    
    # Failover settings
    FAILOVER_ENABLED: bool = True
    HEALTH_CHECK_INTERVAL: int = 30  # seconds
    FAILOVER_RETRY_ATTEMPTS: int = 3
    FAILOVER_RETRY_DELAY: int = 1  # seconds
    
    # Read replica routing
    READ_REPLICA_ENABLED: bool = True
    READ_REPLICA_THRESHOLD: int = 100  # ms - route to replica if primary latency > threshold
    
    # ==========================================
    # SECURITY
    # ==========================================
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Encryption for tenant data at rest
    ENCRYPTION_KEY: Optional[str] = None
    
    # ==========================================
    # TENANCY
    # ==========================================
    MULTI_TENANT_MODE: str = "schema"  # schema, database, hybrid
    TENANT_ISOLATION_LEVEL: str = "strict"  # strict, logical, none
    DEFAULT_TENANT_DB: str = "primary"  # Default database for new tenants
    
    # Tenant database provisioning
    TENANT_AUTO_PROVISION: bool = True
    TENANT_DB_NAMING_PATTERN: str = "smokeshop_{tenant_id}"
    
    # ==========================================
    # CORS & API
    # ==========================================
    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # ==========================================
    # AGE VERIFICATION (Smokeshop specific)
    # ==========================================
    MINIMUM_AGE: int = 21
    AGE_VERIFICATION_PROVIDER: Optional[str] = None
    
    # ==========================================
    # PAYMENT PROCESSING
    # ==========================================
    STRIPE_SECRET_KEY: Optional[str] = None
    STRIPE_WEBHOOK_SECRET: Optional[str] = None
    PAYMENT_DB_ISOLATION: bool = True  # Separate transactions DB
    
    # ==========================================
    # CACHING & MESSAGING
    # ==========================================
    REDIS_URL: Optional[str] = None
    REDIS_CLUSTER_URLS: Optional[str] = None  # Comma-separated for cluster
    
    # ==========================================
    # MONITORING & OBSERVABILITY
    # ==========================================
    ENABLE_DB_QUERY_LOGGING: bool = False
    SLOW_QUERY_THRESHOLD_MS: int = 1000
    METRICS_ENABLED: bool = True
    METRICS_DB_URL: Optional[str] = None  # Separate DB for metrics
    
    # ==========================================
    # BACKUP & DR
    # ==========================================
    BACKUP_S3_BUCKET: Optional[str] = None
    BACKUP_RETENTION_DAYS: int = 30
    POINT_IN_TIME_RECOVERY: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True
    
    # ==========================================
    # ENTERPRISE DATABASE CLUSTER METHODS
    # ==========================================
    
    def get_database_nodes(self) -> Dict[str, DatabaseNode]:
        """Build database node configuration from settings."""
        nodes = {}
        
        # Primary node (required)
        primary_url = self.DB_PRIMARY_URL or self.DATABASE_URL
        nodes["primary"] = DatabaseNode(
            name="primary",
            url=primary_url,
            role="primary",
            weight=10,
            region="us-east-1"
        )
        
        # Read replicas
        if self.DB_REPLICA_1_URL:
            nodes["replica_1"] = DatabaseNode(
                name="replica_1",
                url=self.DB_REPLICA_1_URL,
                role="replica",
                weight=5,
                region="us-west-1"
            )
        
        if self.DB_REPLICA_2_URL:
            nodes["replica_2"] = DatabaseNode(
                name="replica_2",
                url=self.DB_REPLICA_2_URL,
                role="replica",
                weight=5,
                region="eu-west-1"
            )
        
        # Analytics database
        if self.DB_ANALYTICS_URL:
            nodes["analytics"] = DatabaseNode(
                name="analytics",
                url=self.DB_ANALYTICS_URL,
                role="analytics",
                weight=3,
                region="us-east-1"
            )
        
        # Parse cluster config if provided
        if self.DATABASE_CLUSTER_CONFIG:
            import json
            try:
                cluster_config = json.loads(self.DATABASE_CLUSTER_CONFIG)
                for name, config in cluster_config.items():
                    if name not in nodes:
                        nodes[name] = DatabaseNode(
                            name=name,
                            url=config["url"],
                            role=config.get("role", "replica"),
                            shard_key=config.get("shard_key"),
                            weight=config.get("weight", 1),
                            region=config.get("region", "us-east-1")
                        )
            except json.JSONDecodeError:
                pass
        
        return nodes
    
    def get_shard_for_tenant(self, tenant_id: str) -> int:
        """Determine which shard a tenant belongs to using consistent hashing."""
        import hashlib
        hash_val = int(hashlib.md5(tenant_id.encode()).hexdigest(), 16)
        return hash_val % self.SHARD_COUNT
    
    def get_connection_pool_settings(self, role: str = "primary") -> dict:
        """Get connection pool settings based on database role."""
        settings_map = {
            "primary": {
                "pool_size": self.POOL_SIZE_PRIMARY,
                "max_overflow": self.MAX_OVERFLOW,
                "pool_timeout": self.POOL_TIMEOUT,
                "pool_recycle": self.POOL_RECYCLE,
            },
            "replica": {
                "pool_size": self.POOL_SIZE_REPLICA,
                "max_overflow": self.MAX_OVERFLOW * 2,
                "pool_timeout": self.POOL_TIMEOUT,
                "pool_recycle": self.POOL_RECYCLE,
            },
            "analytics": {
                "pool_size": self.POOL_SIZE_ANALYTICS,
                "max_overflow": 10,
                "pool_timeout": 60,  # Longer timeout for analytics
                "pool_recycle": self.POOL_RECYCLE,
            }
        }
        return settings_map.get(role, settings_map["primary"])


@lru_cache()
def get_settings() -> Settings:
    """Cached settings instance for performance."""
    return Settings()


# Global settings instance
settings = get_settings()
