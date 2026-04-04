from sqlalchemy.orm import Session
from sqlalchemy import select, update, func
from app.models.product import Product, ProductStatus
from app.models.inventory_log import InventoryLog, InventoryLogType
from app.models.audit_log import AuditLog, AuditAction
from typing import List, Dict, Any, Optional
from decimal import Decimal
from datetime import datetime, timezone
from contextlib import contextmanager


class InventoryService:
    """Senior-level inventory management with race condition protection"""
    
    @staticmethod
    @contextmanager
    def transaction_scope(db: Session):
        """Context manager for database transactions"""
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
    
    @staticmethod
    def adjust_inventory_with_lock(
        db: Session,
        product_id: int,
        quantity_change: int,
        adjustment_type: InventoryLogType,
        user_id: int,
        reason: str = None,
        reference_id: int = None,
        reference_type: str = None
    ) -> Product:
        """Adjust inventory with proper row locking to prevent race conditions"""
        
        with InventoryService.transaction_scope(db):
            # Lock the product row for update
            product = db.execute(
                select(Product).where(Product.id == product_id).with_for_update()
            ).scalar_one_or_none()
            
            if not product:
                raise ValueError(f"Product {product_id} not found")
            
            if not product.track_inventory:
                # For products that don't track inventory, just return the product unchanged
                db.refresh(product)
                return product
            
            old_quantity = product.stock_quantity
            new_quantity = old_quantity + quantity_change
            
            # Validate new quantity
            if new_quantity < 0:
                raise ValueError(f"Insufficient inventory for product {product.sku}")
            
            # Update product
            product.stock_quantity = new_quantity
            product.updated_at = datetime.now(timezone.utc)
            
            # Create inventory log
            inventory_log = InventoryLog(
                product_id=product_id,
                quantity_change=quantity_change,
                quantity_before=old_quantity,
                quantity_after=new_quantity,
                log_type=adjustment_type.value,
                reason=reason,
                reference_id=reference_id,
                reference_type=reference_type,
                user_id=user_id
            )
            
            db.add(inventory_log)
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.INVENTORY_ADJUST.value,
                table_name='products',
                record_id=product_id,
                user_id=user_id,
                description=f"Adjusted inventory for product {product.sku} by {quantity_change}",
                old_values=f"{{'stock_quantity': {old_quantity}}}",
                new_values=f"{{'stock_quantity': {new_quantity}}}"
            )
            
            db.add(audit_log)
            db.commit()
            db.refresh(product)
            
            return product
    
    @staticmethod
    def restock_products(
        db: Session,
        restock_items: List[Dict[str, Any]],
        user_id: int,
        reason: str = "Manual restock"
    ) -> List[Product]:
        """Restock multiple products in a single transaction"""
        
        with InventoryService.transaction_scope(db):
            restocked_products = []
            
            for item in restock_items:
                product = InventoryService.adjust_inventory_with_lock(
                    db=db,
                    product_id=item['product_id'],
                    quantity_change=item['quantity'],
                    adjustment_type=InventoryLogType.RESTOCK,
                    user_id=user_id,
                    reason=f"{reason}: {item.get('notes', '')}",
                    reference_id=item.get('reference_id'),
                    reference_type='restock'
                )
                restocked_products.append(product)
            
            return restocked_products
    
    @staticmethod
    def check_inventory_availability(
        db: Session,
        product_id: int,
        required_quantity: int
    ) -> bool:
        """Check if product has sufficient inventory"""
        
        product = db.execute(
            select(Product.stock_quantity, Product.track_inventory, Product.allow_backorder)
            .where(Product.id == product_id, Product.status == ProductStatus.ACTIVE)
        ).first()
        
        if not product:
            return False
        
        stock_quantity, track_inventory, allow_backorder = product
        
        if not track_inventory:
            return True
        
        if allow_backorder:
            return True
        
        return stock_quantity >= required_quantity
    
    @staticmethod
    def get_low_stock_products(
        db: Session,
        threshold: int = None
    ) -> List[Product]:
        """Get products with low stock levels"""
        
        query = select(Product).where(
            Product.track_inventory == True,
            Product.allow_backorder == False,
            Product.status == ProductStatus.ACTIVE
        )
        
        if threshold is not None:
            query = query.where(Product.stock_quantity <= threshold)
        else:
            query = query.where(Product.stock_quantity <= Product.low_stock_threshold)
        
        return db.execute(query.order_by(Product.stock_quantity)).scalars().all()
    
    @staticmethod
    def get_inventory_report(
        db: Session,
        category_id: int = None
    ) -> List[Dict[str, Any]]:
        """Get comprehensive inventory report"""
        
        query = select(
            Product.id,
            Product.name,
            Product.sku,
            Product.stock_quantity,
            Product.reserved_stock,
            Product.track_inventory,
            Product.allow_backorder,
            Product.low_stock_threshold,
            Product.status,
            func.coalesce(func.sum(InventoryLog.quantity_change), 0).label('total_changes')
        ).outerjoin(
            InventoryLog, Product.id == InventoryLog.product_id
        ).where(
            Product.status == ProductStatus.ACTIVE
        )
        
        if category_id:
            query = query.where(Product.category_id == category_id)
        
        query = query.group_by(Product.id).order_by(Product.name)
        
        results = db.execute(query).all()
        
        return [
            {
                'id': row.id,
                'name': row.name,
                'sku': row.sku,
                'stock_quantity': row.stock_quantity,
                'reserved_stock': row.reserved_stock,
                'available_stock': row.stock_quantity - row.reserved_stock,
                'track_inventory': row.track_inventory,
                'allow_backorder': row.allow_backorder,
                'low_stock_threshold': row.low_stock_threshold,
                'status': row.status.value,
                'total_changes': row.total_changes,
                'is_low_stock': row.track_inventory and not row.allow_backorder and row.stock_quantity <= row.low_stock_threshold
            }
            for row in results
        ]
    
    @staticmethod
    def bulk_update_stock_with_lock(
        db: Session,
        stock_updates: List[Dict[str, Any]],
        user_id: int
    ) -> List[Product]:
        """Update stock for multiple products with proper locking"""
        
        with InventoryService.transaction_scope(db):
            updated_products = []
            
            for update in stock_updates:
                product = InventoryService.adjust_inventory_with_lock(
                    db=db,
                    product_id=update['product_id'],
                    quantity_change=update['quantity_change'],
                    adjustment_type=InventoryLogType.ADJUSTMENT,
                    user_id=user_id,
                    reason=update.get('reason', 'Bulk stock update'),
                    reference_id=update.get('reference_id'),
                    reference_type='bulk_update'
                )
                updated_products.append(product)
            
            return updated_products
