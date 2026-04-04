#!/bin/bash

# Enterprise-grade test runner script
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEST_RESULTS_DIR="$PROJECT_ROOT/test-results"
COVERAGE_DIR="$PROJECT_ROOT/coverage"
REPORTS_DIR="$PROJECT_ROOT/test-reports"

# Create directories
mkdir -p "$TEST_RESULTS_DIR"
mkdir -p "$COVERAGE_DIR"
mkdir -p "$REPORTS_DIR"

echo -e "${BLUE}🧪 Enterprise Test Suite Runner${NC}"
echo -e "${BLUE}===================================${NC}"

# Function to run tests with proper setup
run_tests() {
    local test_type=$1
    local marker=$2
    local parallel=$3
    
    echo -e "${YELLOW}Running $test_type tests...${NC}"
    
    # Set up environment
    export PYTHONPATH="$PROJECT_ROOT:$PYTHONPATH"
    export DATABASE_URL="sqlite:///./test.db"
    
    # Run tests
    if [ "$parallel" = "true" ]; then
        pytest -n auto \
            -m "$marker" \
            --dist=loadscope \
            --maxprocesses=4 \
            --junitxml="$TEST_RESULTS_DIR/${test_type,,}-junit.xml" \
            --html="$REPORTS_DIR/${test_type,,}.html" \
            --self-contained-html
    else
        pytest -m "$marker" \
            --junitxml="$TEST_RESULTS_DIR/${test_type,,}-junit.xml" \
            --html="$REPORTS_DIR/${test_type,,}.html" \
            --self-contained-html
    fi
    
    local exit_code=$?
    
    if [ $exit_code -eq 0 ]; then
        echo -e "${GREEN}✅ $test_type tests passed${NC}"
    else
        echo -e "${RED}❌ $test_type tests failed${NC}"
    fi
    
    return $exit_code
}

# Function to run coverage
run_coverage() {
    echo -e "${YELLOW}Running coverage analysis...${NC}"
    
    pytest --cov=app \
           --cov-report=html:"$COVERAGE_DIR" \
           --cov-report=xml:"$COVERAGE_DIR/coverage.xml" \
           --cov-report=term-missing \
           --cov-fail-under=80 \
           --junitxml="$TEST_RESULTS_DIR/coverage-junit.xml"
    
    local exit_code=$?
    
    echo -e "${BLUE}📊 Coverage report generated: $COVERAGE_DIR/index.html${NC}"
    
    return $exit_code
}

# Function to run performance tests
run_performance_tests() {
    echo -e "${YELLOW}Running performance tests...${NC}"
    
    # Run with memory profiling
    mprof run --include-children \
        pytest -m "performance" \
        --benchmark-only \
        --benchmark-json="$TEST_RESULTS_DIR/performance.json" \
        --benchmark-sort=mean \
        --benchmark-group-by="group"
    
    local exit_code=$?
    
    # Generate performance report
    pytest-benchmark "$TEST_RESULTS_DIR/performance.json" \
        --sort=mean \
        --histogram \
        --output="$REPORTS_DIR/performance.html"
    
    echo -e "${BLUE}⚡ Performance report generated: $REPORTS_DIR/performance.html${NC}"
    
    return $exit_code
}

# Function to run smoke tests
run_smoke_tests() {
    echo -e "${YELLOW}Running smoke tests (critical path)...${NC}"
    
    pytest -m "smoke" \
           --maxfail=1 \
           --tb=short \
           -v \
           --junitxml="$TEST_RESULTS_DIR/smoke-junit.xml"
    
    local exit_code=$?
    
    if [ $exit_code -eq 0 ]; then
        echo -e "${GREEN}✅ Smoke tests passed${NC}"
    else
        echo -e "${RED}❌ Smoke tests failed${NC}"
    fi
    
    return $exit_code
}

# Function to clean up test artifacts
cleanup() {
    echo -e "${YELLOW}Cleaning up test artifacts...${NC}"
    
    # Remove test database
    rm -f "$PROJECT_ROOT/test.db"
    
    # Remove pytest cache
    find "$PROJECT_ROOT" -name "*.pyc" -delete
    find "$PROJECT_ROOT" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
    find "$PROJECT_ROOT" -name ".pytest_cache" -type d -exec rm -rf {} + 2>/dev/null || true
    
    echo -e "${GREEN}✅ Cleanup completed${NC}"
}

