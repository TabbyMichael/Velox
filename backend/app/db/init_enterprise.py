"""
Enterprise Database Initialization Module
======================================
Handles initialization of the multi-database smokeshop architecture.

Features:
- Multi-node cluster setup
- Schema creation across all databases
- Tenant onboarding workflows
- Migration coordination
"""

import logging
from typing import Optional, List, Dict, Any

from sqlalchemy import text

from app.db.enterprise_router import cluster_manager, DatabaseRole
from app.db.enterprise_schema import (
    CORE_SCHEMA,
    INVENTORY_SCHEMA,
    ORDERS_SCHEMA,
    PAYMENTS_SCHEMA,
    ANALYTICS_SCHEMA,
    SQLALCHEMY_SCHEMA_SETUP
)
from app.services.tenant_provisioning import (
    provisioning_service, TenantConfig, TenantTier
)

logger = logging.getLogger(__name__)


class EnterpriseDatabaseInitializer:
    """
    Enterprise-grade database initialization.
    
    Coordinates setup across multiple database nodes.
    """
    
    SCHEMAS = [
        ("core", CORE_SCHEMA),
        ("inventory", INVENTORY_SCHEMA),
        ("orders", ORDERS_SCHEMA),
        ("payments", PAYMENTS_SCHEMA),
        ("analytics", ANALYTICS_SCHEMA),
    ]
    
    def __init__(self):
        self.cluster = cluster_manager
    
    def initialize_cluster(self, create_default_tenant: bool = True) -> Dict[str, Any]:
        """
        Initialize the entire database cluster.
        
        Args:
            create_default_tenant: Whether to create a default tenant
        
        Returns:
            Initialization results
        """
        results = {
            "nodes_initialized": [],
            "schemas_created": [],
            "errors": [],
            "default_tenant": None
        }
        
        logger.info("Initializing enterprise database cluster")
        
        # Initialize each node
        for node_name in self.cluster.nodes.keys():
            try:
                self._initialize_node(node_name)
                results["nodes_initialized"].append(node_name)
            except Exception as e:
                logger.error(f"Failed to initialize node {node_name}: {e}")
                results["errors"].append({"node": node_name, "error": str(e)})
        
        # Create default tenant if requested
        if create_default_tenant and not results["errors"]:
            try:
                default_tenant = self._create_default_tenant()
                results["default_tenant"] = default_tenant
            except Exception as e:
                logger.error(f"Failed to create default tenant: {e}")
                results["errors"].append({"operation": "default_tenant", "error": str(e)})
        
        logger.info(f"Cluster initialization complete. Nodes: {len(results['nodes_initialized'])}")
        return results
    
    def _initialize_node(self, node_name: str):
        """Initialize a single database node."""
        logger.info(f"Initializing node: {node_name}")
        
        engine = self.cluster.engines.get(node_name)
        if not engine:
            raise ValueError(f"Engine not found for node: {node_name}")
        
        with engine.connect() as conn:
            # Create schemas
            for schema_name, schema_sql in self.SCHEMAS:
                self._execute_schema_sql(conn, schema_sql, schema_name)
            
            # Set up helper functions
            self._execute_schema_sql(conn, SQLALCHEMY_SCHEMA_SETUP, "helpers")
            
            conn.commit()
        
        logger.info(f"Node {node_name} initialized successfully")
    
    def _execute_schema_sql(self, conn: Any, sql: str, context: str):
        """Execute schema SQL with error handling."""
        statements = [s.strip() for s in sql.split(";") if s.strip()]
        
        for stmt in statements:
            if not stmt or stmt.startswith("--"):
                continue
            
            try:
                conn.execute(text(stmt))
            except Exception as e:
                # Check if it's an "already exists" error
                error_str = str(e).lower()
                if any(x in error_str for x in ["already exists", "duplicate", "exists"]):
                    logger.debug(f"Skipping existing object in {context}: {e}")
                else:
                    logger.warning(f"Schema statement failed in {context}: {e}")
    
    def _create_default_tenant(self) -> Dict[str, Any]:
        """Create the default/main tenant."""
        config = TenantConfig(
            name="Main Store",
            slug="main",
            tier=TenantTier.ENTERPRISE,
            settings={
                "is_default": True,
                "description": "Default tenant for main smokeshop operations"
            }
        )
        
        result = provisioning_service.provision_tenant(config)
        logger.info(f"Created default tenant: {result['tenant_id']}")
        
        return result
    
    def create_migration_template(self, tenant_id: Optional[str] = None) -> str:
        """
        Generate Alembic migration template for tenant.
        
        Args:
            tenant_id: Specific tenant, or None for core schema
        
        Returns:
            Migration file content
        """
        timestamp = __import__('datetime').datetime.now().strftime("%Y%m%d_%H%M%S")
        
        template = f'''"""
Enterprise Migration - {timestamp}
================================

Multi-database aware migration for smokeshop tenant schema.

Revision ID: {timestamp}
Revises: 
Create Date: {__import__('datetime').datetime.now().isoformat()}

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = '{timestamp}'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    """Apply migration to tenant database."""
    # Add migration logic here
    pass

def downgrade():
    """Revert migration."""
    # Add revert logic here
    pass
'''
        return template
    
    def verify_cluster_health(self) -> Dict[str, Any]:
        """Verify all nodes in cluster are healthy."""
        health = self.cluster.get_cluster_health()
        
        all_healthy = all(
            node["healthy"] for node in health["nodes"].values()
        )
        
        return {
            "healthy": all_healthy,
            "details": health,
            "recommendation": None if all_healthy else "Some nodes require attention"
        }
    
    def onboard_new_store(
        self,
        business_name: str,
        subdomain: str,
        admin_email: str,
        tier: str = "basic"
    ) -> Dict[str, Any]:
        """
        Complete onboarding workflow for a new smokeshop store.
        
        Args:
            business_name: Store name
            subdomain: Unique subdomain/slug
            admin_email: Store admin email
            tier: Service tier (basic, pro, enterprise)
        
        Returns:
            Onboarding result with credentials and setup info
        """
        logger.info(f"Onboarding new store: {business_name} ({subdomain})")
        
        # Provision tenant
        config = TenantConfig(
            name=business_name,
            slug=subdomain,
            tier=TenantTier(tier),
            settings={
                "admin_email": admin_email,
                "onboarded_at": __import__('datetime').datetime.now().isoformat()
            }
        )
        
        provision_result = provisioning_service.provision_tenant(config)
        tenant_id = provision_result["tenant_id"]
        
        # Additional onboarding steps would go here:
        # - Send welcome email
        # - Create admin user
        # - Set up default payment methods
        # - Configure tax settings
        # - Initialize analytics
        
        return {
            "tenant_id": tenant_id,
            "subdomain": subdomain,
            "database_info": provision_result,
            "next_steps": [
                "Configure payment gateway",
                "Add products to inventory",
                "Customize store theme",
                "Set up shipping methods"
            ],
            "api_endpoint": f"/api/v1/tenants/{tenant_id}",
            "admin_panel": f"https://{subdomain}.velox.store/admin"
        }


# Global initializer instance
db_initializer = EnterpriseDatabaseInitializer()


def init_enterprise_db(create_default_tenant: bool = True) -> Dict[str, Any]:
    """
    Main entry point for database initialization.
    
    Usage:
        from app.db.init_enterprise import init_enterprise_db
        
        result = init_enterprise_db()
        print(f"Initialized {len(result['nodes_initialized'])} nodes")
    """
    return db_initializer.initialize_cluster(create_default_tenant)


def onboard_store(**kwargs) -> Dict[str, Any]:
    """Convenience function for store onboarding."""
    return db_initializer.onboard_new_store(**kwargs)
