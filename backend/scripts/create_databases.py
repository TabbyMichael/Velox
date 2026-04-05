#!/usr/bin/env python3
"""
PostgreSQL Database Creator
==========================
Creates all 7 feature databases programmatically.

Usage:
    python scripts/create_databases.py
    python scripts/create_databases.py --host localhost --port 5432 --user postgres
"""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Optional

# Default configuration
DEFAULT_HOST = "localhost"
DEFAULT_PORT = 5432
DEFAULT_SUPERUSER = "postgres"
DEFAULT_PASSWORD = "postgres"
DEFAULT_APP_USER = "velox_app"
DEFAULT_APP_PASSWORD = "velox_secure_password"

# Database configuration
DATABASES = {
    "auth_db": {"port": 5432, "description": "User management & authentication"},
    "checkout_db": {"port": 5433, "description": "Shopping cart & payments"},
    "integration_db": {"port": 5434, "description": "Webhooks & third-party APIs"},
    "inventory_db": {"port": 5435, "description": "Stock & warehouse management"},
    "orders_db": {"port": 5436, "description": "Order processing & fulfillment"},
    "performance_db": {"port": 5437, "description": "Analytics & metrics"},
    "products_db": {"port": 5438, "description": "Product catalog"},
}


def run_psql_command(
    command: str,
    host: str,
    port: int,
    user: str,
    password: str,
    database: str = "postgres"
) -> tuple[bool, str]:
    """Execute a psql command."""
    env = {"PGPASSWORD": password}
    
    full_command = f'psql -h {host} -p {port} -U {user} -d {database} -c "{command}"'
    
    try:
        result = subprocess.run(
            full_command,
            shell=True,
            capture_output=True,
            text=True,
            env=env
        )
        return result.returncode == 0, result.stdout + result.stderr
    except Exception as e:
        return False, str(e)


def run_sql_file(
    filepath: str,
    host: str,
    port: int,
    user: str,
    password: str,
    database: str
) -> tuple[bool, str]:
    """Execute a SQL file."""
    env = {"PGPASSWORD": password}
    
    command = f'psql -h {host} -p {port} -U {user} -d {database} -f "{filepath}"'
    
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            env=env
        )
        return result.returncode == 0, result.stdout + result.stderr
    except Exception as e:
        return False, str(e)


def create_database(
    db_name: str,
    host: str,
    port: int,
    superuser: str,
    password: str,
    app_user: str = DEFAULT_APP_USER
) -> bool:
    """Create a single database."""
    print(f"  Creating database: {db_name}...", end=" ")
    
    # Create database
    success, output = run_psql_command(
        f"CREATE DATABASE {db_name};",
        host, port, superuser, password
    )
    
    if not success:
        if "already exists" in output.lower():
            print("⚠️  Already exists")
            return True
        print(f"❌ Failed\n{output}")
        return False
    
    # Grant privileges to app user
    run_psql_command(
        f"GRANT ALL PRIVILEGES ON DATABASE {db_name} TO {app_user};",
        host, port, superuser, password
    )
    
    print("✅ Created")
    return True


def create_app_user(
    host: str,
    port: int,
    superuser: str,
    password: str,
    app_user: str = DEFAULT_APP_USER,
    app_password: str = DEFAULT_APP_PASSWORD
) -> bool:
    """Create application user."""
    print(f"  Creating user: {app_user}...", end=" ")
    
    # Create user if not exists
    command = f"""
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{app_user}') THEN
            CREATE USER {app_user} WITH PASSWORD '{app_password}';
        END IF;
    END
    $$;
    """
    
    success, output = run_psql_command(command, host, port, superuser, password)
    
    if not success:
        print(f"❌ Failed\n{output}")
        return False
    
    print("✅ Created")
    return True


def initialize_database_schema(
    db_name: str,
    host: str,
    port: int,
    user: str,
    password: str,
    sql_file: str
) -> bool:
    """Initialize database schema from SQL file."""
    print(f"  Initializing schema for: {db_name}...", end=" ")
    
    success, output = run_sql_file(sql_file, host, port, user, password, db_name)
    
    if not success:
        print(f"❌ Failed\n{output}")
        return False
    
    print("✅ Initialized")
    return True


def create_all_databases(args) -> bool:
    """Create all feature databases."""
    print("=" * 60)
    print("Creating Feature Databases")
    print("=" * 60)
    print()
    
    # Create application user first
    if not create_app_user(
        args.host, args.port, args.user, args.password,
        args.app_user, args.app_password
    ):
        return False
    print()
    
    # Create each database
    created_count = 0
    for db_name, config in DATABASES.items():
        if create_database(
            db_name, args.host, args.port, args.user, args.password, args.app_user
        ):
            created_count += 1
    
    print()
    print(f"✅ Created {created_count}/{len(DATABASES)} databases")
    return created_count == len(DATABASES)


