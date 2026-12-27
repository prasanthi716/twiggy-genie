
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .database import get_db
from .models import (
    Restaurant,
    Dish,
    User,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation
)
from .auth import get_current_user


router = APIRouter(prefix="/api", tags=["Commerce"])


# =========================
# REQUEST MODELS
# =========================

class AddCartItemRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=20)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm_over_2000: bool = False


# =========================
# HELPER FUNCTIONS
# =========================

def normalize(value):
    if value is None:
        return ""

    return (
        str(value)
        .strip()
        .lower()
        .replace("_", "-")
        .replace(" ", "-")
    )


def is_dish_allowed(dish: Dish, user: User) -> bool:

    diet = normalize(user.diet)
    veg_type = normalize(dish.veg_type)

    if diet == "veg":
        if veg_type not in ["veg", "vegetarian"]:
            return False

    elif diet == "jain":
        if not dish.jain_friendly:
            return False

        if veg_type not in ["veg", "vegetarian"]:
            return False

    elif diet == "eggetarian":
        if veg_type in [
            "nonveg",
            "non-veg",
            "meat",
            "chicken",
            "fish"
        ]:
            return False

    user_allergens = {
        normalize(a) for a in (user.allergens or [])
    }

    dish_allergens = {
        normalize(a) for a in (dish.allergens or [])
    }

    if user_allergens.intersection(dish_allergens):
        return False

    return True


def get_user_cart(db: Session, user: User):

    cart = db.query(Cart).filter(
        Cart.user_id == user.id
    ).first()

    if not cart:
        cart = Cart(
            id=str(uuid.uuid4()),
            user_id=user.id
        )

        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


def get_cart_items(db: Session, cart: Cart):

    return db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()


def create_cart_snapshot(db: Session, user: User, cart: Cart):

    items = get_cart_items(db, cart)

    if not items:
        raise HTTPException(400, "Your cart is empty")

    snapshot = []
    total = 0.0
    restaurant_id = None

    for item in items:

        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if not dish:
            raise HTTPException(400, "Dish no longer exists")

        if not is_dish_allowed(dish, user):
            raise HTTPException(
                400,
                f"{dish.name} violates your diet or allergen restrictions"
            )

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                400,
                "Restaurant is closed or unavailable"
            )

        if restaurant_id is None:
            restaurant_id = restaurant.id

        elif restaurant_id != restaurant.id:
            raise HTTPException(
                400,
                "All items must belong to the same restaurant"
            )

        line_total = float(dish.price) * item.quantity
        total += line_total

        snapshot.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": float(dish.price)
        })

    return snapshot, round(total, 2), restaurant_id


# =========================
# RESTAURANT SEARCH
# =========================

@router.get("/restaurants")
def search_restaurants(
    city: str = None,
    cuisine: str = None,
    veg: bool = False,
    min_rating: float = 0,
    max_price: float = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    selected_city = city or user.city

    query = db.query(Restaurant)

    if selected_city:
        query = query.filter(
            Restaurant.city.ilike(selected_city)
        )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    query = query.filter(
        Restaurant.rating >= min_rating
    )

    restaurants = query.all()

    results = []

    for restaurant in restaurants:

        # Vegetarian filter:
        # Include restaurants offering at least one
        # vegetarian dish allowed for this user.

        if veg:

            allowed_dishes = db.query(Dish).filter(
                Dish.restaurant_id == restaurant.id
            ).all()

            has_vegetarian_dish = any(
                is_dish_allowed(dish, user)
                and normalize(dish.veg_type) in [
                    "veg",
                    "vegetarian"
                ]
                for dish in allowed_dishes
            )

            if not has_vegetarian_dish:
                continue

        # Maximum dish price filter

        if max_price is not None:

            affordable = db.query(Dish).filter(
                Dish.restaurant_id == restaurant.id,
                Dish.price <= max_price
            ).all()

            if not any(
                is_dish_allowed(dish, user)
                for dish in affordable
            ):
                continue

        results.append({
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open,
            "price_band": restaurant.price_band
        })

    return {
        "count": len(results),
        "restaurants": results
    }


# =========================
# RESTAURANT MENU
# =========================

@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).all()

    results = []

    for dish in dishes:

        if is_dish_allowed(dish, user):

            results.append({
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating
            })

    return {
        "restaurant": restaurant.name,
        "restaurant_id": restaurant.id,
        "is_open": restaurant.is_open,
        "count": len(results),
        "dishes": results
    }


