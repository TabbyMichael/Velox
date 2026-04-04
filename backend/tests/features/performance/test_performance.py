"""
Performance and load tests
"""
import pytest
import asyncio
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.product import Product, ProductStatus
from app.models.user import User, UserRole, UserStatus
from app.core.security import get_password_hash, create_access_token, create_refresh_token


class TestPerformance:
    """Test application performance under various loads."""
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_concurrent_user_registrations(self, client: TestClient, db_session: Session):
        """Test performance with concurrent user registrations."""
        num_users = 50
        
        def register_user(user_id):
            user_data = {
                "email": f"perfuser{user_id}@example.com",
                "password": "StrongPassword123!",
                "first_name": "Performance",
                "last_name": f"User{user_id}",
                "phone": f"+1234567890{user_id}"
            }
            
            start_time = time.time()
            response = client.post("/api/v1/auth/register", json=user_data)
            end_time = time.time()
            
            return {
                "user_id": user_id,
                "status_code": response.status_code,
                "duration": end_time - start_time,
                "success": response.status_code == 200
            }
        
        # Run concurrent registrations
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(register_user, i) for i in range(num_users)]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_registrations = [r for r in results if r["success"]]
        avg_duration = sum(r["duration"] for r in results) / len(results)
        max_duration = max(r["duration"] for r in results)
        
        assert len(successful_registrations) >= num_users * 0.95  # At least 95% success rate
        assert avg_duration < 2.0  # Average should be under 2 seconds
        assert max_duration < 5.0  # Max should be under 5 seconds
        
        print(f"Registration Performance:")
        print(f"  Success Rate: {len(successful_registrations)}/{num_users} ({len(successful_registrations)/num_users*100:.1f}%)")
        print(f"  Average Duration: {avg_duration:.3f}s")
        print(f"  Max Duration: {max_duration:.3f}s")
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_concurrent_logins(self, client: TestClient, test_users: list):
        """Test performance with concurrent logins."""
        def login_user(user):
            login_data = {
                "email": user.email,
                "password": "password123"
            }
            
            start_time = time.time()
            response = client.post("/api/v1/auth/login", json=login_data)
            end_time = time.time()
            
            return {
                "user_id": user.id,
                "status_code": response.status_code,
                "duration": end_time - start_time,
                "success": response.status_code == 200
            }
        
        # Run concurrent logins
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(login_user, user) for user in test_users[:20]]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_logins = [r for r in results if r["success"]]
        avg_duration = sum(r["duration"] for r in results) / len(results)
        max_duration = max(r["duration"] for r in results)
        
        assert len(successful_logins) >= len(test_users) * 0.9  # At least 90% success rate
        assert avg_duration < 1.0  # Average should be under 1 second
        assert max_duration < 3.0  # Max should be under 3 seconds
        
        print(f"Login Performance:")
        print(f"  Success Rate: {len(successful_logins)}/{len(test_users)} ({len(successful_logins)/len(test_users)*100:.1f}%)")
        print(f"  Average Duration: {avg_duration:.3f}s")
        print(f"  Max Duration: {max_duration:.3f}s")
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_product_search_performance(self, client: TestClient, large_product_dataset: list):
        """Test product search performance with large dataset."""
        search_queries = ["test", "product", "item", "smoke", "shop"]
        
        def search_products(query):
            start_time = time.time()
            response = client.get(f"/api/v1/products/search?query={query}")
            end_time = time.time()
            
            return {
                "query": query,
                "status_code": response.status_code,
                "duration": end_time - start_time,
                "result_count": len(response.json()) if response.status_code == 200 else 0
            }
        
        # Run concurrent searches
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(search_products, query) for query in search_queries * 4]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_searches = [r for r in results if r["status_code"] == 200]
        avg_duration = sum(r["duration"] for r in successful_searches) / len(successful_searches)
        max_duration = max(r["duration"] for r in successful_searches)
        
        assert len(successful_searches) == len(results)  # All searches should succeed
        assert avg_duration < 0.5  # Average should be under 500ms
        assert max_duration < 1.0  # Max should be under 1 second
        
        print(f"Search Performance:")
        print(f"  Total Searches: {len(results)}")
        print(f"  Average Duration: {avg_duration:.3f}s")
        print(f"  Max Duration: {max_duration:.3f}s")
        print(f"  Avg Results per Search: {sum(r['result_count'] for r in successful_searches) / len(successful_searches):.1f}")
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_checkout_performance(self, client: TestClient, auth_headers_list: list, test_product: Product):
        """Test checkout performance with multiple users."""
        def initiate_checkout(auth_headers):
            order_data = {
                "customer_email": f"checkoutuser{time.time()}@example.com",
                "shipping_address": '{"street": "123 Test St", "city": "Test City", "state": "TS", "zip": "12345"}',
                "shipping_method": "standard",
                "shipping_cost": 5.99,
                "order_items": [
                    {
                        "product_id": test_product.id,
                        "quantity": 1,
                        "price": float(test_product.price)
                    }
                ]
            }
            
            start_time = time.time()
            response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
            end_time = time.time()
            
            return {
                "status_code": response.status_code,
                "duration": end_time - start_time,
                "success": response.status_code == 200
            }
        
        # Run concurrent checkouts
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(initiate_checkout, headers) for headers in auth_headers_list[:10]]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_checkouts = [r for r in results if r["success"]]
        avg_duration = sum(r["duration"] for r in successful_checkouts) / len(successful_checkouts)
        max_duration = max(r["duration"] for r in successful_checkouts)
        
        assert len(successful_checkouts) >= len(auth_headers_list) * 0.8  # At least 80% success rate
        assert avg_duration < 3.0  # Average should be under 3 seconds
        assert max_duration < 8.0  # Max should be under 8 seconds
        
        print(f"Checkout Performance:")
        print(f"  Success Rate: {len(successful_checkouts)}/{len(auth_headers_list)} ({len(successful_checkouts)/len(auth_headers_list)*100:.1f}%)")
        print(f"  Average Duration: {avg_duration:.3f}s")
        print(f"  Max Duration: {max_duration:.3f}s")
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_database_query_performance(self, client: TestClient, admin_auth_headers: dict, large_order_dataset: list):
        """Test database query performance with large order dataset."""
        queries = [
            "/api/v1/admin/orders",
            "/api/v1/admin/orders?status=pending",
            "/api/v1/admin/orders?limit=50",
            "/api/v1/admin/users/statistics"
        ]
        
        def execute_query(query):
            start_time = time.time()
            response = client.get(query, headers=admin_auth_headers)
            end_time = time.time()
            
            return {
                "query": query,
                "status_code": response.status_code,
                "duration": end_time - start_time,
                "result_count": len(response.json()) if isinstance(response.json(), list) else 1
            }
        
        # Run queries
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(execute_query, query) for query in queries * 3]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_queries = [r for r in results if r["status_code"] == 200]
        avg_duration = sum(r["duration"] for r in successful_queries) / len(successful_queries)
        max_duration = max(r["duration"] for r in successful_queries)
        
        assert len(successful_queries) == len(results)  # All queries should succeed
        assert avg_duration < 2.0  # Average should be under 2 seconds
        assert max_duration < 5.0  # Max should be under 5 seconds
        
        print(f"Database Query Performance:")
        print(f"  Total Queries: {len(results)}")
        print(f"  Average Duration: {avg_duration:.3f}s")
        print(f"  Max Duration: {max_duration:.3f}s")


