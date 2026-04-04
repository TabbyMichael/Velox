"""
Product and category management tests
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.product import Product, ProductStatus
from app.models.category import Category


class TestCategories:
    """Test category management endpoints."""
    
    @pytest.mark.unit
    def test_create_category_success(self, client: TestClient, admin_auth_headers: dict):
        """Test successful category creation."""
        category_data = {
            "name": "Electronics",
            "description": "Electronic devices and accessories",
            "slug": "electronics",
            "is_active": True,
            "sort_order": 1
        }
        
        response = client.post("/api/v1/categories", json=category_data, headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["name"] == category_data["name"]
        assert data["description"] == category_data["description"]
        assert data["slug"] == category_data["slug"]
        assert data["is_active"] is True
        assert data["sort_order"] == 1
        assert "id" in data
        assert "created_at" in data
    
    @pytest.mark.unit
    def test_create_category_duplicate_name(self, client: TestClient, admin_auth_headers: dict, test_category: Category):
        """Test creating category with duplicate name fails."""
        category_data = {
            "name": test_category.name,
            "description": "Duplicate category",
            "slug": "different-slug"
        }
        
        response = client.post("/api/v1/categories", json=category_data, headers=admin_auth_headers)
        
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"]
    
    @pytest.mark.unit
    def test_create_category_regular_user_forbidden(self, client: TestClient, auth_headers: dict):
        """Test creating category as regular user fails."""
        category_data = {
            "name": "Forbidden",
            "description": "Should not be created",
            "slug": "forbidden"
        }
        
        response = client.post("/api/v1/categories", json=category_data, headers=auth_headers)
        
        assert response.status_code == 404  # Endpoint doesn't exist for regular users
    
    @pytest.mark.unit
    def test_get_categories_list(self, client: TestClient, test_category: Category):
        """Test getting categories list."""
        response = client.get("/api/v1/categories")
        data = response.json()
        
        assert response.status_code == 200
        assert isinstance(data, list)
        assert len(data) >= 1
        
        # Find our test category
        category_ids = [cat["id"] for cat in data]
        assert test_category.id in category_ids
    
    @pytest.mark.unit
    def test_get_categories_list_with_pagination(self, client: TestClient, db_session: Session):
        """Test categories list pagination."""
        # Create multiple categories
        categories = []
        for i in range(5):
            category = Category(
                name=f"Category {i}",
                description=f"Description {i}",
                slug=f"category-{i}",
                is_active=True,
                sort_order=i
            )
            db_session.add(category)
            categories.append(category)
        db_session.commit()
        
        # Test pagination
        response = client.get("/api/v1/categories?skip=2&limit=2")
        data = response.json()
        
        assert response.status_code == 200
        assert len(data) == 2
    
    @pytest.mark.unit
    def test_get_categories_list_active_only(self, client: TestClient, db_session: Session):
        """Test getting only active categories."""
        # Create active and inactive categories
        active_category = Category(
            name="Active Category",
            description="Active",
            slug="active",
            is_active=True,
            sort_order=0
        )
        inactive_category = Category(
            name="Inactive Category",
            description="Inactive",
            slug="inactive",
            is_active=False,
            sort_order=1
        )
        db_session.add_all([active_category, inactive_category])
        db_session.commit()
        
        # Should only return active categories
        response = client.get("/api/v1/categories")
        data = response.json()
        
        assert response.status_code == 200
        category_names = [cat["name"] for cat in data]
        assert "Active Category" in category_names
        assert "Inactive Category" not in category_names
    
    @pytest.mark.unit
    def test_get_category_detail_success(self, client: TestClient, test_category: Category):
        """Test getting category details."""
        response = client.get(f"/api/v1/categories/{test_category.id}")
        data = response.json()
        
        assert response.status_code == 200
        assert data["id"] == test_category.id
        assert data["name"] == test_category.name
        assert data["description"] == test_category.description
        assert data["slug"] == test_category.slug
        assert data["is_active"] is True
    
    @pytest.mark.unit
    def test_get_category_detail_not_found(self, client: TestClient):
        """Test getting non-existent category fails."""
        response = client.get("/api/v1/categories/99999")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    @pytest.mark.unit
    def test_update_category_success(self, client: TestClient, admin_auth_headers: dict, test_category: Category):
        """Test successful category update."""
        update_data = {
            "name": "Updated Category",
            "description": "Updated description",
            "sort_order": 10
        }
        
        response = client.put(f"/api/v1/categories/{test_category.id}", json=update_data, headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["name"] == update_data["name"]
        assert data["description"] == update_data["description"]
        assert data["sort_order"] == update_data["sort_order"]
        assert data["slug"] == test_category.slug  # Should remain unchanged
    
    @pytest.mark.unit
    def test_update_category_regular_user_forbidden(self, client: TestClient, auth_headers: dict, test_category: Category):
        """Test updating category as regular user fails."""
        update_data = {
            "name": "Forbidden Update"
        }
        
        response = client.put(f"/api/v1/categories/{test_category.id}", json=update_data, headers=auth_headers)
        
        assert response.status_code == 404
    
    @pytest.mark.unit
    def test_delete_category_success(self, client: TestClient, admin_auth_headers: dict, db_session: Session):
        """Test successful category deletion."""
        # Create a category to delete
        category = Category(
            name="To Delete",
            description="Will be deleted",
            slug="to-delete"
        )
        db_session.add(category)
        db_session.commit()
        
        response = client.delete(f"/api/v1/categories/{category.id}", headers=admin_auth_headers)
        
        assert response.status_code == 200
        assert "deleted successfully" in response.json()["message"]
        
        # Verify category is deleted
        deleted_category = db_session.query(Category).filter(Category.id == category.id).first()
        assert deleted_category is None
    
    @pytest.mark.unit
    def test_delete_category_with_products(self, client: TestClient, admin_auth_headers: dict, test_category: Category, test_product: Product):
        """Test deleting category with associated products."""
        response = client.delete(f"/api/v1/categories/{test_category.id}", headers=admin_auth_headers)
        
        # Should succeed (products will have category_id set to NULL)
        assert response.status_code == 200


class TestProducts:
    """Test product management endpoints."""
    
    @pytest.mark.unit
    def test_create_product_success(self, client: TestClient, admin_auth_headers: dict, test_category: Category):
        """Test successful product creation."""
        product_data = {
            "name": "Test Product",
            "description": "A comprehensive test product",
            "sku": "TEST-001",
            "price": 29.99,
            "compare_at_price": 39.99,
            "stock_quantity": 100,
            "track_inventory": True,
            "allow_backorder": False,
            "low_stock_threshold": 5,
            "weight": 500.5,
            "dimensions": '{"length": 10, "width": 5, "height": 3}',
            "status": "active",
            "is_featured": False,
            "requires_age_verification": True,
            "slug": "test-product-1",
            "meta_title": "Test Product - Best Deals",
            "meta_description": "Best test product ever",
            "category_id": test_category.id
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["name"] == product_data["name"]
        assert data["description"] == product_data["description"]
        assert data["sku"] == product_data["sku"]
        assert float(data["price"]) == product_data["price"]
        assert data["stock_quantity"] == product_data["stock_quantity"]
        assert data["track_inventory"] is True
        assert data["allow_backorder"] is False
        assert data["requires_age_verification"] is True
        assert data["category_id"] == test_category.id
    
    @pytest.mark.unit
    def test_create_product_duplicate_sku(self, client: TestClient, admin_auth_headers: dict, test_product: Product):
        """Test creating product with duplicate SKU fails."""
        product_data = {
            "name": "Different Product",
            "sku": test_product.sku,  # Duplicate SKU
            "price": 19.99,
            "stock_quantity": 50
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"]
    
    @pytest.mark.unit
    def test_create_product_negative_price(self, client: TestClient, admin_auth_headers: dict):
        """Test creating product with negative price fails."""
        product_data = {
            "name": "Invalid Product",
            "sku": "INVALID-001",
            "price": -10.99,
            "stock_quantity": 10
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.unit
    def test_create_product_negative_stock(self, client: TestClient, admin_auth_headers: dict):
        """Test creating product with negative stock fails."""
        product_data = {
            "name": "Invalid Product",
            "sku": "INVALID-002",
            "price": 10.99,
            "stock_quantity": -5
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.unit
    def test_create_product_regular_user_forbidden(self, client: TestClient, auth_headers: dict):
        """Test creating product as regular user fails."""
        product_data = {
            "name": "Forbidden Product",
            "sku": "FORBIDDEN-001",
            "price": 10.99,
            "stock_quantity": 10
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=auth_headers)
        
        assert response.status_code == 404
    
    @pytest.mark.unit
    def test_get_products_list(self, client: TestClient, test_product: Product):
        """Test getting products list."""
        response = client.get("/api/v1/products")
        data = response.json()
        
        assert response.status_code == 200
        assert isinstance(data, list)
        assert len(data) >= 1
        
        # Find our test product
        product_ids = [prod["id"] for prod in data]
        assert test_product.id in product_ids
    
    @pytest.mark.unit
    def test_get_products_list_with_pagination(self, client: TestClient, db_session: Session, test_category: Category):
        """Test products list pagination."""
        # Create multiple products
        products = []
        for i in range(5):
            product = Product(
                name=f"Product {i}",
                description=f"Description {i}",
                sku=f"PAGINATION-00{i}",
                price=10.99 + i,
                stock_quantity=100,
                category_id=test_category.id,
                status=ProductStatus.ACTIVE
            )
            db_session.add(product)
            products.append(product)
        db_session.commit()
        
        # Test pagination
        response = client.get("/api/v1/products?skip=2&limit=2")
        data = response.json()
        
        assert response.status_code == 200
        assert len(data) == 2
    
    @pytest.mark.unit
    def test_get_featured_products(self, client: TestClient, db_session: Session, test_category: Category):
        """Test getting featured products."""
        # Create featured and regular products
        featured_product = Product(
            name="Featured Product",
            description="Featured",
            sku="FEATURED-001",
            price=29.99,
            stock_quantity=50,
            category_id=test_category.id,
            is_featured=True,
            status=ProductStatus.ACTIVE
        )
        regular_product = Product(
            name="Regular Product",
            description="Regular",
            sku="REGULAR-001",
            price=19.99,
            stock_quantity=50,
            category_id=test_category.id,
            is_featured=False,
            status=ProductStatus.ACTIVE
        )
        db_session.add_all([featured_product, regular_product])
        db_session.commit()
        
        response = client.get("/api/v1/products/featured")
        data = response.json()
        
        assert response.status_code == 200
        product_names = [prod["name"] for prod in data]
        assert "Featured Product" in product_names
        assert "Regular Product" not in product_names
    
    @pytest.mark.unit
    def test_search_products_by_name(self, client: TestClient, test_product: Product):
        """Test searching products by name."""
        response = client.get(f"/api/v1/products/search?query={test_product.name[:5]}")
        data = response.json()
        
        assert response.status_code == 200
        assert len(data) >= 1
        
        # Should find our test product
        product_ids = [prod["id"] for prod in data]
        assert test_product.id in product_ids
    
    @pytest.mark.unit
    def test_search_products_by_category(self, client: TestClient, test_product: Product):
        """Test searching products by category."""
        response = client.get(f"/api/v1/products/search?category_id={test_product.category_id}")
        data = response.json()
        
        assert response.status_code == 200
        assert len(data) >= 1
        
        # All results should be from the specified category
        for product in data:
            assert product["category_id"] == test_product.category_id
    
    @pytest.mark.unit
    def test_search_products_by_price_range(self, client: TestClient, test_product: Product):
        """Test searching products by price range."""
        min_price = float(test_product.price) - 5
        max_price = float(test_product.price) + 5
        
        response = client.get(f"/api/v1/products/search?min_price={min_price}&max_price={max_price}")
        data = response.json()
        
        assert response.status_code == 200
        assert len(data) >= 1
        
        # All results should be within price range
        for product in data:
            product_price = float(product["price"])
            assert min_price <= product_price <= max_price
    
    @pytest.mark.unit
    def test_get_product_detail_success(self, client: TestClient, test_product: Product):
        """Test getting product details."""
        response = client.get(f"/api/v1/products/{test_product.id}")
        data = response.json()
        
        assert response.status_code == 200
        assert data["id"] == test_product.id
        assert data["name"] == test_product.name
        assert data["sku"] == test_product.sku
        assert float(data["price"]) == float(test_product.price)
        assert data["stock_quantity"] == test_product.stock_quantity
        assert data["requires_age_verification"] == test_product.requires_age_verification
    
    @pytest.mark.unit
    def test_get_product_detail_with_category(self, client: TestClient, test_product: Product, test_category: Category):
        """Test getting product details includes category info."""
        response = client.get(f"/api/v1/products/{test_product.id}")
        data = response.json()
        
        assert response.status_code == 200
        assert "category" in data
        if data["category"]:
            assert data["category"]["id"] == test_category.id
            assert data["category"]["name"] == test_category.name
    
    @pytest.mark.unit
    def test_get_product_detail_not_found(self, client: TestClient):
        """Test getting non-existent product fails."""
        response = client.get("/api/v1/products/99999")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    @pytest.mark.unit
    def test_update_product_success(self, client: TestClient, admin_auth_headers: dict, test_product: Product):
        """Test successful product update."""
        update_data = {
            "name": "Updated Product",
            "description": "Updated description",
            "price": 39.99,
            "stock_quantity": 150
        }
        
        response = client.put(f"/api/v1/products/{test_product.id}", json=update_data, headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["name"] == update_data["name"]
        assert data["description"] == update_data["description"]
        assert float(data["price"]) == update_data["price"]
        assert data["stock_quantity"] == update_data["stock_quantity"]
        assert data["sku"] == test_product.sku  # Should remain unchanged
    
    @pytest.mark.unit
    def test_update_product_partial(self, client: TestClient, admin_auth_headers: dict, test_product: Product):
        """Test partial product update."""
        update_data = {
            "price": 49.99
        }
        
        response = client.put(f"/api/v1/products/{test_product.id}", json=update_data, headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert float(data["price"]) == update_data["price"]
        assert data["name"] == test_product.name  # Should remain unchanged
        assert data["description"] == test_product.description  # Should remain unchanged
    
    @pytest.mark.unit
    def test_update_product_regular_user_forbidden(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test updating product as regular user fails."""
        update_data = {
            "name": "Forbidden Update"
        }
        
        response = client.put(f"/api/v1/products/{test_product.id}", json=update_data, headers=auth_headers)
        
        assert response.status_code == 404
    
    @pytest.mark.unit
    def test_delete_product_success(self, client: TestClient, admin_auth_headers: dict, db_session: Session, test_category: Category):
        """Test successful product deletion."""
        # Create a product to delete
        product = Product(
            name="To Delete",
            description="Will be deleted",
            sku="DELETE-001",
            price=10.99,
            stock_quantity=50,
            category_id=test_category.id
        )
        db_session.add(product)
        db_session.commit()
        
        response = client.delete(f"/api/v1/products/{product.id}", headers=admin_auth_headers)
        
        assert response.status_code == 200
        assert "deleted successfully" in response.json()["message"]
        
        # Verify product is deleted
        deleted_product = db_session.query(Product).filter(Product.id == product.id).first()
        assert deleted_product is None
    
    @pytest.mark.unit
    def test_delete_product_with_orders(self, client: TestClient, admin_auth_headers: dict, test_product: Product, db_session: Session):
        """Test deleting product with associated orders."""
        # Create an order with the product
        from app.models.order import Order, OrderStatus, PaymentStatus
        from app.models.order_item import OrderItem
        
        order = Order(
            order_number="TEST-ORDER-001",
            customer_email="test@example.com",
            shipping_address='{"street": "123 Test St"}',
            status=OrderStatus.PENDING,
            payment_status=PaymentStatus.PENDING,
            subtotal=29.99,
            tax_amount=2.40,
            total_amount=32.38
        )
        db_session.add(order)
        db_session.flush()
        
        order_item = OrderItem(
            order_id=order.id,
            product_id=test_product.id,
            product_name=test_product.name,
            product_sku=test_product.sku,
            product_price=test_product.price,
            quantity=1,
            total_price=test_product.price
        )
        db_session.add(order_item)
        db_session.commit()
        
        # Should still succeed (order items have product snapshots)
        response = client.delete(f"/api/v1/products/{test_product.id}", headers=admin_auth_headers)
        
        assert response.status_code == 200