# Function to check code quality
check_code_quality() {
    echo -e "${YELLOW}Running code quality checks...${NC}"
    
    # Run flake8
    echo -e "${BLUE}Running flake8...${NC}"
    flake8 app/ --count --select=E9,F63,F7,F82 --show-source --statistics
    flake8_exit_code=$?
    
    # Run black (check only)
    echo -e "${BLUE}Running black (format check)...${NC}"
    black --check app/ tests/
    black_exit_code=$?
    
    # Run isort (check only)
    echo -e "${BLUE}Running isort (import check)...${NC}"
    isort --check-only app/ tests/
    isort_exit_code=$?
    
    local total_exit_code=$((flake8_exit_code + black_exit_code + isort_exit_code))
    
    if [ $total_exit_code -eq 0 ]; then
        echo -e "${GREEN}✅ Code quality checks passed${NC}"
    else
        echo -e "${RED}❌ Code quality checks failed${NC}"
    fi
    
    return $total_exit_code
}

# Function to generate test report
generate_report() {
    echo -e "${YELLOW}Generating comprehensive test report...${NC}"
    
    # Create summary
    cat > "$REPORTS_DIR/test-summary.md" << EOF
# Test Execution Summary

## Test Results
- **Unit Tests**: $(grep -c "passed" "$TEST_RESULTS_DIR/unit-junit.xml" 2>/dev/null || echo "0") passed
- **Integration Tests**: $(grep -c "passed" "$TEST_RESULTS_DIR/integration-junit.xml" 2>/dev/null || echo "0") passed
- **Performance Tests**: $(grep -c "passed" "$TEST_RESULTS_DIR/performance-junit.xml" 2>/dev/null || echo "0") passed
- **Smoke Tests**: $(grep -c "passed" "$TEST_RESULTS_DIR/smoke-junit.xml" 2>/dev/null || echo "0") passed

## Coverage
- **Coverage Report**: See $COVERAGE_DIR/index.html
- **Coverage XML**: $COVERAGE_DIR/coverage.xml

## Performance
- **Performance Report**: $REPORTS_DIR/performance.html
- **Performance Data**: $TEST_RESULTS_DIR/performance.json

## Detailed Reports
- **Unit Tests**: $REPORTS_DIR/unit.html
- **Integration Tests**: $REPORTS_DIR/integration.html
- **Performance Tests**: $REPORTS_DIR/performance.html
- **Smoke Tests**: $REPORTS_DIR/smoke.html

Generated on: $(date)
EOF
    
    echo -e "${GREEN}📋 Test summary generated: $REPORTS_DIR/test-summary.md${NC}"
}

# Main execution
main() {
    local test_type=${1:-"all"}
    local exit_code=0
    
    case $test_type in
        "unit")
            run_tests "Unit" "unit" "true"
            exit_code=$?
            ;;
        "integration")
            run_tests "Integration" "integration" "false"
            exit_code=$?
            ;;
        "performance")
            run_performance_tests
            exit_code=$?
            ;;
        "smoke")
            run_smoke_tests
            exit_code=$?
            ;;
        "coverage")
            run_coverage
            exit_code=$?
            ;;
        "quality")
            check_code_quality
            exit_code=$?
            ;;
        "clean")
            cleanup
            exit_code=0
            ;;
        "all")
            echo -e "${BLUE}🚀 Running complete test suite...${NC}"
            
            # Run smoke tests first
            run_smoke_tests
            smoke_exit_code=$?
            
            if [ $smoke_exit_code -eq 0 ]; then
                # Run unit tests
                run_tests "Unit" "unit" "true"
                unit_exit_code=$?
                
                # Run integration tests
                run_tests "Integration" "integration" "false"
                integration_exit_code=$?
                
                # Run performance tests
                run_performance_tests
                performance_exit_code=$?
                
                # Run coverage
                run_coverage
                coverage_exit_code=$?
                
                # Generate report
                generate_report
                
                # Calculate overall exit code
                exit_code=$((smoke_exit_code + unit_exit_code + integration_exit_code + performance_exit_code + coverage_exit_code))
            else
                echo -e "${RED}🚨 Smoke tests failed, skipping other tests${NC}"
                exit_code=$smoke_exit_code
            fi
            ;;
        *)
            echo -e "${YELLOW}Usage: $0 [unit|integration|performance|smoke|coverage|quality|clean|all]${NC}"
            exit_code=1
            ;;
    esac
    
    # Cleanup if requested
    if [ "$test_type" = "all" ] || [ "$test_type" = "clean" ]; then
        cleanup
    fi
    
    if [ $exit_code -eq 0 ]; then
        echo -e "${GREEN}🎉 All tests completed successfully!${NC}"
    else
        echo -e "${RED}❌ Some tests failed. Check the reports for details.${NC}"
    fi
    
    exit $exit_code
}

# Run main function with all arguments
main "$@"
