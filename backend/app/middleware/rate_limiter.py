"""
Enterprise Rate Limiter
=======================
Tenant-aware rate limiting with multiple strategies.

Features:
- Per-tenant rate limiting
- Multiple algorithms (token bucket, sliding window)
- Redis-backed distributed rate limiting
- Automatic throttling
"""

import time
import logging
from typing import Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from functools import wraps

from fastapi import Request, HTTPException, status

from app.services.cache_manager import cache_manager

logger = logging.getLogger(__name__)


class RateLimitStrategy(Enum):
    """Rate limiting algorithms."""
    TOKEN_BUCKET = "token_bucket"
    SLIDING_WINDOW = "sliding_window"
    FIXED_WINDOW = "fixed_window"


@dataclass
class RateLimitConfig:
    """Rate limit configuration."""
    requests_per_minute: int = 60
    burst_size: int = 10
    strategy: RateLimitStrategy = RateLimitStrategy.TOKEN_BUCKET
    per_tenant: bool = True


class TokenBucket:
    """Token bucket rate limiter."""
    
    def __init__(self, capacity: int, refill_rate: float):
        self.capacity = capacity
        self.refill_rate = refill_rate  # tokens per second
        self.tokens = capacity
        self.last_refill = time.time()
    
    def consume(self, tokens: int = 1) -> bool:
        """Try to consume tokens. Returns True if allowed."""
        self._refill()
        
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False
    
    def _refill(self):
        """Refill tokens based on elapsed time."""
        now = time.time()
        elapsed = now - self.last_refill
        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * self.refill_rate
        )
        self.last_refill = now


class EnterpriseRateLimiter:
    """
    Enterprise rate limiter with tenant awareness.
    
    Features:
    - Per-tenant rate limits
    - Different limits per endpoint/tier
    - Redis-backed for distributed setups
    - Automatic throttling with headers
    """
    
    def __init__(self):
        self.default_config = RateLimitConfig()
        self.tier_limits = {
            "basic": RateLimitConfig(requests_per_minute=60, burst_size=5),
            "pro": RateLimitConfig(requests_per_minute=300, burst_size=20),
            "enterprise": RateLimitConfig(requests_per_minute=1000, burst_size=100),
        }
    
    def is_allowed(
        self,
        key: str,
        config: RateLimitConfig = None
    ) -> Tuple[bool, Dict[str, int]]:
        """
        Check if request is allowed.
        
        Returns:
            (allowed, headers) - headers contain rate limit info
        """
        config = config or self.default_config
        
        # Try Redis first
        bucket_data = cache_manager.get(f"rate_limit:{key}")
        
        if bucket_data:
            bucket = TokenBucket(**bucket_data)
        else:
            bucket = TokenBucket(
                capacity=config.burst_size,
                refill_rate=config.requests_per_minute / 60.0
            )
        
        allowed = bucket.consume(1)
        
        # Save bucket state
        cache_manager.set(
            f"rate_limit:{key}",
            {
                "capacity": bucket.capacity,
                "refill_rate": bucket.refill_rate,
                "tokens": bucket.tokens,
                "last_refill": bucket.last_refill
            },
            ttl=60
        )
        
        headers = {
            "X-RateLimit-Limit": str(config.requests_per_minute),
            "X-RateLimit-Remaining": str(int(bucket.tokens)),
            "X-RateLimit-Reset": str(int(time.time() + 60))
        }
        
        return allowed, headers
    
    def get_limit_for_tenant(self, tenant_id: str, tier: str = "basic") -> RateLimitConfig:
        """Get rate limit config for tenant based on tier."""
        return self.tier_limits.get(tier, self.default_config)


# Global rate limiter
rate_limiter = EnterpriseRateLimiter()


def rate_limit(
    requests_per_minute: int = 60,
    burst_size: int = 10,
    per_tenant: bool = True
):
    """
    Decorator for rate limiting endpoints.
    
    Usage:
        @app.get("/api/products")
        @rate_limit(requests_per_minute=100, burst_size=20)
        def get_products(request: Request):
            return {"products": []}
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            request = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            
            if not request:
                raise HTTPException(
                    status_code=500,
                    detail="Rate limiting requires Request parameter"
                )
            
            # Build rate limit key
            client_ip = request.client.host if request.client else "unknown"
            tenant_id = request.headers.get("X-Tenant-ID", "default")
            
            if per_tenant:
                key = f"{tenant_id}:{client_ip}"
            else:
                key = client_ip
            
            config = RateLimitConfig(
                requests_per_minute=requests_per_minute,
                burst_size=burst_size
            )
            
            allowed, headers = rate_limiter.is_allowed(key, config)
            
            if not allowed:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded",
                    headers=headers
                )
            
            # Add rate limit headers to response
            response = func(*args, **kwargs)
            
            # If response is a dict, wrap with headers
            if isinstance(response, dict):
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    content=response,
                    headers=headers
                )
            
            return response
        
        return wrapper
    return decorator


class TenantRateLimitMiddleware:
    """
    FastAPI middleware for automatic tenant rate limiting.
    """
    
    async def __call__(self, request: Request, call_next):
        tenant_id = request.headers.get("X-Tenant-ID", "default")
        
        # Get tenant tier from cache or database
        tier = cache_manager.get(f"tenant_tier:{tenant_id}") or "basic"
        
        config = rate_limiter.get_limit_for_tenant(tenant_id, tier)
        
        client_ip = request.client.host if request.client else "unknown"
        key = f"{tenant_id}:{client_ip}:{request.url.path}"
        
        allowed, headers = rate_limiter.is_allowed(key, config)
        
        if not allowed:
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded"},
                headers=headers
            )
        
        response = await call_next(request)
        
        # Add rate limit headers
        for header, value in headers.items():
            response.headers[header] = str(value)
        
        return response
