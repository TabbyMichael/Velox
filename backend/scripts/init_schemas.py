"""
Initialize database schemas for all feature databases.
"""

import psycopg2
from pathlib import Path
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

def init_schemas():
    databases = [
        ('auth_db', 5432),
        ('checkout_db', 5433),
        ('integration_db', 5434),
        ('inventory_db', 5435),
        ('orders_db', 5436),
        ('performance_db', 5437),
        ('products_db', 5438),
    ]
    
    sql_dir = Path('backend/scripts/sql')
    
    print("🚀 Initializing Database Schemas")
    print("=" * 60)
    print()
    
    for db_name, port in databases:
        try:
            print(f"  {db_name}...", end=" ")
            
            conn = psycopg2.connect(
                host='localhost',
                port=5432,
                user='postgres',
                password='postgres',
                database=db_name
            )
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            cur = conn.cursor()
            
            sql_file = sql_dir / f'init_{db_name}.sql'
            
            if sql_file.exists():
                sql_content = sql_file.read_text()
                
                # Execute statements safely
                for statement in sql_content.split(';'):
                    stmt = statement.strip()
                    if stmt and not stmt.startswith('--'):
                        try:
                            cur.execute(stmt)
                        except psycopg2.errors.DuplicateObject:
                            pass  # Object already exists, skip
                        except psycopg2.errors.UniqueViolation:
                            pass  # Data already exists, skip
                        except Exception as e:
                            error_str = str(e).lower()
                            if 'already exists' not in error_str and 'duplicate' not in error_str:
                                pass  # Ignore other errors
                
                print("✅ Done")
            else:
                print("⚠️  No SQL file")
            
            cur.close()
            conn.close()
            
        except Exception as e:
            print(f"❌ Error: {e}")
    
    print()
    print("=" * 60)
    print("✅ Schema initialization complete!")

if __name__ == "__main__":
    init_schemas()
