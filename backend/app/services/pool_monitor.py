"""
Enterprise Connection Pool Monitor
=================================
Real-time connection pool monitoring and optimization.

Features:
- Pool utilization tracking
- Connection leak detection
- Automatic pool sizing
- Performance metrics
"""

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any
from collections import deque

from sqlalchemy import event
from sqlalchemy.pool import Pool

from app.db.enterprise_router import cluster_manager
from app.core.config_enterprise import settings

logger = logging.getLogger(__name__)


@dataclass
class PoolMetrics:
    """Connection pool metrics snapshot."""
    node_name: str
    timestamp: datetime = field(default_factory=datetime.now)
    pool_size: int = 0
    checked_in: int = 0
    checked_out: int = 0
    overflow: int = 0
    utilization_percent: float = 0.0
    wait_time_ms: float = 0.0
    checkout_count: int = 0
    checkin_count: int = 0
    invalidate_count: int = 0


class ConnectionPoolMonitor:
    """
    Monitors connection pool health across all database nodes.
    
    Features:
    - Real-time pool metrics
    - Connection leak detection
    - Automatic pool adjustment recommendations
    - Performance bottleneck identification
    """
    
    def __init__(self, collection_interval: int = 30):
        self.collection_interval = collection_interval
        self.metrics_history: Dict[str, deque] = {}
        self._monitoring = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        
        # Statistics
        self.total_checkouts: Dict[str, int] = {}
        self.total_wait_time: Dict[str, float] = {}
        
        self._setup_event_listeners()
    
    def _setup_event_listeners(self):
        """Setup SQLAlchemy pool event listeners."""
        for node_name, engine in cluster_manager.engines.items():
            pool = engine.pool
            
            # Track connection events
            @event.listens_for(pool, "checkout")
            def on_checkout(dbapi_conn, connection_record, connection_proxy):
                with self._lock:
                    self.total_checkouts[node_name] = self.total_checkouts.get(node_name, 0) + 1
            
            @event.listens_for(pool, "checkin")
            def on_checkin(dbapi_conn, connection_record):
                pass  # Could track checkin timing
            
            # Initialize history
            self.metrics_history[node_name] = deque(maxlen=1000)
    
    def start_monitoring(self):
        """Start background monitoring thread."""
        if self._monitoring:
            return
        
        self._monitoring = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True,
            name="pool-monitor"
        )
        self._monitor_thread.start()
        logger.info("Connection pool monitoring started")
    
    def stop_monitoring(self):
        """Stop background monitoring."""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5)
        logger.info("Connection pool monitoring stopped")
    
    def _monitor_loop(self):
        """Background monitoring loop."""
        while self._monitoring:
            self._collect_metrics()
            time.sleep(self.collection_interval)
    
    def _collect_metrics(self):
        """Collect metrics from all pools."""
        for node_name, engine in cluster_manager.engines.items():
            try:
                pool = engine.pool
                
                # Get pool status
                size = getattr(pool, 'size', 0)
                checked_in = getattr(pool, 'checked_in', 0)
                checked_out = getattr(pool, 'checked_out', 0)
                overflow = getattr(pool, 'overflow', 0)
                
                # Calculate utilization
                total_connections = size + overflow
                utilization = (checked_out / total_connections * 100) if total_connections > 0 else 0
                
                metrics = PoolMetrics(
                    node_name=node_name,
                    pool_size=size,
                    checked_in=checked_in,
                    checked_out=checked_out,
                    overflow=overflow,
                    utilization_percent=round(utilization, 2),
                    checkout_count=self.total_checkouts.get(node_name, 0)
                )
                
                with self._lock:
                    self.metrics_history[node_name].append(metrics)
                
                # Alert on high utilization
                if utilization > 90:
                    logger.warning(
                        f"High pool utilization on {node_name}: {utilization:.1f}%"
                    )
                
                # Alert on overflow
                if overflow > 0:
                    logger.info(
                        f"Pool overflow on {node_name}: {overflow} connections"
                    )
                
            except Exception as e:
                logger.error(f"Failed to collect metrics for {node_name}: {e}")
    
    def get_current_metrics(self) -> Dict[str, PoolMetrics]:
        """Get current metrics for all pools."""
        metrics = {}
        
        for node_name, history in self.metrics_history.items():
            if history:
                metrics[node_name] = history[-1]
        
        return metrics
    
    def get_metrics_history(
        self,
        node_name: str,
        last_n: int = 100
    ) -> List[PoolMetrics]:
        """Get historical metrics for a node."""
        with self._lock:
            history = self.metrics_history.get(node_name, deque())
            return list(history)[-last_n:]
    
    def get_pool_statistics(self, node_name: str) -> Dict[str, Any]:
        """Get statistical analysis of pool usage."""
        history = self.get_metrics_history(node_name, last_n=1000)
        
        if not history:
            return {"error": "No data available"}
        
        utilizations = [m.utilization_percent for m in history]
        
        return {
            "node": node_name,
            "samples": len(utilizations),
            "avg_utilization": round(sum(utilizations) / len(utilizations), 2),
            "max_utilization": max(utilizations),
            "min_utilization": min(utilizations),
            "p95_utilization": self._percentile(utilizations, 95),
            "p99_utilization": self._percentile(utilizations, 99),
            "overflow_events": sum(1 for m in history if m.overflow > 0),
            "recommendation": self._get_sizing_recommendation(node_name, history)
        }
    
    def _percentile(self, data: List[float], percentile: float) -> float:
        """Calculate percentile value."""
        if not data:
            return 0.0
        sorted_data = sorted(data)
        index = int(len(sorted_data) * (percentile / 100))
        return sorted_data[min(index, len(sorted_data) - 1)]
    
    def _get_sizing_recommendation(
        self,
        node_name: str,
        history: List[PoolMetrics]
    ) -> str:
        """Generate pool sizing recommendation."""
        if not history:
            return "No data available"
        
        recent = history[-100:]  # Last 100 samples
        avg_util = sum(m.utilization_percent for m in recent) / len(recent)
        overflow_events = sum(1 for m in recent if m.overflow > 0)
        
        if overflow_events > 10:
            return "INCREASE_POOL_SIZE - Frequent overflow detected"
        
        if avg_util < 20:
            return "DECREASE_POOL_SIZE - Low utilization"
        
        if avg_util > 80:
            return "MONITOR_CLOSELY - High utilization, consider increase"
        
        return "OPTIMAL - Current sizing is appropriate"
    
    def detect_connection_leaks(self, threshold_minutes: int = 30) -> List[Dict]:
        """
        Detect potential connection leaks.
        
        Connections checked out for longer than threshold.
        """
        # This would require tracking checkout timestamps
        # Simplified implementation
        leaks = []
        
        for node_name, engine in cluster_manager.engines.items():
            pool = engine.pool
            # In real implementation, track individual connections
            # For now, just flag high utilization
            
            metrics = self.get_current_metrics().get(node_name)
            if metrics and metrics.utilization_percent > 95:
                leaks.append({
                    "node": node_name,
                    "suspected_leaks": metrics.checked_out,
                    "recommendation": "Investigate long-running queries"
                })
        
        return leaks
    
    def get_cluster_summary(self) -> Dict[str, Any]:
        """Get cluster-wide pool summary."""
        all_metrics = self.get_current_metrics()
        
        if not all_metrics:
            return {"status": "no_data"}
        
        total_size = sum(m.pool_size for m in all_metrics.values())
        total_checked_out = sum(m.checked_out for m in all_metrics.values())
        total_overflow = sum(m.overflow for m in all_metrics.values())
        
        avg_utilization = sum(m.utilization_percent for m in all_metrics.values()) / len(all_metrics)
        
        return {
            "total_pools": len(all_metrics),
            "total_connections": total_size + total_overflow,
            "active_connections": total_checked_out,
            "available_connections": total_size - total_checked_out,
            "overflow_connections": total_overflow,
            "avg_utilization": round(avg_utilization, 2),
            "nodes": {
                name: {
                    "utilization": m.utilization_percent,
                    "size": m.pool_size,
                    "overflow": m.overflow
                }
                for name, m in all_metrics.items()
            },
            "alerts": [
                f"{name} high utilization" 
                for name, m in all_metrics.items() 
                if m.utilization_percent > 90
            ]
        }
    
    def export_metrics(self, format: str = "json") -> str:
        """Export metrics for external monitoring systems."""
        data = self.get_cluster_summary()
        
        if format == "json":
            return json.dumps(data, indent=2, default=str)
        
        elif format == "prometheus":
            # Prometheus exposition format
            lines = []
            for node, metrics in data.get("nodes", {}).items():
                lines.append(f'pool_utilization{{node="{node}"}} {metrics["utilization"]}')
                lines.append(f'pool_size{{node="{node}"}} {metrics["size"]}')
                lines.append(f'pool_overflow{{node="{node}"}} {metrics["overflow"]}')
            return "\n".join(lines)
        
        return ""


# Global monitor instance
pool_monitor = ConnectionPoolMonitor()


def start_pool_monitoring():
    """Start monitoring connection pools."""
    pool_monitor.start_monitoring()


def stop_pool_monitoring():
    """Stop monitoring connection pools."""
    pool_monitor.stop_monitoring()


def get_pool_metrics() -> Dict[str, Any]:
    """Get current pool metrics."""
    return pool_monitor.get_cluster_summary()


def get_pool_recommendations() -> Dict[str, str]:
    """Get pool sizing recommendations."""
    recommendations = {}
    
    for node_name in cluster_manager.nodes.keys():
        stats = pool_monitor.get_pool_statistics(node_name)
        recommendations[node_name] = stats.get("recommendation", "Unknown")
    
    return recommendations


# Integration with health check
def pool_health_check() -> Dict[str, Any]:
    """Health check for connection pools."""
    metrics = pool_monitor.get_current_metrics()
    
    healthy = all(m.utilization_percent < 95 for m in metrics.values())
    
    return {
        "status": "healthy" if healthy else "degraded",
        "pools": len(metrics),
        "details": {
            name: {
                "utilization": m.utilization_percent,
                "available": m.pool_size - m.checked_out
            }
            for name, m in metrics.items()
        }
    }