class TestProductBusinessLogic:
    """Test product business logic and constraints."""
    
    @pytest.mark.unit
    def test_product_stock_constraint(self, client: TestClient, admin_auth_headers: dict, test_category: Category):
        """Test product stock cannot be negative."""
        product_data = {
            "name": "Stock Test Product",
            "sku": "STOCK-001",
            "price": 10.99,
            "stock_quantity": -5  # Negative stock
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        
        assert response.status_code == 422
    
    @pytest.mark.unit
    def test_product_price_constraint(self, client: TestClient, admin_auth_headers: dict, test_category: Category):
        """Test product price cannot be negative."""
        product_data = {
            "name": "Price Test Product",
            "sku": "PRICE-001",
            "price": -10.99,  # Negative price
            "stock_quantity": 10
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        
        assert response.status_code == 422
    
    @pytest.mark.unit
    def test_product_weight_constraint(self, client: TestClient, admin_auth_headers: dict, test_category: Category):
        """Test product weight cannot be negative."""
        product_data = {
            "name": "Weight Test Product",
            "sku": "WEIGHT-001",
            "price": 10.99,
            "stock_quantity": 10,
            "weight": -1.5  # Negative weight
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        
        assert response.status_code == 422
    
    @pytest.mark.unit
    def test_product_unique_sku_constraint(self, client: TestClient, admin_auth_headers: dict, test_product: Product):
        """Test SKU uniqueness constraint."""
        product_data = {
            "name": "Duplicate SKU Product",
            "sku": test_product.sku,  # Same SKU
            "price": 15.99,
            "stock_quantity": 20
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"]
    
    @pytest.mark.unit
    def test_product_unique_slug_constraint(self, client: TestClient, admin_auth_headers: dict, test_product: Product):
        """Test slug uniqueness constraint."""
        product_data = {
            "name": "Different Name",
            "sku": "DIFFERENT-001",
            "price": 15.99,
            "stock_quantity": 20,
            "slug": test_product.slug  # Same slug
        }
        
        response = client.post("/api/v1/products", json=product_data, headers=admin_auth_headers)
        
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"]
