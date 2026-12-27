
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    ForeignKey,
    JSON,
    DateTime,
    UniqueConstraint
)
from sqlalchemy.sql import func
from .database import Base

class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    city = Column(String, nullable=False)
    cuisine = Column(String)
    description = Column(String)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(String)
    is_open = Column(Boolean, default=True)
    price_band = Column(Integer)

class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True)
    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False
    )
    name = Column(String, nullable=False)
    veg_type = Column(String)
    jain_friendly = Column(Boolean)
    spice_level = Column(Integer)
    allergens = Column(JSON)
    price = Column(Float)
    prep_minutes = Column(Integer)
    rating = Column(Float)

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True)
    name = Column(String, default="Twiggy User")
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    address = Column(String)
    city = Column(String)
    diet = Column(String, default="veg")
    allergens = Column(JSON, default=list)
    budget = Column(Float, default=500.0)
    created_at = Column(DateTime, server_default=func.now())

class Cart(Base):
    __tablename__ = "carts"

    id = Column(String, primary_key=True)
    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False,
        unique=True
    )
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now()
    )

class CartItem(Base):
    __tablename__ = "cart_items"

    __table_args__ = (
        UniqueConstraint("cart_id", "dish_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    cart_id = Column(String, ForeignKey("carts.id"), nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)

class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True)
    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False
    )
    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False
    )
    status = Column(String, default="PLACED")
    total_amount = Column(Float, nullable=False)
    delivery_address = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(
        String,
        ForeignKey("orders.id"),
        nullable=False
    )
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    dish_name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)

class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(String, primary_key=True)
    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False
    )
    cart_snapshot = Column(JSON, nullable=False)
    total_amount = Column(Float, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, default=False)
