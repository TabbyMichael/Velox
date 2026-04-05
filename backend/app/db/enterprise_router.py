"""
Enterprise Multi-Database Router
==============================
Senior-level database routing with tenant awareness, sharding, and failover.

Architecture:
- Primary: Write operations, strong consistency
- Replicas: Read operations, eventual consistency
- Shards: Horizontal partitioning by tenant
- Analytics: Read-only analytical queries
"""

import hashlib
import logging
import random
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Set, Callable, Any
from functools import wraps

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool, NullPool
from sqlalchemy.exc import OperationalError, DisconnectionError, TimeoutError

from app.core.config_enterprise import settings, DatabaseNode

logger = logging.getLogger(__name__)


class DatabaseRole(Enum):
    """Database node roles in the cluster."""
    PRIMARY = "primary"
    REPLICA = "replica"
    ANALYTICS = "analytics"
    SHARD = "shard"


class RoutingStrategy(Enum):
    """Strategies for routing to replicas."""
    ROUND_ROBIN = "round_robin"
    WEIGHTED = "weighted"
    GEOGRAPHIC = "geographic"
    LATENCY_BASED = "latency_based"


@dataclass
class NodeHealth:
    """Health status for a database node."""
    node_name: str
    is_healthy: bool = True
    last_check: float = field(default_factory=time.time)
    latency_ms: float = 0.0
    error_count: int = 0
    consecutive_failures: int = 0
    total_requests: int = 0
    failed_requests: int = 0


