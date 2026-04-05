"""
Enterprise Query Performance Monitor
===================================
Advanced query analysis and optimization tools.

Features:
- Slow query detection and logging
- Query plan analysis
- Index recommendations
- Performance metrics collection
- Automated query optimization suggestions
"""

import logging
import time
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from contextlib import contextmanager
from functools import wraps

from sqlalchemy import event, text
from sqlalchemy.engine import Engine

from app.db.enterprise_router import cluster_manager

logger = logging.getLogger(__name__)


@dataclass
class QueryMetrics:
    """Metrics for a single query execution."""
    query_hash: str
    query_text: str
    duration_ms: float
    node_name: str
    timestamp: datetime = field(default_factory=datetime.now)
    rows_affected: int = 0
    execution_plan: Optional[Dict] = None
    is_slow: bool = False
    

class QueryPerformanceMonitor:
    """
    Enterprise query performance monitoring system.
    
    Features:
    - Automatic slow query detection
    - Query plan analysis
    - Performance metrics aggregation
    - Index recommendations
    """
    
    def __init__(self, slow_query_threshold_ms: int = 1000):
        self.slow_query_threshold_ms = slow_query_threshold_ms
        self.query_stats: Dict[str, Dict] = {}
        self._setup_event_listeners()
    
    def _setup_event_listeners(self):
        """Setup SQLAlchemy event listeners for all engines."""
        for node_name, engine in cluster_manager.engines.items():
            self._attach_listeners(engine, node_name)
    
    def _attach_listeners(self, engine: Engine, node_name: str):
        """Attach query timing listeners to engine."""
        
        @event.listens_for(engine, "before_cursor_execute")
        def before_execute(conn, cursor, statement, parameters, context, executemany):
            context._query_start_time = time.time()
            context._query_node = node_name
        
        @event.listens_for(engine, "after_cursor_execute")
        def after_execute(conn, cursor, statement, parameters, context, executemany):
            duration = (time.time() - context._query_start_time) * 1000
            
            # Calculate query hash for deduplication
            query_hash = hashlib.md5(statement.encode()).hexdigest()[:16]
            
            # Check if slow query
            is_slow = duration > self.slow_query_threshold_ms
            
            if is_slow:
                logger.warning(
                    f"Slow query detected [{duration:.2f}ms] on {node_name}: {statement[:200]}"
                )
            
            # Record metrics
            self._record_query(
                query_hash=query_hash,
                query_text=statement,
                duration_ms=duration,
                node_name=node_name,
                is_slow=is_slow,
                rows_affected=getattr(cursor, 'rowcount', 0)
            )
    
    def _record_query(self, **kwargs):
        """Record query execution metrics."""
        query_hash = kwargs['query_hash']
        
        if query_hash not in self.query_stats:
            self.query_stats[query_hash] = {
                'count': 0,
                'total_duration_ms': 0,
                'avg_duration_ms': 0,
                'max_duration_ms': 0,
                'slow_count': 0,
                'query_text': kwargs['query_text'][:500],
                'last_seen': None
            }
        
        stats = self.query_stats[query_hash]
        stats['count'] += 1
        stats['total_duration_ms'] += kwargs['duration_ms']
        stats['avg_duration_ms'] = stats['total_duration_ms'] / stats['count']
        stats['max_duration_ms'] = max(stats['max_duration_ms'], kwargs['duration_ms'])
        stats['last_seen'] = datetime.now().isoformat()
        
        if kwargs.get('is_slow'):
            stats['slow_count'] += 1
    
    def get_slow_queries(
        self,
        min_duration_ms: int = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get list of slow queries.
        
        Args:
            min_duration_ms: Minimum duration to include
            limit: Maximum results to return
        """
        if min_duration_ms is None:
            min_duration_ms = self.slow_query_threshold_ms
        
        slow_queries = [
            {
                'query_hash': k,
                'query_text': v['query_text'],
                'avg_duration_ms': v['avg_duration_ms'],
                'max_duration_ms': v['max_duration_ms'],
                'execution_count': v['count'],
                'slow_count': v['slow_count']
            }
            for k, v in self.query_stats.items()
            if v['max_duration_ms'] >= min_duration_ms
        ]
        
        # Sort by max duration
        slow_queries.sort(key=lambda x: x['max_duration_ms'], reverse=True)
        
        return slow_queries[:limit]
    
    def analyze_query(self, query_text: str, node_name: str = "primary") -> Dict[str, Any]:
        """
        Analyze query execution plan.
        
        Returns:
            Execution plan with recommendations
        """
        try:
            engine = cluster_manager.engines.get(node_name)
            if not engine:
                return {"error": f"Node {node_name} not found"}
            
            with engine.connect() as conn:
                # Get execution plan
                result = conn.execute(text(f"EXPLAIN (FORMAT JSON) {query_text}"))
                plan = result.scalar()
                
                # Parse plan for recommendations
                recommendations = self._analyze_plan(plan)
                
                return {
                    "query": query_text[:200],
                    "execution_plan": plan,
                    "recommendations": recommendations,
                    "estimated_cost": self._extract_cost(plan)
                }
                
        except Exception as e:
            logger.error(f"Query analysis failed: {e}")
            return {"error": str(e)}
    
    def _analyze_plan(self, plan: Dict) -> List[str]:
        """Analyze execution plan for optimization opportunities."""
        recommendations = []
        
        plan_str = json.dumps(plan).lower()
        
        # Check for sequential scans on large tables
        if "seq scan" in plan_str:
            recommendations.append("Consider adding index to avoid sequential scan")
        
        # Check for nested loops
        if "nested loop" in plan_str:
            recommendations.append("Nested loop detected - consider query restructuring for large datasets")
        
        # Check for high cost
        if self._extract_cost(plan) > 10000:
            recommendations.append("High query cost - consider optimization")
        
        return recommendations
    
    def _extract_cost(self, plan: Dict) -> float:
        """Extract total cost from execution plan."""
        try:
            if isinstance(plan, list) and len(plan) > 0:
                plan = plan[0]
            return plan.get('Plan', {}).get('Total Cost', 0)
        except:
            return 0
    
    def get_index_recommendations(self, node_name: str = "primary") -> List[Dict]:
        """
        Get index recommendations based on query patterns.
        
        Analyzes pg_stat_statements for missing indexes.
        """
        recommendations = []
        
        try:
            engine = cluster_manager.engines.get(node_name)
            if not engine:
                return []
            
            with engine.connect() as conn:
                # Check for frequently accessed columns without indexes
                result = conn.execute(text("""
                    SELECT 
                        schemaname,
                        tablename,
                        attname as column_name,
                        n_tup_read,
                        n_tup_fetch
                    FROM pg_stats
                    WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
                    AND n_tup_read > 10000
                    ORDER BY n_tup_read DESC
                    LIMIT 20
                """))
                
                for row in result.fetchall():
                    recommendations.append({
                        'schema': row[0],
                        'table': row[1],
                        'column': row[2],
                        'reads': row[3],
                        'suggestion': f"Consider index on {row[0]}.{row[1]}({row[2]})"
                    })
                    
        except Exception as e:
            logger.error(f"Index analysis failed: {e}")
        
        return recommendations
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get overall performance summary."""
        if not self.query_stats:
            return {"status": "no_data"}
        
        total_queries = sum(s['count'] for s in self.query_stats.values())
        total_slow = sum(s['slow_count'] for s in self.query_stats.values())
        avg_duration = sum(s['total_duration_ms'] for s in self.query_stats.values()) / total_queries if total_queries > 0 else 0
        
        # Top 5 slowest queries
        slowest = sorted(
            self.query_stats.items(),
            key=lambda x: x[1]['max_duration_ms'],
            reverse=True
        )[:5]
        
        return {
            "total_queries_recorded": total_queries,
            "slow_query_count": total_slow,
            "slow_query_percentage": (total_slow / total_queries * 100) if total_queries > 0 else 0,
            "average_query_duration_ms": avg_duration,
            "top_slowest_queries": [
                {
                    "query_hash": k,
                    "query_text": v['query_text'][:100],
                    "max_duration_ms": v['max_duration_ms'],
                    "count": v['count']
                }
                for k, v in slowest
            ]
        }


def timed_query(func: Callable) -> Callable:
    """Decorator to time and log query execution."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.time()
        try:
            result = func(*args, **kwargs)
            duration = (time.time() - start) * 1000
            
            if duration > 1000:  # Log slow queries
                logger.warning(f"Slow function {func.__name__}: {duration:.2f}ms")
            
            return result
        except Exception as e:
            logger.error(f"Query failed in {func.__name__}: {e}")
            raise
    
    return wrapper


# Global monitor instance
query_monitor = QueryPerformanceMonitor(slow_query_threshold_ms=1000)


def get_query_performance_report() -> Dict[str, Any]:
    """Generate comprehensive performance report."""
    return {
        "summary": query_monitor.get_performance_summary(),
        "slow_queries": query_monitor.get_slow_queries(),
        "index_recommendations": query_monitor.get_index_recommendations()
    }
