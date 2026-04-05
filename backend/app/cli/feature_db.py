"""
Feature Database CLI
==================
Command-line interface for managing feature-specific databases.

Usage:
    python -m app.cli.feature_db [command] [options]

Commands:
    init          Initialize all feature databases
    status        Check database status
    query         Execute query on a database
    cross-query   Execute cross-database query
    reset         Reset a database (DESTRUCTIVE)
    setup-fdw     Setup Foreign Data Wrappers
    stats         Show database statistics
"""

import argparse
import json
import sys
from datetime import datetime

from app.db.init_feature_databases import feature_db_initializer, init_feature_databases
from app.db.feature_router import feature_db_router, FeatureDB, cross_feature_query
from app.db.feature_schemas import FEATURE_DATABASE_SCHEMAS
from app.core.config_feature_db import feature_db_config


def cmd_init(args):
    """Initialize all feature databases."""
    print("🚀 Initializing Feature Databases...")
    print("=" * 50)
    
    databases = feature_db_config.get_feature_databases()
    print(f"Found {len(databases)} feature databases:")
    for feature, url in databases.items():
        print(f"  • {feature}: {url.replace('://', '://***:***@')}")
    
    print("\nApplying schemas...")
    results = init_feature_databases()
    
    print("\nResults:")
    print("-" * 50)
    success_count = 0
    for feature, result in results.items():
        if result.get("success"):
            print(f"  ✅ {feature}: {result.get('message', 'OK')}")
            success_count += 1
        else:
            print(f"  ❌ {feature}: {result.get('error', 'FAILED')}")
    
    print(f"\n{success_count}/{len(results)} databases initialized successfully")
    return 0 if success_count == len(results) else 1


def cmd_status(args):
    """Check database status."""
    print("📊 Feature Database Status")
    print("=" * 50)
    
    health = feature_db_router.get_cluster_health()
    
    print(f"\nTotal: {health['total_count']} | Healthy: {health['healthy_count']}")
    print("\nDatabase Health:")
    print("-" * 50)
    
    for feature, info in health['databases'].items():
        status = "✅ Online" if info['healthy'] else "❌ Error"
        error = f" ({info['error']})" if info.get('error') else ""
        print(f"  {feature:12} {status}{error}")
    
    all_healthy = all(info['healthy'] for info in health['databases'].values())
    return 0 if all_healthy else 1


def cmd_query(args):
    """Execute query on a feature database."""
    print(f"🔍 Querying {args.feature} database...")
    print("=" * 50)
    
    try:
        feature = FeatureDB(args.feature)
        
        with feature_db_router.feature_session(feature) as session:
            result = session.execute(args.sql)
            
            # Fetch results
            rows = result.fetchall()
            
            if not rows:
                print("No results found.")
                return 0
            
            # Print as table
            keys = result.keys()
            
            # Header
            print(" | ".join(keys))
            print("-" * (sum(len(k) for k in keys) + 3 * len(keys)))
            
            # Rows
            for row in rows[:args.limit]:
                print(" | ".join(str(getattr(row, k, ''))[:30] for k in keys))
            
            if len(rows) > args.limit:
                print(f"\n... and {len(rows) - args.limit} more rows")
            
            print(f"\nTotal: {len(rows)} rows")
        
        return 0
        
    except Exception as e:
        print(f"Error: {e}")
        return 1


def cmd_cross_query(args):
    """Execute cross-database query."""
    print(f"🔄 Cross-Database Query")
    print(f"  From: {args.target}")
    print(f"  To:   {args.source}")
    print("=" * 50)
    
    try:
        target = FeatureDB(args.target)
        source = FeatureDB(args.source)
        
        results = feature_db_router.execute_cross_db_query(
            target_feature=target,
            query=args.sql,
            source_feature=source
        )
        
        if not results:
            print("No results found.")
            return 0
        
        # Print as JSON
        print(json.dumps(results[:args.limit], indent=2, default=str))
        
        if len(results) > args.limit:
            print(f"\n... and {len(results) - args.limit} more results")
        
        print(f"\nTotal: {len(results)} rows")
        return 0
        
    except Exception as e:
        print(f"Error: {e}")
        return 1


