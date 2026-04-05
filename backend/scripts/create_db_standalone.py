"""
Standalone Database Creator
==========================
Creates feature databases using Python + psycopg2 (no psql required).
"""

import sys
import subprocess

def install_psycopg():
    """Install psycopg2-binary if not present."""
    try:
        import psycopg2
        return True
    except ImportError:
        print("Installing psycopg2-binary...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "psycopg2-binary", "-q"])
        return True

def create_databases():
    """Create all 7 feature databases."""
    try:
        import psycopg2
        from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
    except ImportError:
        print("Failed to install psycopg2. Please run: pip install psycopg2-binary")
        return False
    
    # Configuration
    HOST = "localhost"
    PORT = 5432
    SUPERUSER = "postgres"
    SUPERUSER_PASSWORD = "postgres"
    APP_USER = "velox_app"
    APP_PASSWORD = "velox_secure_password"
    
    DATABASES = [
        ("auth_db", 5432, "User management & authentication"),
        ("checkout_db", 5433, "Shopping cart & payments"),
        ("integration_db", 5434, "Webhooks & third-party APIs"),
        ("inventory_db", 5435, "Stock & warehouse management"),
        ("orders_db", 5436, "Order processing & fulfillment"),
        ("performance_db", 5437, "Analytics & metrics"),
        ("products_db", 5438, "Product catalog"),
    ]
    
    print("🚀 Creating Feature Databases")
    print("=" * 60)
    print()
    print(f"Host: {HOST}")
    print(f"Superuser: {SUPERUSER}")
    print()
    
    try:
        # Connect to postgres
        conn = psycopg2.connect(
            host=HOST,
            port=PORT,
            user=SUPERUSER,
            password=SUPERUSER_PASSWORD,
            database="postgres"
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Create app user
        print("Creating application user...")
        cursor.execute(f"""
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{APP_USER}') THEN
                    CREATE USER {APP_USER} WITH PASSWORD '{APP_PASSWORD}';
                END IF;
            END
            $$;
        """)
        print("✅ User created")
        print()
        
        # Create databases
        print("Creating databases...")
        created = 0
        for db_name, port, description in DATABASES:
            try:
                cursor.execute(f"CREATE DATABASE {db_name};")
                print(f"  ✅ {db_name} (port {port})")
                created += 1
            except psycopg2.errors.DuplicateDatabase:
                print(f"  ⚠️  {db_name} (already exists)")
                created += 1
            except Exception as e:
                print(f"  ❌ {db_name}: {e}")
        
        # Grant privileges
        for db_name, _, _ in DATABASES:
            try:
                cursor.execute(f"GRANT ALL PRIVILEGES ON DATABASE {db_name} TO {APP_USER};")
            except:
                pass
        
        cursor.close()
        conn.close()
        
        print()
        print(f"✅ {created}/{len(DATABASES)} databases ready")
        print()
        print("=" * 60)
        print("Connection URLs:")
        print("=" * 60)
        for db_name, port, description in DATABASES:
            url = f"postgresql://{APP_USER}:{APP_PASSWORD}@{HOST}:{port}/{db_name}"
            print(f"\n{db_name}:")
            print(f"  {url}")
            print(f"  # {description}")
        
        print()
        print("Add to your .env file:")
        print()
        for db_name, port, _ in DATABASES:
            env_var = f"{db_name.upper()}_DATABASE_URL"
            url = f"postgresql://{APP_USER}:{APP_PASSWORD}@{HOST}:{port}/{db_name}"
            print(f"{env_var}={url}")
        
        return True
        
    except psycopg2.OperationalError as e:
        print(f"❌ Cannot connect to PostgreSQL: {e}")
        print()
        print("Please ensure:")
        print("  1. PostgreSQL is installed")
        print("  2. PostgreSQL is running")
        print("  3. The password for 'postgres' user is correct")
        print()
        print("Download PostgreSQL: https://postgresql.org/download/")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    if install_psycopg():
        success = create_databases()
        sys.exit(0 if success else 1)
    else:
        sys.exit(1)
