"""
Enterprise Cache Layer Integration
=================================
Multi-tier caching with Redis/cluster support.

Features:
- Multi-tier caching (L1: local, L2: Redis, L3: database)
- Cache invalidation strategies
- Distributed cache coherence
- Tenant-aware caching
"""

import logging
import pickle
import hashlib
import json
from functools import wraps
from typing import Any, Optional, Dict, List, Callable, Union
from datetime import datetime, timedelta

import redis
from redis.sentinel import Sentinel
from redis.cluster import RedisCluster

from app.core.config_enterprise import settings
from app.db.enterprise_router import cluster_manager

logger = logging.getLogger(__name__)


class CacheStrategy:
    """Cache strategies."""
    TTL_SHORT = 60        # 1 minute
    TTL_MEDIUM = 300    # 5 minutes
    TTL_LONG = 3600     # 1 hour
    TTL_EXTENDED = 86400  # 24 hours


class EnterpriseCacheManager:
    """
    Enterprise multi-tier cache manager.
    
    Architecture:
    - L1: In-memory (per-process, fastest)
    - L2: Redis (distributed, shared)
    - L3: Database (persistent)
    
    Features:
    - Automatic tier fallback
    - Tenant-aware key isolation
    - Cache warming
    - Distributed invalidation
    """
    
    def __init__(self):
        self.l1_cache: Dict[str, Any] = {}  # Local in-memory
        self.l1_timestamps: Dict[str, datetime] = {}
        self.redis_client: Optional[redis.Redis] = None
        self._init_redis()
    
    def _init_redis(self):
        """Initialize Redis connection."""
        if not settings.REDIS_URL:
            return
        
        try:
            # Check if cluster mode
            if settings.REDIS_CLUSTER_URLS:
                startup_nodes = [
                    {"host": url.split(":")[0], "port": int(url.split(":")[1])}
                    for url in settings.REDIS_CLUSTER_URLS.split(",")
                ]
                self.redis_client = RedisCluster(
                    startup_nodes=startup_nodes,
                    decode_responses=True,
                    skip_full_coverage_check=True
                )
            else:
                self.redis_client = redis.from_url(
                    settings.REDIS_URL,
                    decode_responses=True
                )
            
            logger.info("Redis cache initialized")
        except Exception as e:
            logger.warning(f"Redis initialization failed: {e}")
    
    def _make_key(self, key: str, tenant_id: Optional[str] = None) -> str:
        """Create tenant-aware cache key."""
        if tenant_id:
            return f"tenant:{tenant_id}:{key}"
        return f"global:{key}"
    
    def get(
        self,
        key: str,
        tenant_id: Optional[str] = None,
        tier: str = "auto"  # auto, l1, l2, l3
    ) -> Optional[Any]:
        """
        Get value from cache.
        
        Tries L1 -> L2 -> None
        """
        cache_key = self._make_key(key, tenant_id)
        
        # Try L1 (local)
        if tier in ("auto", "l1"):
            if cache_key in self.l1_cache:
                # Check TTL
                timestamp = self.l1_timestamps.get(cache_key)
                if timestamp and datetime.now() - timestamp < timedelta(minutes=5):
                    return self.l1_cache[cache_key]
                else:
                    # Expired
                    del self.l1_cache[cache_key]
                    del self.l1_timestamps[cache_key]
        
        # Try L2 (Redis)
        if tier in ("auto", "l2") and self.redis_client:
            try:
                value = self.redis_client.get(cache_key)
                if value:
                    # Promote to L1
                    self._set_l1(cache_key, value)
                    return pickle.loads(value.encode()) if isinstance(value, str) else value
            except Exception as e:
                logger.warning(f"Redis get failed: {e}")
        
        return None
    
    def set(
        self,
        key: str,
        value: Any,
        tenant_id: Optional[str] = None,
        ttl: int = CacheStrategy.TTL_MEDIUM,
        tier: str = "all"  # all, l1, l2
    ) -> bool:
        """
        Set value in cache.
        
        Args:
            key: Cache key
            value: Value to cache
            tenant_id: Tenant isolation
            ttl: Time-to-live in seconds
            tier: Which cache tiers to populate
        """
        cache_key = self._make_key(key, tenant_id)
        
        try:
            # Set L1 (local)
            if tier in ("all", "l1"):
                self._set_l1(cache_key, value)
            
            # Set L2 (Redis)
            if tier in ("all", "l2") and self.redis_client:
                serialized = pickle.dumps(value)
                self.redis_client.setex(cache_key, ttl, serialized)
            
            return True
        except Exception as e:
            logger.error(f"Cache set failed: {e}")
            return False
    
    def _set_l1(self, key: str, value: Any):
        """Set value in L1 cache with size limit."""
        # Simple size management
        if len(self.l1_cache) > 10000:
            # Remove oldest entries
            oldest = sorted(self.l1_timestamps.items(), key=lambda x: x[1])[:1000]
            for k, _ in oldest:
                self.l1_cache.pop(k, None)
                self.l1_timestamps.pop(k, None)
        
        self.l1_cache[key] = value
        self.l1_timestamps[key] = datetime.now()
    
    def delete(
        self,
        key: str,
        tenant_id: Optional[str] = None,
        pattern: bool = False
    ) -> int:
        """
        Delete from cache.
        
        Args:
            key: Key or pattern to delete
            tenant_id: Tenant scope
            pattern: If True, treat key as pattern (Redis only)
        """
        cache_key = self._make_key(key, tenant_id)
        deleted = 0
        
        # Delete from L1
        if pattern:
            # Pattern matching for L1
            keys_to_delete = [k for k in self.l1_cache.keys() if cache_key in k]
            for k in keys_to_delete:
                del self.l1_cache[k]
                del self.l1_timestamps[k]
                deleted += 1
        else:
            if cache_key in self.l1_cache:
                del self.l1_cache[cache_key]
                del self.l1_timestamps[cache_key]
                deleted += 1
        
        # Delete from L2 (Redis)
        if self.redis_client:
            try:
                if pattern:
                    # Use SCAN + DELETE for patterns
                    for key_match in self.redis_client.scan_iter(match=cache_key + "*"):
                        self.redis_client.delete(key_match)
                        deleted += 1
                else:
                    self.redis_client.delete(cache_key)
                    deleted += 1
            except Exception as e:
                logger.warning(f"Redis delete failed: {e}")
        
        return deleted
    
    def invalidate_tenant(self, tenant_id: str) -> int:
        """Invalidate all cached data for a tenant."""
        pattern = f"tenant:{tenant_id}:*"
        
        # L1 invalidation
        keys_to_delete = [k for k in self.l1_cache.keys() if pattern.replace("*", "") in k]
        for k in keys_to_delete:
            self.l1_cache.pop(k, None)
            self.l1_timestamps.pop(k, None)
        
        # L2 invalidation
        if self.redis_client:
            try:
                for key in self.redis_client.scan_iter(match=pattern):
                    self.redis_client.delete(key)
            except Exception as e:
                logger.warning(f"Redis tenant invalidation failed: {e}")
        
        logger.info(f"Invalidated cache for tenant {tenant_id}")
        return len(keys_to_delete)
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        stats = {
            "l1_size": len(self.l1_cache),
            "redis_connected": self.redis_client is not None
        }
        
        if self.redis_client:
            try:
                info = self.redis_client.info()
                stats["redis_used_memory"] = info.get("used_memory_human", "N/A")
                stats["redis_key_count"] = self.redis_client.dbsize()
            except Exception as e:
                stats["redis_error"] = str(e)
        
        return stats
    
    def warm_cache(
        self,
        key: str,
        data_loader: Callable[[], Any],
        tenant_id: Optional[str] = None,
        ttl: int = CacheStrategy.TTL_LONG
    ) -> Any:
        """
        Cache warming - load and cache if not exists.
        
        Returns cached or freshly loaded data.
        """
        # Try cache first
        cached = self.get(key, tenant_id)
        if cached is not None:
            return cached
        
        # Load from source
        try:
            data = data_loader()
            self.set(key, data, tenant_id, ttl)
            return data
        except Exception as e:
            logger.error(f"Cache warming failed: {e}")
            raise


