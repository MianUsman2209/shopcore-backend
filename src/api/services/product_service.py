from sqlalchemy.orm import Session
from src.api.models.product.product import Product
from src.api.schema.product.product import ProductCreate, ProductUpdate

class ProductService:
    def __init__(self, db: Session):
        self.db = db

    def list_products(self, skip: int = 0, limit: int = 100, category: str = None, min_price: float = None, max_price: float = None, search: str = None, user_id: str = None, is_admin: bool = False):
        query = self.db.query(Product)

        # Filter by owner unless admin
        if user_id and not is_admin:
            query = query.filter(Product.user_id == user_id)
        
        # Filter by category
        if category:
            query = query.filter(Product.category == category)
        
        # Filter by price range
        if min_price is not None:
            query = query.filter(Product.price >= min_price)
        if max_price is not None:
            query = query.filter(Product.price <= max_price)
        
        # Search by name or description
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                (Product.name.ilike(search_pattern)) | 
                (Product.description.ilike(search_pattern))
            )
        
        return query.offset(skip).limit(limit).all()

    def get_product(self, product_id: int):
        return self.db.query(Product).filter(Product.id == product_id).first()

    def create_product(self, product: ProductCreate, user_id: str = None):
        product_data = product.model_dump()
        if user_id:
            product_data["user_id"] = user_id
        db_product = Product(**product_data)
        self.db.add(db_product)
        self.db.commit()
        self.db.refresh(db_product)
        return db_product

    def update_product(self, product_id: int, product: ProductUpdate):
        db_product = self.get_product(product_id)
        if db_product:
            update_data = product.model_dump(exclude_unset=True)
            for key, value in update_data.items():
                setattr(db_product, key, value)
            self.db.commit()
            self.db.refresh(db_product)
        return db_product

    def delete_product(self, product_id: int):
        db_product = self.get_product(product_id)
        if db_product:
            self.db.delete(db_product)
            self.db.commit()
            return True
        return False