class TestLoadTesting:
    """Test application behavior under sustained load."""
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_sustained_load(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test application under sustained load."""
        duration_seconds = 30
        requests_per_second = 10
        total_requests = duration_seconds * requests_per_second
        
        def make_request(request_id):
            order_data = {
                "customer_email": f"loaduser{request_id}@example.com",
                "shipping_address": '{"street": "123 Test St"}',
                "shipping_method": "standard",
                "shipping_cost": 5.99,
                "order_items": [
                    {
                        "product_id": test_product.id,
                        "quantity": 1,
                        "price": float(test_product.price)
                    }
                ]
            }
            
            start_time = time.time()
            response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
            end_time = time.time()
            
            return {
                "request_id": request_id,
                "status_code": response.status_code,
                "duration": end_time - start_time,
                "success": response.status_code == 200,
                "timestamp": start_time
            }
        
        # Generate sustained load
        results = []
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = []
            
            for i in range(total_requests):
                # Calculate delay to maintain requests per second
                delay = i / requests_per_second
                future = executor.submit(make_request, i)
                futures.append((future, delay))
            
            # Collect results with timing
            for future, delay in futures:
                # Wait until it's time to make this request
                current_time = time.time() - start_time
                if current_time < delay:
                    time.sleep(delay - current_time)
                
                result = future.result()
                results.append(result)
        
        # Analyze sustained load results
        successful_requests = [r for r in results if r["success"]]
        durations = [r["duration"] for r in successful_requests]
        
        if durations:
            avg_duration = sum(durations) / len(durations)
            p95_duration = sorted(durations)[int(len(durations) * 0.95)]
            p99_duration = sorted(durations)[int(len(durations) * 0.99)]
        else:
            avg_duration = p95_duration = p99_duration = 0
        
        actual_duration = time.time() - start_time
        actual_rps = len(results) / actual_duration
        
        assert len(successful_requests) >= total_requests * 0.9  # At least 90% success rate
        assert avg_duration < 5.0  # Average under 5 seconds
        assert p95_duration < 10.0  # 95th percentile under 10 seconds
        assert actual_rps >= requests_per_second * 0.8  # At least 80% of target RPS
        
        print(f"Sustained Load Test Results:")
        print(f"  Duration: {actual_duration:.1f}s (target: {duration_seconds}s)")
        print(f"  Target RPS: {requests_per_second}, Actual RPS: {actual_rps:.1f}")
        print(f"  Success Rate: {len(successful_requests)}/{total_requests} ({len(successful_requests)/total_requests*100:.1f}%)")
        print(f"  Avg Duration: {avg_duration:.3f}s")
        print(f"  95th Percentile: {p95_duration:.3f}s")
        print(f"  99th Percentile: {p99_duration:.3f}s")
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_memory_usage_under_load(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test memory usage doesn't grow significantly under load."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        def make_request():
            order_data = {
                "customer_email": f"memorytest{time.time()}@example.com",
                "shipping_address": '{"street": "123 Test St"}',
                "shipping_method": "standard",
                "shipping_cost": 5.99,
                "order_items": [
                    {
                        "product_id": test_product.id,
                        "quantity": 1,
                        "price": float(test_product.price)
                    }
                ]
            }
            
            return client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        
        # Make many requests
        num_requests = 100
        for i in range(num_requests):
            make_request()
            
            # Check memory every 20 requests
            if i % 20 == 0:
                current_memory = process.memory_info().rss / 1024 / 1024  # MB
                memory_growth = current_memory - initial_memory
                
                # Memory shouldn't grow more than 50MB
                assert memory_growth < 50, f"Memory grew by {memory_growth:.1f}MB after {i+1} requests"
        
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        total_growth = final_memory - initial_memory
        
        print(f"Memory Usage Test:")
        print(f"  Initial Memory: {initial_memory:.1f}MB")
        print(f"  Final Memory: {final_memory:.1f}MB")
        print(f"  Total Growth: {total_growth:.1f}MB")
        print(f"  Growth per Request: {total_growth/num_requests:.2f}MB")
        
        assert total_growth < 100, f"Memory grew by {total_growth:.1f}MB over {num_requests} requests"
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_database_connection_pool_under_load(self, client: TestClient, auth_headers_list: list, test_product: Product):
        """Test database connection pool doesn't exhaust under load."""
        def make_request(auth_headers):
            order_data = {
                "customer_email": f"pooltest{time.time()}@example.com",
                "shipping_address": '{"street": "123 Test St"}',
                "shipping_method": "standard",
                "shipping_cost": 5.99,
                "order_items": [
                    {
                        "product_id": test_product.id,
                        "quantity": 1,
                        "price": float(test_product.price)
                    }
                ]
            }
            
            return client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        
        # Make many concurrent requests
        num_concurrent = 50
        with ThreadPoolExecutor(max_workers=num_concurrent) as executor:
            futures = [executor.submit(make_request, headers) for headers in auth_headers_list[:num_concurrent]]
            results = [future.result() for future in as_completed(futures)]
        
        # Analyze results
        successful_requests = [r for r in results if r.status_code == 200]
        connection_errors = [r for r in results if r.status_code >= 500]
        
        # Should have minimal connection errors
        assert len(connection_errors) <= len(results) * 0.1  # Less than 10% connection errors
        assert len(successful_requests) >= len(results) * 0.8  # At least 80% success rate
        
        print(f"Connection Pool Test:")
        print(f"  Concurrent Requests: {num_concurrent}")
        print(f"  Successful: {len(successful_requests)}")
        print(f"  Connection Errors: {len(connection_errors)}")
        print(f"  Success Rate: {len(successful_requests)/len(results)*100:.1f}%")


class TestStressTesting:
    """Test application behavior under extreme stress."""
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_burst_load(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test application under sudden burst load."""
        burst_size = 100
        
        def make_request(request_id):
            order_data = {
                "customer_email": f"burstuser{request_id}@example.com",
                "shipping_address": '{"street": "123 Test St"}',
                "shipping_method": "standard",
                "shipping_cost": 5.99,
                "order_items": [
                    {
                        "product_id": test_product.id,
                        "quantity": 1,
                        "price": float(test_product.price)
                    }
                ]
            }
            
            start_time = time.time()
            response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
            end_time = time.time()
            
            return {
                "request_id": request_id,
                "status_code": response.status_code,
                "duration": end_time - start_time,
                "success": response.status_code == 200
            }
        
        # Execute burst
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=50) as executor:
            futures = [executor.submit(make_request, i) for i in range(burst_size)]
            results = [future.result() for future in as_completed(futures)]
        
        end_time = time.time()
        burst_duration = end_time - start_time
        
        # Analyze burst results
        successful_requests = [r for r in results if r["success"]]
        failed_requests = [r for r in results if not r["success"]]
        
        if successful_requests:
            avg_duration = sum(r["duration"] for r in successful_requests) / len(successful_requests)
            max_duration = max(r["duration"] for r in successful_requests)
        else:
            avg_duration = max_duration = 0
        
        burst_rps = burst_size / burst_duration
        
        print(f"Burst Load Test Results:")
        print(f"  Burst Size: {burst_size}")
        print(f"  Duration: {burst_duration:.3f}s")
        print(f"  Burst RPS: {burst_rps:.1f}")
        print(f"  Success Rate: {len(successful_requests)}/{burst_size} ({len(successful_requests)/burst_size*100:.1f}%)")
        print(f"  Avg Duration: {avg_duration:.3f}s")
        print(f"  Max Duration: {max_duration:.3f}s")
        
        # Application should handle burst reasonably well
        assert len(successful_requests) >= burst_size * 0.7  # At least 70% success rate
        assert burst_rps > 20  # Should handle at least 20 RPS during burst
    
    @pytest.mark.slow
    @pytest.mark.performance
    def test_resource_exhaustion(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test application behavior when resources are exhausted."""
        # This test attempts to exhaust various resources
        
        # Test with very large payload
        large_order_data = {
            "customer_email": "large@example.com",
            "shipping_address": '{"street": "' + 'A' * 10000 + '"}',  # Very long address
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 1,
                    "price": float(test_product.price)
                }
            ] * 100  # Many items
        }
        
        response = client.post("/api/v1/checkout/initiate", json=large_order_data, headers=auth_headers)
        
        # Should handle gracefully (either accept or reject with proper error)
        assert response.status_code in [200, 400, 413, 422]  # Valid error codes
        
        # Test with many concurrent connections
        def make_request():
            order_data = {
                "customer_email": f"exhaust{time.time()}@example.com",
                "shipping_address": '{"street": "123 Test St"}',
                "shipping_method": "standard",
                "shipping_cost": 5.99,
                "order_items": [
                    {
                        "product_id": test_product.id,
                        "quantity": 1,
                        "price": float(test_product.price)
                    }
                ]
            }
            
            return client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        
        # Make many requests rapidly
        num_requests = 200
        with ThreadPoolExecutor(max_workers=100) as executor:
            futures = [executor.submit(make_request) for _ in range(num_requests)]
            results = [future.result() for future in as_completed(futures)]
        
        # Should handle resource exhaustion gracefully
        server_errors = [r for r in results if r.status_code >= 500]
        client_errors = [r for r in results if 400 <= r.status_code < 500]
        
        # Should have more client errors than server errors (graceful handling)
        assert len(client_errors) >= len(server_errors)
        
        print(f"Resource Exhaustion Test:")
        print(f"  Total Requests: {num_requests}")
        print(f"  Server Errors (5xx): {len(server_errors)}")
        print(f"  Client Errors (4xx): {len(client_errors)}")
        print(f"  Success Rate: {(num_requests - len(server_errors) - len(client_errors))/num_requests*100:.1f}%")