class DatabaseClusterManager:
    """
    Enterprise-grade database cluster manager.
    
    Features:
    - Automatic failover with health monitoring
    - Read/write splitting with routing strategies
    - Tenant-aware database selection
    - Connection pooling per node
    - Circuit breaker pattern for resilience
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
        self.nodes: Dict[str, DatabaseNode] = {}
        self.engines: Dict[str, Any] = {}
        self.session_makers: Dict[str, sessionmaker] = {}
        self.health_status: Dict[str, NodeHealth] = {}
        self._round_robin_counter = 0
        self._round_robin_lock = threading.Lock()  # Thread-safe counter lock
        self._health_check_thread: Optional[threading.Thread] = None
        self._shutdown = False
        self._circuit_breakers: Dict[str, Dict] = {}
        
        # Initialize from settings
        self._initialize_cluster()
        
        # Start health monitoring
        if settings.FAILOVER_ENABLED:
            self._start_health_monitoring()
    
    def _initialize_cluster(self):
        """Initialize all database nodes from configuration."""
        self.nodes = settings.get_database_nodes()
        
        for name, node in self.nodes.items():
            try:
                self._create_engine_for_node(name, node)
                self.health_status[name] = NodeHealth(node_name=name)
                self._circuit_breakers[name] = {
                    "failures": 0,
                    "last_failure": 0,
                    "state": "closed",  # closed, open, half_open
                    "threshold": 5,
                    "timeout": 60
                }
                logger.info(f"Initialized database node: {name} ({node.role})")
            except Exception as e:
                logger.error(f"Failed to initialize node {name}: {e}")
                self.health_status[name] = NodeHealth(
                    node_name=name,
                    is_healthy=False,
                    consecutive_failures=1
                )
    
    def _create_engine_for_node(self, name: str, node: DatabaseNode):
        """Create SQLAlchemy engine for a database node."""
        pool_settings = settings.get_connection_pool_settings(node.role)
        
        engine = create_engine(
            node.url,
            poolclass=QueuePool,
            **pool_settings,
            pool_pre_ping=True,
            echo=settings.ENABLE_DB_QUERY_LOGGING,
        )
        
        # Add connection initialization
        @event.listens_for(engine, "connect")
        def on_connect(dbapi_conn, connection_record):
            if engine.dialect.name == "postgresql":
                cursor = dbapi_conn.cursor()
                try:
                    cursor.execute("SET statement_timeout = '30s'")
                    cursor.execute("SET lock_timeout = '10s'")
                    # Set application name for monitoring
                    cursor.execute(f"SET application_name = 'velox_{name}'")
                finally:
                    cursor.close()
        
        self.engines[name] = engine
        self.session_makers[name] = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine
        )
    
    def _start_health_monitoring(self):
        """Start background health check thread."""
        def health_check_loop():
            while not self._shutdown:
                self._check_all_nodes_health()
                time.sleep(settings.HEALTH_CHECK_INTERVAL)
        
        self._health_check_thread = threading.Thread(
            target=health_check_loop,
            daemon=True,
            name="db-health-monitor"
        )
        self._health_check_thread.start()
        logger.info("Started database health monitoring")
    
    def _check_all_nodes_health(self):
        """Check health of all database nodes."""
        for name, engine in self.engines.items():
            start_time = time.time()
            try:
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                
                latency = (time.time() - start_time) * 1000
                
                # Update health status
                health = self.health_status[name]
                health.is_healthy = True
                health.latency_ms = latency
                health.last_check = time.time()
                health.consecutive_failures = 0
                health.total_requests += 1
                
                # Update circuit breaker
                cb = self._circuit_breakers[name]
                if cb["state"] == "half_open":
                    cb["state"] = "closed"
                    cb["failures"] = 0
                
                # Mark node active
                self.nodes[name].is_active = True
                
            except Exception as e:
                health = self.health_status[name]
                health.is_healthy = False
                health.consecutive_failures += 1
                health.total_requests += 1
                health.failed_requests += 1
                
                # Update circuit breaker
                cb = self._circuit_breakers[name]
                cb["failures"] += 1
                cb["last_failure"] = time.time()
                
                if cb["failures"] >= cb["threshold"]:
                    cb["state"] = "open"
                    logger.warning(f"Circuit breaker opened for node {name}")
                
                # Mark node inactive after consecutive failures
                if health.consecutive_failures >= settings.FAILOVER_RETRY_ATTEMPTS:
                    self.nodes[name].is_active = False
                    logger.error(f"Node {name} marked as unhealthy: {e}")
    
    def _check_circuit_breaker(self, node_name: str) -> bool:
        """Check if circuit breaker allows requests to node."""
        cb = self._circuit_breakers.get(node_name)
        if not cb:
            return True
        
        if cb["state"] == "open":
            if time.time() - cb["last_failure"] > cb["timeout"]:
                cb["state"] = "half_open"
                logger.info(f"Circuit breaker half-open for node {node_name}")
                return True
            return False
        
        return True
    
    def get_node(self, role: DatabaseRole = None, tenant_id: str = None,
                 strategy: RoutingStrategy = None) -> Optional[str]:
        """
        Get appropriate database node based on role, tenant, and strategy.
        
        Args:
            role: Required node role
            tenant_id: For tenant-aware routing
            strategy: Routing strategy for replicas
        
        Returns:
            Node name or None if no healthy node available
        """
        strategy = strategy or RoutingStrategy(settings.DB_ROUTING_STRATEGY)
        
        # Filter nodes by role and health
        eligible_nodes = []
        for name, node in self.nodes.items():
            if role and node.role != role.value:
                continue
            if not node.is_active:
                continue
            if not self._check_circuit_breaker(name):
                continue
            if not self.health_status.get(name, NodeHealth(name)).is_healthy:
                continue
            
            eligible_nodes.append(name)
        
        if not eligible_nodes:
            # Fallback to primary if no eligible nodes
            if role != DatabaseRole.PRIMARY and "primary" in self.nodes:
                logger.warning(f"No eligible {role.value} nodes, falling back to primary")
                return "primary"
            return None
        
        # Apply routing strategy
        if strategy == RoutingStrategy.ROUND_ROBIN:
            with self._round_robin_lock:
                idx = self._round_robin_counter % len(eligible_nodes)
                self._round_robin_counter += 1
                return eligible_nodes[idx]
        
        elif strategy == RoutingStrategy.WEIGHTED:
            weights = [self.nodes[n].weight for n in eligible_nodes]
            total = sum(weights)
            r = random.uniform(0, total)
            cumsum = 0
            for name, weight in zip(eligible_nodes, weights):
                cumsum += weight
                if r <= cumsum:
                    return name
            return eligible_nodes[-1]
        
        elif strategy == RoutingStrategy.LATENCY_BASED:
            # Select node with lowest latency
            latencies = [(n, self.health_status[n].latency_ms) for n in eligible_nodes]
            latencies.sort(key=lambda x: x[1])
            return latencies[0][0]
        
        else:
            return eligible_nodes[0]
    
    def get_shard_node(self, tenant_id: str) -> str:
        """Get the shard node for a specific tenant."""
        shard_num = settings.get_shard_for_tenant(tenant_id)
        shard_name = f"shard_{shard_num}"
        
        if shard_name in self.nodes and self.nodes[shard_name].is_active:
            return shard_name
        
        # Fallback to primary if shard unavailable
        return "primary"
    
    def get_session(self, node_name: str) -> Session:
        """Get database session for specific node."""
        if node_name not in self.session_makers:
            raise ValueError(f"Unknown database node: {node_name}")
        
        return self.session_makers[node_name]()
    
    @contextmanager
    def routed_session(
        self,
        operation: str = "read",  # read, write, analytics
        tenant_id: str = None,
        prefer_replica: bool = True,
        force_node: str = None
    ):
        """
        Context manager for getting appropriately routed database session.
        
        Args:
            operation: Type of operation (read, write, analytics)
            tenant_id: Tenant ID for routing decisions
            prefer_replica: Whether to use read replicas for reads
            force_node: Force specific node (for testing/emergencies)
        
        Yields:
            SQLAlchemy Session
        
        Example:
            with db_router.routed_session("read", tenant_id="tenant_123") as session:
                result = session.query(Product).all()
        """
        session = None
        node_name = None
        retry_count = 0
        max_retries = settings.FAILOVER_RETRY_ATTEMPTS
        
        try:
            while retry_count < max_retries:
                try:
                    # Determine target node
                    if force_node:
                        node_name = force_node
                    elif operation == "write":
                        node_name = self.get_node(DatabaseRole.PRIMARY)
                    elif operation == "analytics":
                        node_name = self.get_node(DatabaseRole.ANALYTICS)
                        if not node_name:
                            node_name = self.get_node(DatabaseRole.REPLICA)
                    elif operation == "read" and prefer_replica and settings.READ_REPLICA_ENABLED:
                        node_name = self.get_node(DatabaseRole.REPLICA)
                        if not node_name:
                            node_name = self.get_node(DatabaseRole.PRIMARY)
                    else:
                        node_name = self.get_node(DatabaseRole.PRIMARY)
                    
                    if not node_name:
                        raise OperationalError("No healthy database nodes available")
                    
                    # Set tenant context if provided
                    session = self.get_session(node_name)
                    if tenant_id:
                        session.execute(text("SELECT core.set_tenant_context(:tenant_id)"), {"tenant_id": tenant_id})
                    
                    yield session
                    
                    # Success - commit if write operation
                    if operation == "write":
                        session.commit()
                    
                    return
                    
                except (OperationalError, DisconnectionError) as e:
                    retry_count += 1
                    logger.warning(f"Database error on node {node_name} (attempt {retry_count}/{max_retries}): {e}")
                    
                    if session:
                        session.rollback()
                        session.close()
                        session = None
                    
                    # Mark node as potentially unhealthy
                    if node_name and retry_count < max_retries:
                        health = self.health_status.get(node_name)
                        if health:
                            health.consecutive_failures += 1
                    
                    if retry_count >= max_retries:
                        raise
                    
                    time.sleep(settings.FAILOVER_RETRY_DELAY * retry_count)
                    
                except Exception:
                    if session:
                        session.rollback()
                        session.close()
                        session = None
                    raise
        finally:
            if session:
                session.close()

    def get_cluster_health(self) -> Dict[str, Any]:
        """Get comprehensive cluster health status."""
        return {
            "nodes": {
                name: {
                    "healthy": health.is_healthy,
                    "latency_ms": health.latency_ms,
                    "consecutive_failures": health.consecutive_failures,
                    "total_requests": health.total_requests,
                    "failed_requests": health.failed_requests,
                    "circuit_breaker": self._circuit_breakers.get(name, {}).get("state")
                }
                for name, health in self.health_status.items()
            },
            "routing_strategy": settings.DB_ROUTING_STRATEGY,
            "failover_enabled": settings.FAILOVER_ENABLED,
            "timestamp": time.time()
        }
    
    def shutdown(self):
        """Gracefully shutdown the cluster manager."""
        self._shutdown = True
        if self._health_check_thread:
            self._health_check_thread.join(timeout=5)
        
        for name, engine in self.engines.items():
            engine.dispose()
            logger.info(f"Disposed engine for node: {name}")


# Global cluster manager instance
cluster_manager = DatabaseClusterManager()


def get_routed_session(operation: str = "read", tenant_id: str = None, **kwargs):
    """
    FastAPI dependency for routed database sessions.
    
    Usage:
        @app.get("/products")
        def get_products(db: Session = Depends(get_routed_session("read"))):
            return db.query(Product).all()
    """
    with cluster_manager.routed_session(operation, tenant_id, **kwargs) as session:
        yield session


class TenantAwareRouter:
    """
    Helper class for tenant-aware database operations.
    """
    
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
    
    @contextmanager
    def read(self, prefer_replica: bool = True):
        """Get read-optimized session for tenant."""
        with cluster_manager.routed_session(
            operation="read",
            tenant_id=self.tenant_id,
            prefer_replica=prefer_replica
        ) as session:
            yield session
    
    @contextmanager
    def write(self):
        """Get write session for tenant."""
        with cluster_manager.routed_session(
            operation="write",
            tenant_id=self.tenant_id
        ) as session:
            yield session
    
    @contextmanager
    def analytics(self):
        """Get analytics-optimized session for tenant."""
        with cluster_manager.routed_session(
            operation="analytics",
            tenant_id=self.tenant_id
        ) as session:
            yield session


def with_tenant_routing(tenant_id: str):
    """Factory function to create tenant router."""
    return TenantAwareRouter(tenant_id)