# =========================
# ADD TO CART
# =========================

@router.post("/cart/items")
def add_to_cart(
    request: AddCartItemRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    dish = db.query(Dish).filter(
        Dish.id == request.dish_id
    ).first()

    if not dish:
        raise HTTPException(404, "Dish not found")

    if not is_dish_allowed(dish, user):
        raise HTTPException(
            400,
            "This dish violates your diet or allergen restrictions"
        )

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            400,
            "Restaurant is closed or unavailable"
        )

    cart = get_user_cart(db, user)
    existing_items = get_cart_items(db, cart)

    # Only one restaurant per cart

    if existing_items:

        existing_dish = db.query(Dish).filter(
            Dish.id == existing_items[0].dish_id
        ).first()

        if not existing_dish:
            raise HTTPException(
                400,
                "An existing cart item is unavailable"
            )

        if existing_dish.restaurant_id != dish.restaurant_id:
            raise HTTPException(
                400,
                "Please clear your cart before ordering from another restaurant"
            )

    item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish.id
    ).first()

    if item:

        if item.quantity + request.quantity > 20:
            raise HTTPException(
                400,
                "Maximum quantity per dish is 20"
            )

        item.quantity += request.quantity

    else:

        item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=request.quantity
        )

        db.add(item)

    db.commit()

    return {
        "message": "Item added to cart",
        "dish": dish.name,
        "quantity": item.quantity
    }


# =========================
# VIEW CART
# =========================

@router.get("/cart")
def view_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    cart = get_user_cart(db, user)
    items = get_cart_items(db, cart)

    results = []
    total = 0.0

    for item in items:

        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if not dish:
            continue

        line_total = float(dish.price) * item.quantity
        total += line_total

        results.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": dish.price,
            "line_total": round(line_total, 2),
            "allowed": is_dish_allowed(dish, user)
        })

    total = round(total, 2)

    return {
        "items": results,
        "total_amount": total,
        "budget": user.budget,
        "within_budget": total <= user.budget
    }


# =========================
# UPDATE CART ITEM
# =========================

@router.put("/cart/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    request: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    cart = get_user_cart(db, user)

    item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish_id
    ).first()

    if not item:
        raise HTTPException(404, "Cart item not found")

    if request.quantity == 0:

        db.delete(item)
        db.commit()

        return {
            "message": "Item removed from cart"
        }

    dish = db.query(Dish).filter(
        Dish.id == dish_id
    ).first()

    if not dish or not is_dish_allowed(dish, user):
        raise HTTPException(
            400,
            "Dish is unavailable or violates your restrictions"
        )

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if not restaurant or not restaurant.is_open:
        raise HTTPException(400, "Restaurant is closed")

    item.quantity = request.quantity

    db.commit()

    return {
        "message": "Cart updated",
        "dish_id": dish_id,
        "quantity": item.quantity
    }


# =========================
# CLEAR CART
# =========================

@router.delete("/cart")
def clear_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    cart = get_user_cart(db, user)

    db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).delete()

    db.commit()

    return {
        "message": "Cart cleared successfully"
    }


# =========================
# PREVIEW ORDER
# =========================