def cached(
    ttl: int = CacheStrategy.TTL_MEDIUM,
    key_prefix: str = "",
    tenant_aware: bool = True
):
    """
    Decorator for caching function results.
    
    Args:
        ttl: Cache TTL in seconds
        key_prefix: Prefix for cache key
        tenant_aware: Include tenant_id in cache key
    
    Example:
        @cached(ttl=300, key_prefix="products")
        def get_products(tenant_id: str):
            return db.query(Product).all()
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key from function name and arguments
            cache_key = f"{key_prefix}:{func.__name__}"
            
            # Extract tenant_id if tenant_aware
            tenant_id = None
            if tenant_aware and args:
                # Assume first positional arg is tenant_id if string
                if isinstance(args[0], str) and len(args[0]) == 36:  # UUID length
                    tenant_id = args[0]
                    cache_key += f":{tenant_id}"
            
            # Add args hash
            args_hash = hashlib.md5(
                str(args[1:] if tenant_id else args).encode()
            ).hexdigest()[:8]
            cache_key += f":{args_hash}"
            
            # Try cache
            cached_value = cache_manager.get(cache_key, tenant_id)
            if cached_value is not None:
                return cached_value
            
            # Execute function
            result = func(*args, **kwargs)
            
            # Cache result
            cache_manager.set(cache_key, result, tenant_id, ttl)
            
            return result
        
        return wrapper
    return decorator


def cache_invalidate(
    key_pattern: str,
    tenant_id: Optional[str] = None
) -> int:
    """Invalidate cache entries matching pattern."""
    return cache_manager.delete(key_pattern, tenant_id, pattern=True)


# Global cache manager instance
cache_manager = EnterpriseCacheManager()


# Convenience functions
def get_cached(key: str, tenant_id: Optional[str] = None) -> Optional[Any]:
    """Get from cache."""
    return cache_manager.get(key, tenant_id)


def set_cached(
    key: str,
    value: Any,
    tenant_id: Optional[str] = None,
    ttl: int = CacheStrategy.TTL_MEDIUM
) -> bool:
    """Set in cache."""
    return cache_manager.set(key, value, tenant_id, ttl)


def invalidate_tenant_cache(tenant_id: str) -> int:
    """Invalidate all cache for tenant."""
    return cache_manager.invalidate_tenant(tenant_id)
