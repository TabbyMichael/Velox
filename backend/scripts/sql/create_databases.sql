-- Create Feature Databases for Velox Smoke Shop
-- =============================================
-- Run this script as postgres superuser to create all 7 feature databases

-- Connect to postgres database to create other databases
\c postgres

-- Create databases
CREATE DATABASE auth_db;
CREATE DATABASE checkout_db;
CREATE DATABASE integration_db;
CREATE DATABASE inventory_db;
CREATE DATABASE orders_db;
CREATE DATABASE performance_db;
CREATE DATABASE products_db;

-- Create application user
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'velox_app') THEN
        CREATE USER velox_app WITH PASSWORD 'velox_secure_password';
    END IF;
END
$$;

-- Grant privileges to application user
GRANT ALL PRIVILEGES ON DATABASE auth_db TO velox_app;
GRANT ALL PRIVILEGES ON DATABASE checkout_db TO velox_app;
GRANT ALL PRIVILEGES ON DATABASE integration_db TO velox_app;
GRANT ALL PRIVILEGES ON DATABASE inventory_db TO velox_app;
GRANT ALL PRIVILEGES ON DATABASE orders_db TO velox_app;
GRANT ALL PRIVILEGES ON DATABASE performance_db TO velox_app;
GRANT ALL PRIVILEGES ON DATABASE products_db TO velox_app;

-- Create FDW user for cross-database queries
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'fdw_reader') THEN
        CREATE USER fdw_reader WITH PASSWORD 'fdw_secure_password';
    END IF;
END
$$;

-- Grant connect privileges
GRANT CONNECT ON DATABASE auth_db TO fdw_reader;
GRANT CONNECT ON DATABASE checkout_db TO fdw_reader;
GRANT CONNECT ON DATABASE integration_db TO fdw_reader;
GRANT CONNECT ON DATABASE inventory_db TO fdw_reader;
GRANT CONNECT ON DATABASE orders_db TO fdw_reader;
GRANT CONNECT ON DATABASE performance_db TO fdw_reader;
GRANT CONNECT ON DATABASE products_db TO fdw_reader;

\echo '✅ All 7 feature databases created successfully!'
\echo ''
\echo 'Databases:'
\echo '  - auth_db (Port: 5432)'
\echo '  - checkout_db (Port: 5433)'
\echo '  - integration_db (Port: 5434)'
\echo '  - inventory_db (Port: 5435)'
\echo '  - orders_db (Port: 5436)'
\echo '  - performance_db (Port: 5437)'
\echo '  - products_db (Port: 5438)'
\echo ''
\echo 'Users created:'
\echo '  - velox_app (application user)'
\echo '  - fdw_reader (cross-database queries)'
