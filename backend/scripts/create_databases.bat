@echo off
REM Windows Batch Script to Create PostgreSQL Databases
REM ==================================================

echo.
echo ============================================
echo   Velox Feature Database Creator (Windows)
echo ============================================
echo.

REM Check if psql is available
where psql >nul 2>nul
if %errorlevel% neq 0 (
    echo ERROR: psql command not found!
    echo Please install PostgreSQL and add it to PATH
    exit /b 1
)

REM Default configuration
set HOST=localhost
set PORT=5432
set SUPERUSER=postgres
set SUPERUSER_PASSWORD=postgres
set APP_USER=velox_app
set APP_PASSWORD=velox_secure_password

REM Parse arguments
:parse_args
if "%~1"=="" goto :done_args
if "%~1"=="--host" (
    set HOST=%~2
    shift
    shift
    goto :parse_args
)
if "%~1"=="--port" (
    set PORT=%~2
    shift
    shift
    goto :parse_args
)
if "%~1"=="--user" (
    set SUPERUSER=%~2
    shift
    shift
    goto :parse_args
)
if "%~1"=="--password" (
    set SUPERUSER_PASSWORD=%~2
    shift
    shift
    goto :parse_args
)
shift
goto :parse_args
:done_args

echo Configuration:
echo   Host: %HOST%
echo   Port: %PORT%
echo   Superuser: %SUPERUSER%
echo.

REM Create application user
echo Creating application user: %APP_USER%...
set PGPASSWORD=%SUPERUSER_PASSWORD%
psql -h %HOST% -p %PORT% -U %SUPERUSER% -d postgres -c "
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '%APP_USER%') THEN
        CREATE USER %APP_USER% WITH PASSWORD '%APP_PASSWORD%';
    END IF;
END
$$;
"

if %errorlevel% neq 0 (
    echo Failed to create application user
    exit /b 1
)

echo ✅ User created
echo.

REM Create databases
set DATABASES=auth_db checkout_db integration_db inventory_db orders_db performance_db products_db

for %%D in (%DATABASES%) do (
    echo Creating database: %%D...
    
    psql -h %HOST% -p %PORT% -U %SUPERUSER% -d postgres -c "CREATE DATABASE %%D;"
    
    if %errorlevel% equ 0 (
        echo ✅ Created
    ) else (
        echo ⚠️  May already exist
    )
    
    REM Grant privileges
    psql -h %HOST% -p %PORT% -U %SUPERUSER% -d postgres -c "GRANT ALL PRIVILEGES ON DATABASE %%D TO %APP_USER%;" >nul 2>nul
)

echo.
echo ============================================
echo   DATABASES CREATED SUCCESSFULLY!
echo ============================================
echo.
echo Connection URLs:
echo.
echo Auth Database:
echo   postgresql://%APP_USER%:%APP_PASSWORD%@%HOST%:5432/auth_db
echo.
echo Checkout Database:
echo   postgresql://%APP_USER%:%APP_PASSWORD%@%HOST%:5433/checkout_db
echo.
echo Integration Database:
echo   postgresql://%APP_USER%:%APP_PASSWORD%@%HOST%:5434/integration_db
echo.
echo Inventory Database:
echo   postgresql://%APP_USER%:%APP_PASSWORD%@%HOST%:5435/inventory_db
echo.
echo Orders Database:
echo   postgresql://%APP_USER%:%APP_PASSWORD%@%HOST%:5436/orders_db
echo.
echo Performance Database:
echo   postgresql://%APP_USER%:%APP_PASSWORD%@%HOST%:5437/performance_db
echo.
echo Products Database:
echo   postgresql://%APP_USER%:%APP_PASSWORD%@%HOST%:5438/products_db
echo.

REM Initialize schemas
echo.
echo Do you want to initialize database schemas now? (Y/N)
set /p INIT_SCHEMAS=

if /I "%INIT_SCHEMAS%"=="Y" (
    echo.
    echo Initializing schemas...
    
    for %%D in (%DATABASES%) do (
        echo   %%D...
        
        set SQL_FILE=scripts\sql\init_%%D.sql
        if exist "!SQL_FILE!" (
            set PGPASSWORD=%SUPERUSER_PASSWORD%
            psql -h %HOST% -p %PORT% -U %SUPERUSER% -d %%D -f "!SQL_FILE!"
        ) else (
            echo     ⚠️  SQL file not found: !SQL_FILE!
        )
    )
    
    echo.
    echo ✅ Schemas initialized
)

echo.
echo ============================================
echo   SETUP COMPLETE!
echo ============================================
echo.

endlocal
