-- Master Database Initialization Script
-- =======================================
-- Run this to create and initialize all 7 feature databases

-- Create databases
\i scripts/sql/create_databases.sql

-- Initialize each database schema
\i scripts/sql/init_auth_db.sql
\i scripts/sql/init_checkout_db.sql
\i scripts/sql/init_integration_db.sql
\i scripts/sql/init_inventory_db.sql
\i scripts/sql/init_orders_db.sql
\i scripts/sql/init_performance_db.sql
\i scripts/sql/init_products_db.sql

\echo ''
\echo '========================================'
\echo '  ALL DATABASES CREATED SUCCESSFULLY!   '
\echo '========================================'
\echo ''
\echo 'Feature Databases:'
\echo '  1. auth_db       - User management & authentication'
\echo '  2. checkout_db   - Shopping cart & payments'
\echo '  3. integration_db - Webhooks & third-party APIs'
\echo '  4. inventory_db  - Stock & warehouse management'
\echo '  5. orders_db     - Order processing & fulfillment'
\echo '  6. performance_db - Analytics & metrics'
\echo '  7. products_db   - Product catalog'
\echo ''
\echo 'Users Created:'
\echo '  - velox_app     : Application user with full privileges'
\echo '  - fdw_reader    : Cross-database query user'
\echo ''
\echo 'Connection URLs:'
\echo '  postgresql://velox_app:velox_secure_password@localhost:5432/auth_db'
\echo '  postgresql://velox_app:velox_secure_password@localhost:5433/checkout_db'
\echo '  postgresql://velox_app:velox_secure_password@localhost:5434/integration_db'
\echo '  postgresql://velox_app:velox_secure_password@localhost:5435/inventory_db'
\echo '  postgresql://velox_app:velox_secure_password@localhost:5436/orders_db'
\echo '  postgresql://velox_app:velox_secure_password@localhost:5437/performance_db'
\echo '  postgresql://velox_app:velox_secure_password@localhost:5438/products_db'
\echo ''
