from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.api import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine, ENTERPRISE_MODE, cluster_manager

# Enterprise imports
try:
    from app.api.v1.endpoints.enterprise_db import router as enterprise_router
    from app.db.init_enterprise import db_initializer
    ENTERPRISE_ENDPOINTS = True
except ImportError:
    ENTERPRISE_ENDPOINTS = False

# Feature database imports
try:
    from app.api.v1.endpoints.feature_databases import router as feature_db_router
    from app.db.init_feature_databases import init_feature_databases
    FEATURE_DB_ENDPOINTS = True
except ImportError:
    FEATURE_DB_ENDPOINTS = False

# Create database tables (legacy mode)
Base.metadata.create_all(bind=engine)

# Initialize enterprise cluster if available
if ENTERPRISE_MODE:
    try:
        db_initializer.initialize_cluster(create_default_tenant=False)
    except Exception as e:
        print(f"Enterprise cluster init skipped: {e}")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Enterprise Multi-Database Smoke Shop API",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router, prefix=settings.API_V1_STR)

# Include enterprise endpoints if available
if ENTERPRISE_ENDPOINTS:
    app.include_router(enterprise_router, prefix=settings.API_V1_STR)

# Include feature database endpoints if available
if FEATURE_DB_ENDPOINTS:
    app.include_router(feature_db_router, prefix=settings.API_V1_STR)


@app.get("/")
def root():
    return {
        "message": "Smoke Shop API is running",
        "version": settings.VERSION,
        "docs": "/docs",
        "enterprise": ENTERPRISE_ENDPOINTS,
        "feature_databases": FEATURE_DB_ENDPOINTS
    }


@app.get("/health")
def health_check():
    """Health check with database cluster status."""
    result = {
        "status": "healthy",
        "enterprise": ENTERPRISE_ENDPOINTS,
        "feature_databases": FEATURE_DB_ENDPOINTS
    }
    
    if ENTERPRISE_MODE:
        try:
            cluster_health = cluster_manager.get_cluster_health()
            result["database_cluster"] = {
                "nodes": len(cluster_health["nodes"]),
                "healthy_nodes": sum(1 for n in cluster_health["nodes"].values() if n["healthy"]),
                "strategy": cluster_health["routing_strategy"]
            }
        except Exception as e:
            result["database_cluster"] = {"error": str(e)}
    
    # Feature database health
    if FEATURE_DB_ENDPOINTS:
        try:
            from app.db.feature_router import feature_db_router
            feature_health = feature_db_router.get_cluster_health()
            result["feature_databases"] = {
                "databases": feature_health["total_count"],
                "healthy": feature_health["healthy_count"]
            }
        except Exception as e:
            result["feature_databases"] = {"error": str(e)}
    
    return result
