# Database Operations Runbook

## Overview
This document provides operational guidance for the Velox database layer. It covers common failure scenarios, recovery procedures, and monitoring strategies for production environments handling financial and inventory data.

## Architecture
- **Database Engine**: SQLite (dev) / PostgreSQL 14+ (production)
- **ORM**: SQLAlchemy with connection pooling
- **Connection Pool**: 10 base + 20 overflow connections

---

## Emergency Procedures

### 1. Connection Pool Exhausted

**Symptoms:**
```
FATAL: sorry, too many clients already
sqlalchemy.exc.TimeoutError: QueuePool limit of size 10 overflow 20 reached
```

**Diagnosis:**
```bash
# Check active connections (PostgreSQL)
SELECT count(*) FROM pg_stat_activity WHERE datname = 'smokeshop';

# Check for long-running queries
SELECT pid, now() - pg_stat_activity.query_start AS duration, query
FROM pg_stat_activity
WHERE state = 'active' AND query NOT ILIKE '%pg_stat_activity%'
ORDER BY duration DESC;
```

**Mitigation:**
1. Identify blocking queries: `SELECT * FROM pg_blocking_pids(<pid>)`
2. Terminate long-running queries: `SELECT pg_terminate_backend(<pid>)`
3. Restart application to reset pool if needed

**Prevention:**
- Ensure `pool_pre_ping=True` in engine config (already configured)
- Set `statement_timeout` to 30s (already configured)
- Monitor pool metrics via health check endpoint

---

### 2. Deadlock Detected

**Symptoms:**
```
ERROR: deadlock detected
DETAIL: Process <pid> waits for ShareLock on transaction <txid>
```

**Diagnosis:**
```bash
# Find deadlocked transactions
SELECT * FROM pg_stat_activity WHERE state = 'active' 
AND query LIKE '%FOR UPDATE%';

# Check for locks
SELECT l.locktype, l.relation::regclass, l.mode, l.granted, l.pid, a.query
FROM pg_locks l
LEFT JOIN pg_stat_activity a ON l.pid = a.pid
WHERE NOT l.granted;
```

**Mitigation:**
1. Identify conflicting transactions
2. Terminate one process: `SELECT pg_terminate_backend(<pid>)`
3. Review transaction ordering in application code

**Prevention:**
- Always access tables in consistent order (alphabetical)
- Use `SELECT FOR UPDATE` with `NOWAIT` or `SKIP LOCKED` for high-contention scenarios
- Keep transactions short - avoid user interaction mid-transaction

---

### 3. Database Corruption

**Symptoms:**
```
sqlite3.OperationalError: database disk image is malformed
ERROR: could not read block: Invalid argument
```

**Diagnosis:**
```bash
# SQLite integrity check
sqlite3 test.db "PRAGMA integrity_check;"

# PostgreSQL
SELECT * FROM pg_stat_database WHERE datname = 'smokeshop';
```

**Mitigation:**
1. Stop all application writes immediately
2. Take filesystem snapshot if possible
3. Restore from backup
4. Verify data integrity after restore

**Prevention:**
- Enable WAL mode (PostgreSQL default)
- Regular backups with `pg_dump`
- Monitor disk health

---

## Monitoring & Observability

### Health Check Endpoint

```bash
# Returns pool status and connection health
curl http://localhost:8000/api/v1/health/db
```

### Slow Query Detection

Enable in PostgreSQL:
```sql
-- Track slow queries
ALTER SYSTEM SET log_min_duration_statement = 1000;  -- Log queries > 1s

-- View slow query log
SELECT query, calls, mean_time, total_time 
FROM pg_stat_statements 
ORDER BY total_time DESC 
LIMIT 10;
```

### Connection Pool Metrics

Key metrics to monitor:
- `pool.checked_out`: Active connections in use
- `pool.overflow`: Additional connections beyond pool_size
- `pool.checked_in`: Available connections

Alert thresholds:
- Warning: >80% pool capacity
- Critical: >95% pool capacity or timeout errors

---

## Backup & Recovery

### Backup Procedure

```bash
# PostgreSQL
pg_dump -U postgres -d smokeshop -F c -b -v -f backup.dump

# Restore
pg_restore -U postgres -d smokeshop -c backup.dump
```

### Point-in-Time Recovery (PostgreSQL)

1. Enable WAL archiving:
```sql
ALTER SYSTEM SET wal_level = replica;
ALTER SYSTEM SET archive_mode = on;
ALTER SYSTEM SET archive_command = 'cp %p /backup/wal/%f';
```

2. Restore to specific timestamp:
```bash
pg_restore -U postgres -d smokeshop --target-time="2024-01-01 12:00:00" backup.dump
```

---

## High-Risk Queries Requiring EXPLAIN ANALYZE Review

### Query 1: Order Creation with Inventory Lock
```python
# Location: app/crud/order.py:create_order()
# Risk: Locks multiple product rows, potential deadlock under high concurrency
# Expected: Sequential product locking, no table scans
EXPLAIN ANALYZE SELECT * FROM products WHERE id = $1 FOR UPDATE;
```

### Query 2: Product Search with ILIKE
```python
# Location: app/crud/product.py:search_products()
# Risk: Full table scan on name/description columns
# Expected: Index on name, description with trigram extension
EXPLAIN ANALYZE SELECT * FROM products 
WHERE name ILIKE '%search%' OR description ILIKE '%search%'
LIMIT 20;
```

### Query 3: Order History by User
```python
# Location: app/crud/order.py:get_user_orders()
# Risk: Missing composite index on (user_id, created_at)
# Expected: Index on user_id with ORDER BY created_at DESC
EXPLAIN ANALYZE SELECT * FROM orders 
WHERE user_id = $1 
ORDER BY created_at DESC 
LIMIT 50;
```

---

## Configuration Reference

### Connection Pool Settings
| Parameter | Value | Description |
|-----------|-------|-------------|
| pool_size | 10 | Base connections |
| max_overflow | 20 | Burst capacity |
| pool_timeout | 30s | Wait time for connection |
| pool_recycle | 1800s | Connection lifetime |
| pool_pre_ping | true | Health check on checkout |

### Session Timeouts
| Parameter | Value | Description |
|-----------|-------|-------------|
| statement_timeout | 30s | Max query execution time |
| lock_timeout | 10s | Max time waiting for lock |

---

## Rollback Procedures

### If Migration Fails Mid-Way

```bash
# Check migration status
alembic current
alembic history --verbose

# Downgrade to previous version
alembic downgrade -1
```

### If Application Writes Corrupt Data

1. Stop application
2. Identify affected records
3. Restore from backup or manually correct
4. Review application logic to prevent recurrence
