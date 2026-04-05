"""
Enterprise Database Management CLI
=================================
Command-line interface for managing the multi-database cluster.

Usage:
    python -m app.cli.db_admin [command] [options]

Commands:
    init        Initialize the database cluster
    provision   Provision a new tenant
    migrate     Run migrations
    backup      Create database backup
    restore     Restore from backup
    health      Check cluster health
    monitor     Start monitoring dashboard
    report      Generate compliance report
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timedelta
from typing import Optional

from app.db.init_enterprise import init_enterprise_db, onboard_store
from app.db.enterprise_migrations import migration_manager, run_migrations, check_migration_status
from app.services.tenant_provisioning import provision_new_tenant, TenantTier
from app.services.backup_manager import backup_manager, create_backup, restore_database
from app.services.query_monitor import query_monitor, get_query_performance_report
from app.services.pool_monitor import pool_monitor, get_pool_metrics, get_pool_recommendations
from app.services.security_manager import security_manager, get_compliance_report
from app.db.enterprise_router import cluster_manager


def cmd_init(args):
    """Initialize the database cluster."""
    print("Initializing Velox Enterprise Database Cluster...")
    
    result = init_enterprise_db(create_default_tenant=args.create_default)
    
    print(f"\nInitialization complete:")
    print(f"  Nodes initialized: {len(result['nodes_initialized'])}")
    print(f"  Schemas created: {len(result['schemas_created'])}")
    
    if result['default_tenant']:
        print(f"  Default tenant: {result['default_tenant']['tenant_id']}")
    
    if result['errors']:
        print(f"\n  Errors: {len(result['errors'])}")
        for error in result['errors']:
            print(f"    - {error}")
    
    return 0 if not result['errors'] else 1


def cmd_provision(args):
    """Provision a new tenant."""
    print(f"Provisioning tenant: {args.name} ({args.slug})")
    
    try:
        result = provision_new_tenant(
            name=args.name,
            slug=args.slug,
            tier=args.tier,
            region=args.region
        )
        
        print(f"\nTenant provisioned successfully:")
        print(f"  Tenant ID: {result['tenant_id']}")
        print(f"  Mode: {result['mode']}")
        
        if result.get('database_name'):
            print(f"  Database: {result['database_name']}")
        if result.get('schema_name'):
            print(f"  Schema: {result['schema_name']}")
        if result.get('node'):
            print(f"  Node: {result['node']}")
        
        print(f"  Status: {result['status']}")
        
        return 0
        
    except Exception as e:
        print(f"Error: {e}")
        return 1


def cmd_migrate(args):
    """Run database migrations."""
    if args.status:
        print("Checking migration status...")
        status = check_migration_status()
        
        print(f"\n{'Node':<20} {'Current':<40} {'Head':<40} {'Behind':<10}")
        print("-" * 110)
        
        for node, info in status.items():
            behind = str(info['behind']) if not info['up_to_date'] else "OK"
            print(f"{node:<20} {info['current'] or 'None':<40} {info['head']:<40} {behind:<10}")
        
        return 0
    
    if args.rollback:
        print(f"Rolling back {args.rollback} revisions...")
        # Implementation would go here
        return 0
    
    print(f"Running migrations (target: {args.target})...")
    
    results = run_migrations(
        target=args.target,
        dry_run=args.dry_run,
        parallel=not args.sequential
    )
    
    print(f"\n{'Node':<20} {'Status':<15} {'Duration':<15} {'Error':<30}")
    print("-" * 80)
    
    for result in results:
        duration = f"{result.duration_ms:.0f}ms" if result.duration_ms else "N/A"
        error = result.error_message or "-"
        print(f"{result.node_name:<20} {result.status.value:<15} {duration:<15} {error[:30]:<30}")
    
    failed = [r for r in results if r.status.value == 'failed']
    return 1 if failed else 0


def cmd_backup(args):
    """Manage backups."""
    if args.list:
        print("Available backups:")
        backups = backup_manager.get_backup_list(node_name=args.node, limit=20)
        
        print(f"\n{'Key':<60} {'Size':<15} {'Modified':<25}")
        print("-" * 100)
        
        for backup in backups:
            size = f"{backup['size'] / 1024 / 1024:.1f} MB"
            print(f"{backup['key']:<60} {size:<15} {backup['last_modified']:<25}")
        
        return 0
    
    if args.restore:
        print(f"Restoring backup: {args.restore}")
        success = restore_database(args.restore, target_node=args.node)
        return 0 if success else 1
    
    if args.cleanup:
        print("Cleaning up old backups...")
        deleted = backup_manager.cleanup_old_backups(retention_days=args.retention)
        total = sum(deleted.values())
        print(f"Deleted {total} old backups")
        return 0
    
    print(f"Creating {args.type} backup of {args.node}...")
    
    from app.services.backup_manager import BackupType
    
    result = create_backup(
        node=args.node,
        backup_type=args.type
    )
    
    print(f"\nBackup result:")
    print(f"  ID: {result.backup_id}")
    print(f"  Status: {result.status.value}")
    
    if result.status.value == 'completed':
        size_mb = result.size_bytes / 1024 / 1024
        print(f"  Size: {size_mb:.2f} MB")
        print(f"  Location: {result.location}")
        print(f"  Checksum: {result.checksum}")
        print(f"  Duration: {result.duration_ms:.0f}ms")
    else:
        print(f"  Error: {result.error_message}")
    
    return 0 if result.status.value == 'completed' else 1


def cmd_health(args):
    """Check cluster health."""
    print("Checking database cluster health...")
    
    health = cluster_manager.get_cluster_health()
    
    print(f"\nCluster Status:")
    print(f"  Routing Strategy: {health['routing_strategy']}")
    print(f"  Failover Enabled: {health['failover_enabled']}")
    print(f"  Last Check: {datetime.fromtimestamp(health['timestamp']).isoformat()}")
    
    print(f"\n{'Node':<20} {'Healthy':<10} {'Latency':<12} {'Failures':<10} {'Circuit':<12}")
    print("-" * 64)
    
    for node_name, node_health in health['nodes'].items():
        healthy = "Yes" if node_health['healthy'] else "NO"
        latency = f"{node_health['latency_ms']:.1f}ms"
        failures = node_health['consecutive_failures']
        circuit = node_health.get('circuit_breaker', 'N/A')
        
        print(f"{node_name:<20} {healthy:<10} {latency:<12} {failures:<10} {circuit:<12}")
    
    all_healthy = all(n['healthy'] for n in health['nodes'].values())
    return 0 if all_healthy else 1


def cmd_monitor(args):
    """Show monitoring information."""
    if args.pools:
        print("Connection Pool Metrics:")
        
        metrics = get_pool_metrics()
        
        print(f"\nTotal Pools: {metrics['total_pools']}")
        print(f"Active Connections: {metrics['active_connections']}")
        print(f"Average Utilization: {metrics['avg_utilization']:.1f}%")
        
        print(f"\n{'Node':<20} {'Utilization':<15} {'Size':<10} {'Overflow':<10}")
        print("-" * 55)
        
        for node, info in metrics['nodes'].items():
            print(f"{node:<20} {info['utilization']:<15.1f} {info['size']:<10} {info['overflow']:<10}")
        
        if metrics['alerts']:
            print(f"\nAlerts:")
            for alert in metrics['alerts']:
                print(f"  ! {alert}")
        
        print(f"\nRecommendations:")
        recommendations = get_pool_recommendations()
        for node, rec in recommendations.items():
            print(f"  {node}: {rec}")
        
        return 0
    
    if args.queries:
        print("Query Performance Report:")
        
        report = get_query_performance_report()
        
        summary = report['summary']
        print(f"\nTotal Queries: {summary.get('total_queries_recorded', 0)}")
        print(f"Slow Queries: {summary.get('slow_query_count', 0)}")
        print(f"Average Duration: {summary.get('average_query_duration_ms', 0):.2f}ms")
        
        if report['slow_queries']:
            print(f"\nTop Slow Queries:")
            print(f"{'Hash':<20} {'Max Duration':<15} {'Count':<10} {'Query':<40}")
            print("-" * 85)
            
            for q in report['slow_queries'][:10]:
                query = q['query_text'][:40] + "..." if len(q['query_text']) > 40 else q['query_text']
                print(f"{q['query_hash']:<20} {q['max_duration_ms']:<15.1f} {q['count']:<10} {query:<40}")
        
        return 0
    
    print("Use --pools or --queries to see specific metrics")
    return 0


def cmd_report(args):
    """Generate compliance reports."""
    print(f"Generating {args.type} compliance report...")
    
    report = get_compliance_report(
        tenant_id=args.tenant,
        report_type=args.type
    )
    
    if 'error' in report:
        print(f"Error: {report['error']}")
        return 1
    
    print(f"\n{args.type.upper()} Compliance Report")
    print(f"Period: {report['period']['start']} to {report['period']['end']}")
    print(f"Tenant: {report['tenant_id'] or 'All'}")
    print(f"Total Events: {report['total_events']}")
    
    if report['activities']:
        print(f"\nTop Activities:")
        print(f"{'Date':<15} {'Action':<15} {'Table':<25} {'Count':<10}")
        print("-" * 65)
        
        for activity in report['activities'][:20]:
            print(f"{activity['date']:<15} {activity['action']:<15} {activity['table_name']:<25} {activity['count']:<10}")
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        print(f"\nReport saved to: {args.output}")
    
    return 0


def cmd_onboard(args):
    """Onboard a new store."""
    print(f"Onboarding new store: {args.business_name}")
    
    try:
        result = onboard_store(
            business_name=args.business_name,
            subdomain=args.subdomain,
            admin_email=args.admin_email,
            tier=args.tier
        )
        
        print(f"\nStore onboarded successfully:")
        print(f"  Tenant ID: {result['tenant_id']}")
        print(f"  Subdomain: {result['subdomain']}")
        print(f"  Admin Panel: {result['admin_panel']}")
        print(f"  API Endpoint: {result['api_endpoint']}")
        
        print(f"\nNext Steps:")
        for step in result['next_steps']:
            print(f"  - {step}")
        
        return 0
        
    except Exception as e:
        print(f"Error: {e}")
        return 1


def main():
    parser = argparse.ArgumentParser(
        description='Velox Enterprise Database Management CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Initialize cluster
  python -m app.cli.db_admin init --create-default
  
  # Provision tenant
  python -m app.cli.db_admin provision --name "Smoke City" --slug smoke-city --tier enterprise
  
  # Check health
  python -m app.cli.db_admin health
  
  # Create backup
  python -m app.cli.db_admin backup --node primary --type full
  
  # Run migrations
  python -m app.cli.db_admin migrate --target head
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # Init command
    init_parser = subparsers.add_parser('init', help='Initialize cluster')
    init_parser.add_argument('--create-default', action='store_true', help='Create default tenant')
    init_parser.set_defaults(func=cmd_init)
    
    # Provision command
    provision_parser = subparsers.add_parser('provision', help='Provision tenant')
    provision_parser.add_argument('--name', required=True, help='Business name')
    provision_parser.add_argument('--slug', required=True, help='URL slug')
    provision_parser.add_argument('--tier', choices=['basic', 'pro', 'enterprise'], default='basic')
    provision_parser.add_argument('--region', default='us-east-1', help='Region')
    provision_parser.set_defaults(func=cmd_provision)
    
    # Migrate command
    migrate_parser = subparsers.add_parser('migrate', help='Run migrations')
    migrate_parser.add_argument('--target', default='head', help='Target revision')
    migrate_parser.add_argument('--dry-run', action='store_true', help='Validate only')
    migrate_parser.add_argument('--sequential', action='store_true', help='Run sequentially')
    migrate_parser.add_argument('--status', action='store_true', help='Show status only')
    migrate_parser.add_argument('--rollback', type=int, help='Rollback N revisions')
    migrate_parser.set_defaults(func=cmd_migrate)
    
    # Backup command
    backup_parser = subparsers.add_parser('backup', help='Manage backups')
    backup_parser.add_argument('--node', default='primary', help='Target node')
    backup_parser.add_argument('--type', choices=['full', 'incremental', 'schema'], default='full')
    backup_parser.add_argument('--list', action='store_true', help='List backups')
    backup_parser.add_argument('--restore', help='Restore backup ID')
    backup_parser.add_argument('--cleanup', action='store_true', help='Cleanup old backups')
    backup_parser.add_argument('--retention', type=int, default=30, help='Retention days')
    backup_parser.set_defaults(func=cmd_backup)
    
    # Health command
    health_parser = subparsers.add_parser('health', help='Check health')
    health_parser.set_defaults(func=cmd_health)
    
    # Monitor command
    monitor_parser = subparsers.add_parser('monitor', help='Show metrics')
    monitor_parser.add_argument('--pools', action='store_true', help='Pool metrics')
    monitor_parser.add_argument('--queries', action='store_true', help='Query metrics')
    monitor_parser.set_defaults(func=cmd_monitor)
    
    # Report command
    report_parser = subparsers.add_parser('report', help='Generate reports')
    report_parser.add_argument('--type', choices=['gdpr', 'sox', 'pci'], default='gdpr')
    report_parser.add_argument('--tenant', help='Tenant ID')
    report_parser.add_argument('--output', help='Output file')
    report_parser.set_defaults(func=cmd_report)
    
    # Onboard command
    onboard_parser = subparsers.add_parser('onboard', help='Onboard store')
    onboard_parser.add_argument('--business-name', required=True, help='Business name')
    onboard_parser.add_argument('--subdomain', required=True, help='Subdomain')
    onboard_parser.add_argument('--admin-email', required=True, help='Admin email')
    onboard_parser.add_argument('--tier', choices=['basic', 'pro', 'enterprise'], default='basic')
    onboard_parser.set_defaults(func=cmd_onboard)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