def cmd_reset(args):
    """Reset a database (DESTRUCTIVE)."""
    print("⚠️  WARNING: Database Reset")
    print("=" * 50)
    print(f"This will DESTROY all data in the {args.feature} database!")
    print()
    
    if not args.confirm:
        print("Usage: --confirm to proceed")
        return 1
    
    confirm = input(f"Type '{args.feature}' to confirm: ")
    if confirm != args.feature:
        print("Confirmation failed. Aborting.")
        return 1
    
    print(f"\nResetting {args.feature} database...")
    
    try:
        feature = FeatureDB(args.feature)
        success = feature_db_initializer.reset_database(feature.value)
        
        if success:
            print(f"✅ {args.feature} database reset successfully")
            return 0
        else:
            print(f"❌ Failed to reset {args.feature} database")
            return 1
            
    except Exception as e:
        print(f"Error: {e}")
        return 1


def cmd_setup_fdw(args):
    """Setup Foreign Data Wrappers."""
    print("🔗 Setting up Foreign Data Wrappers...")
    print("=" * 50)
    
    try:
        if args.feature:
            features = [FeatureDB(args.feature)]
        else:
            features = list(FeatureDB)
        
        for feature in features:
            print(f"  Setting up FDW for {feature.value}...")
            feature_db_router.setup_fdw_connections(feature)
            print(f"  ✅ {feature.value} FDW configured")
        
        print("\n✅ FDW setup complete")
        print("\nCross-database queries now available:")
        print("  Example: SELECT * FROM products_db.public.products")
        return 0
        
    except Exception as e:
        print(f"Error: {e}")
        return 1


def cmd_stats(args):
    """Show database statistics."""
    print("📈 Database Statistics")
    print("=" * 50)
    
    stats = feature_db_initializer.get_database_statistics()
    
    for feature, info in stats.items():
        print(f"\n{feature.upper()}:")
        if info.get('status') == 'error':
            print(f"  Status: ❌ {info.get('error')}")
        else:
            print(f"  Status: ✅ Connected")
            print(f"  Tables: {info.get('tables', 0)}")
            print(f"  Rows:   {info.get('estimated_rows', 0):,}")
    
    return 0


def cmd_list(args):
    """List all feature databases and their schemas."""
    print("📦 Feature Databases")
    print("=" * 50)
    
    databases = feature_db_config.get_feature_databases()
    schemas = FEATURE_DATABASE_SCHEMAS
    
    for feature, url in databases.items():
        print(f"\n{feature.upper()}:")
        print(f"  URL: {url.replace('://', '://***:***@')}")
        
        # Parse schema to show tables
        schema_sql = schemas.get(feature, "")
        tables = []
        for line in schema_sql.split('\n'):
            if 'CREATE TABLE IF NOT EXISTS' in line:
                table_name = line.split('CREATE TABLE IF NOT EXISTS')[-1].strip().split()[0]
                tables.append(table_name)
        
        print(f"  Tables ({len(tables)}):")
        for table in tables[:5]:
            print(f"    • {table}")
        if len(tables) > 5:
            print(f"    ... and {len(tables) - 5} more")
    
    return 0


def cmd_example(args):
    """Show cross-feature query examples."""
    print("📚 Cross-Feature Query Examples")
    print("=" * 50)
    
    examples = {
        "Order with Product Details": """
  # Get order from orders_db with product info from products_db
  GET /admin/feature-databases/cross-feature/order-with-products/{order_id}
  
  Or programmatically:
  from app.db.feature_router import cross_feature_query
  result = cross_feature_query.get_order_with_product_details(order_id)
""",
        "Inventory Check": """
  # Check inventory for order items
  GET /admin/feature-databases/cross-feature/inventory-for-order/{order_id}
  
  Or programmatically:
  inventory = cross_feature_query.get_inventory_for_order(order_id)
""",
        "Cross-DB SQL": """
  # Direct SQL across databases (requires FDW)
  POST /admin/feature-databases/cross-query
  {
    "source_feature": "products",
    "target_feature": "orders", 
    "query": "SELECT * FROM products_db.public.products WHERE id = 'xxx'"
  }
""",
        "Multi-DB Transaction": """
  from app.db.feature_router import feature_db_router, FeatureDB
  
  with feature_db_router.multi_feature_session([FeatureDB.ORDERS, FeatureDB.INVENTORY]) as sessions:
      # Create order
      sessions['orders'].execute("INSERT INTO orders ...")
      
      # Update inventory
      sessions['inventory'].execute("UPDATE inventory SET quantity = quantity - 1 ...")
      
      # Both commit together
"""
    }
    
    for title, example in examples.items():
        print(f"\n{title}:")
        print(example)
    
    return 0