# Fixtures for performance tests
@pytest.fixture
def test_users(db_session: Session):
    """Create multiple test users for performance testing."""
    users = []
    for i in range(25):
        user = User(
            email=f"perfuser{i}@example.com",
            password=get_password_hash("password123"),
            first_name="Performance",
            last_name=f"User{i}",
            status=UserStatus.ACTIVE,
            role=UserRole.CUSTOMER
        )
        db_session.add(user)
        users.append(user)
    db_session.commit()
    return users


@pytest.fixture
def auth_headers_list(test_users: list):
    """Create auth headers for multiple users."""
    headers_list = []
    for user in test_users:
        access_token = create_access_token(subject=user.id)
        refresh_token = create_refresh_token(subject=user.id)
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-Refresh-Token": refresh_token
        }
        headers_list.append(headers)
    return headers_list


@pytest.fixture
def large_product_dataset(db_session: Session, test_category: Category):
    """Create large dataset of products for performance testing."""
    products = []
    for i in range(100):
        product = Product(
            name=f"Performance Product {i}",
            description=f"Product {i} for performance testing",
            sku=f"PERF-{i:03d}",
            price=10.99 + (i % 50),
            stock_quantity=100 + (i % 200),
            track_inventory=True,
            category_id=test_category.id,
            status=ProductStatus.ACTIVE
        )
        db_session.add(product)
        products.append(product)
    db_session.commit()
    return products


@pytest.fixture
def large_order_dataset(db_session: Session, test_helper):
    """Create large dataset of orders for performance testing."""
    orders = []
    for i in range(200):
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        orders.append(order)
    return orders