def initialize_all_schemas(args) -> bool:
    """Initialize all database schemas."""
    print()
    print("=" * 60)
    print("Initializing Database Schemas")
    print("=" * 60)
    print()
    
    # Map databases to their init SQL files
    sql_dir = Path(__file__).parent / "sql"
    
    schema_files = {
        "auth_db": sql_dir / "init_auth_db.sql",
        "checkout_db": sql_dir / "init_checkout_db.sql",
        "integration_db": sql_dir / "init_integration_db.sql",
        "inventory_db": sql_dir / "init_inventory_db.sql",
        "orders_db": sql_dir / "init_orders_db.sql",
        "performance_db": sql_dir / "init_performance_db.sql",
        "products_db": sql_dir / "init_products_db.sql",
    }
    
    initialized_count = 0
    for db_name, sql_file in schema_files.items():
        if sql_file.exists():
            if initialize_database_schema(
                db_name, args.host, args.port, args.user, args.password, str(sql_file)
            ):
                initialized_count += 1
        else:
            print(f"  ⚠️  SQL file not found: {sql_file}")
    
    print()
    print(f"✅ Initialized {initialized_count}/{len(DATABASES)} databases")
    return initialized_count == len(DATABASES)


def verify_databases(args) -> bool:
    """Verify all databases are accessible."""
    print()
    print("=" * 60)
    print("Verifying Databases")
    print("=" * 60)
    print()
    
    all_healthy = True
    
    for db_name in DATABASES.keys():
        print(f"  Checking: {db_name}...", end=" ")
        
        success, output = run_psql_command(
            "SELECT 1;",
            args.host, args.port, args.app_user, args.app_password, db_name
        )
        
        if success:
            print("✅ Healthy")
        else:
            print(f"❌ Error\n{output}")
            all_healthy = False
    
    return all_healthy


def print_summary(args):
    """Print connection summary."""
    print()
    print("=" * 60)
    print("Database Connection URLs")
    print("=" * 60)
    print()
    
    for db_name, config in DATABASES.items():
        url = f"postgresql://{args.app_user}:{args.app_password}@{args.host}:{config['port']}/{db_name}"
        print(f"  {db_name}:")
        print(f"    {url}")
        print(f"    # {config['description']}")
        print()
    
    print("Environment variables to add to .env:")
    print()
    for db_name, config in DATABASES.items():
        env_var = f"{db_name.upper().replace('_', '_')}_URL"
        url = f"postgresql://{args.app_user}:{args.app_password}@{args.host}:{config['port']}/{db_name}"
        print(f"{env_var}={url}")


def main():
    parser = argparse.ArgumentParser(
        description="Create and initialize Velox feature databases"
    )
    
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"PostgreSQL host (default: {DEFAULT_HOST})"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"PostgreSQL port (default: {DEFAULT_PORT})"
    )
    parser.add_argument(
        "--user",
        default=DEFAULT_SUPERUSER,
        help=f"PostgreSQL superuser (default: {DEFAULT_SUPERUSER})"
    )
    parser.add_argument(
        "--password",
        default=DEFAULT_PASSWORD,
        help=f"PostgreSQL superuser password (default: {DEFAULT_PASSWORD})"
    )
    parser.add_argument(
        "--app-user",
        default=DEFAULT_APP_USER,
        help=f"Application username (default: {DEFAULT_APP_USER})"
    )
    parser.add_argument(
        "--app-password",
        default=DEFAULT_APP_PASSWORD,
        help=f"Application user password (default: {DEFAULT_APP_PASSWORD})"
    )
    parser.add_argument(
        "--create-only",
        action="store_true",
        help="Only create databases, skip schema initialization"
    )
    parser.add_argument(
        "--init-only",
        action="store_true",
        help="Only initialize schemas, skip database creation"
    )
    
    args = parser.parse_args()
    
    print()
    print("🚀 Velox Feature Database Creator")
    print()
    
    success = True
    
    # Create databases
    if not args.init_only:
        if not create_all_databases(args):
            success = False
    
    # Initialize schemas
    if not args.create_only and success:
        if not initialize_all_schemas(args):
            success = False
    
    # Verify
    if success and not args.create_only:
        if not verify_databases(args):
            success = False
    
    # Print summary
    if success:
        print_summary(args)
        print()
        print("=" * 60)
        print("✅ ALL DATABASES READY!")
        print("=" * 60)
        return 0
    else:
        print()
        print("=" * 60)
        print("❌ SOME OPERATIONS FAILED")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