@router.post("/orders/preview")
def preview_order(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    cart = get_user_cart(db, user)

    snapshot, total, restaurant_id = create_cart_snapshot(
        db, user, cart
    )

    previous = db.query(OrderConfirmation).filter(
        OrderConfirmation.user_id == user.id,
        OrderConfirmation.used == False
    ).all()

    for old_confirmation in previous:
        old_confirmation.used = True

    confirmation_id = str(uuid.uuid4())

    confirmation = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        cart_snapshot=snapshot,
        total_amount=total,
        expires_at=datetime.utcnow() + timedelta(minutes=10),
        used=False
    )

    db.add(confirmation)
    db.commit()

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    return {
        "message": "Review your order before confirming",
        "confirmation_id": confirmation_id,
        "restaurant": restaurant.name,
        "restaurant_id": restaurant_id,
        "items": snapshot,
        "total_amount": total,
        "budget": user.budget,
        "within_budget": total <= user.budget,
        "requires_extra_confirmation": total > 2000,
        "expires_in_minutes": 10
    }


# =========================
# PLACE ORDER
# =========================

@router.post("/orders/place")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.id == request.confirmation_id,
        OrderConfirmation.user_id == user.id
    ).first()

    if not confirmation:
        raise HTTPException(400, "Invalid confirmation ID")

    if confirmation.used:
        raise HTTPException(
            400,
            "Confirmation ID has already been used"
        )

    if confirmation.expires_at <= datetime.utcnow():
        raise HTTPException(
            400,
            "Confirmation expired. Please preview again."
        )

    if (
        confirmation.total_amount > 2000
        and not request.confirm_over_2000
    ):
        raise HTTPException(
            400,
            "Order exceeds ₹2,000. Ask the user for additional confirmation."
        )

    cart = get_user_cart(db, user)

    current_snapshot, current_total, restaurant_id = (
        create_cart_snapshot(db, user, cart)
    )

    if current_snapshot != confirmation.cart_snapshot:
        raise HTTPException(
            400,
            "Cart changed after preview. Please preview again."
        )

    if current_total != confirmation.total_amount:
        raise HTTPException(
            400,
            "Order total changed. Please preview again."
        )

    if not user.address:
        raise HTTPException(
            400,
            "Please add a delivery address to your profile."
        )

    order = Order(
        id=str(uuid.uuid4()),
        user_id=user.id,
        restaurant_id=restaurant_id,
        status="PLACED",
        total_amount=current_total,
        delivery_address=user.address
    )

    db.add(order)
    db.flush()

    cart_items = get_cart_items(db, cart)

    for item in cart_items:

        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if not dish:
            raise HTTPException(
                400,
                "A dish in your cart is no longer available"
            )

        db.add(OrderItem(
            order_id=order.id,
            dish_id=dish.id,
            dish_name=dish.name,
            quantity=item.quantity,
            unit_price=float(dish.price)
        ))

        db.delete(item)

    confirmation.used = True

    db.commit()

    return {
        "message": "Order placed successfully",
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount
    }


# =========================
# TRACK ORDER
# =========================

@router.get("/orders/{order_id}")
def track_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    items = db.query(OrderItem).filter(
        OrderItem.order_id == order.id
    ).all()

    return {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "delivery_address": order.delivery_address,
        "items": [
            {
                "dish_id": item.dish_id,
                "name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price
            }
            for item in items
        ]
    }


# =========================
# CANCEL ORDER
# =========================

@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    if order.status not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            400,
            "This order can no longer be cancelled"
        )

    order.status = "CANCELLED"

    db.commit()

    return {
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status
    }


# =========================
# SIMULATE ORDER STATUS
# =========================

@router.post("/orders/{order_id}/simulate")
def simulate_order_status(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    statuses = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    if order.status not in statuses:
        raise HTTPException(
            400,
            "This order cannot be advanced"
        )

    current_index = statuses.index(order.status)

    if current_index < len(statuses) - 1:
        order.status = statuses[current_index + 1]

    db.commit()

    return {
        "order_id": order.id,
        "status": order.status
    }