def cmd_create_databases(args):
    """Create physical PostgreSQL databases."""
    print("🚀 Creating PostgreSQL Databases")
    print("=" * 50)
    print()
    
    import subprocess
    from pathlib import Path
    
    # Get script directory
    script_dir = Path(__file__).parent.parent.parent / "scripts"
    
    # Check which script to run based on OS
    if sys.platform == "win32":
        script = script_dir / "create_databases.bat"
    else:
        script = script_dir / "create_databases.sh"
    
    if not script.exists():
        # Fall back to Python script
        script = script_dir / "create_databases.py"
        cmd = [sys.executable, str(script)]
    else:
        if sys.platform == "win32":
            cmd = [str(script)]
        else:
            cmd = ["bash", str(script)]
    
    # Run the script
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        print(result.stdout)
        if result.returncode != 0:
            print(result.stderr)
            return 1
        return 0
    except Exception as e:
        print(f"Error running script: {e}")
        print()
        print("Alternative: Run the SQL manually:")
        print("  psql -U postgres -d postgres -f scripts/sql/create_databases.sql")
        return 1


def main():
    parser = argparse.ArgumentParser(
        description='Feature Database Management CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Initialize all databases
  python -m app.cli.feature_db init
  
  # Check status
  python -m app.cli.feature_db status
  
  # Query a database
  python -m app.cli.feature_db query auth --sql "SELECT * FROM users LIMIT 5"
  
  # Cross-database query
  python -m app.cli.feature_db cross-query orders products --sql "SELECT * FROM products_db.public.products"
  
  # Show statistics
  python -m app.cli.feature_db stats
  
  # Setup FDW
  python -m app.cli.feature_db setup-fdw
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # Init command
    init_parser = subparsers.add_parser('init', help='Initialize all databases')
    init_parser.set_defaults(func=cmd_init)
    
    # Status command
    status_parser = subparsers.add_parser('status', help='Check database status')
    status_parser.set_defaults(func=cmd_status)
    
    # Query command
    query_parser = subparsers.add_parser('query', help='Execute SQL query')
    query_parser.add_argument('feature', choices=[f.value for f in FeatureDB], help='Target database')
    query_parser.add_argument('--sql', required=True, help='SQL query')
    query_parser.add_argument('--limit', type=int, default=20, help='Result limit')
    query_parser.set_defaults(func=cmd_query)
    
    # Cross-query command
    cross_parser = subparsers.add_parser('cross-query', help='Cross-database query')
    cross_parser.add_argument('target', choices=[f.value for f in FeatureDB], help='Target database')
    cross_parser.add_argument('source', choices=[f.value for f in FeatureDB], help='Source database')
    cross_parser.add_argument('--sql', required=True, help='SQL query')
    cross_parser.add_argument('--limit', type=int, default=20, help='Result limit')
    cross_parser.set_defaults(func=cmd_cross_query)
    
    # Reset command
    reset_parser = subparsers.add_parser('reset', help='Reset database (DESTRUCTIVE)')
    reset_parser.add_argument('feature', choices=[f.value for f in FeatureDB])
    reset_parser.add_argument('--confirm', action='store_true', help='Confirm destructive operation')
    reset_parser.set_defaults(func=cmd_reset)
    
    # Setup FDW command
    fdw_parser = subparsers.add_parser('setup-fdw', help='Setup Foreign Data Wrappers')
    fdw_parser.add_argument('--feature', choices=[f.value for f in FeatureDB], help='Specific database (default: all)')
    fdw_parser.set_defaults(func=cmd_setup_fdw)
    
    # Stats command
    stats_parser = subparsers.add_parser('stats', help='Show statistics')
    stats_parser.set_defaults(func=cmd_stats)
    
    # List command
    list_parser = subparsers.add_parser('list', help='List databases and tables')
    list_parser.set_defaults(func=cmd_list)
    
    # Examples command
    example_parser = subparsers.add_parser('examples', help='Show usage examples')
    example_parser.set_defaults(func=cmd_example)
    
    # Create databases command
    create_parser = subparsers.add_parser('create-databases', help='Create physical PostgreSQL databases')
    create_parser.set_defaults(func=cmd_create_databases)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
