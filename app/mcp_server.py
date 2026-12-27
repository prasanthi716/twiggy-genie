
import uuid
from contextvars import ContextVar
from datetime import datetime, timedelta

from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP

from .database import SessionLocal
from .models import (
    User,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation,
)
from .auth import decode_token

current_user_id = ContextVar("current_user_id", default=None)

mcp = FastMCP(
    "Twiggy Genie",
    stateless_http=True,
    json_response=True,
    streamable_http_path="/",
)


def get_user(db):
    """Return the user authenticated for the current MCP request."""
    user_id = current_user_id.get()

    if not user_id:
        raise ValueError("Authentication required.")

    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise ValueError("User account not found.")

    return user


def normalize(value):
    """Normalize text before comparing diet and allergen values."""
    return str(value or "").strip().lower().replace("_", "-").replace(" ", "-")


def is_dish_allowed(dish, user):
    """Check whether a dish follows the user's diet and allergen settings."""
    diet = normalize(user.diet)
    veg_type = normalize(dish.veg_type)

    if diet == "veg":
        if veg_type not in ("veg", "vegetarian"):
            return False

    elif diet == "jain":
        if veg_type not in ("veg", "vegetarian"):
            return False
        if not dish.jain_friendly:
            return False

    elif diet == "eggetarian":
        forbidden = {
            "nonveg", "non-veg", "nonvegetarian",
            "non-vegetarian", "meat", "chicken", "fish",
            "seafood", "mutton", "pork", "beef"
        }
        if veg_type in forbidden:
            return False

    user_allergens = {
        normalize(item) for item in (user.allergens or [])
    }
    dish_allergens = {
        normalize(item) for item in (dish.allergens or [])
    }

    if user_allergens.intersection(dish_allergens):
        return False

    return True


def get_cart(db, user):
    """Get or create a cart belonging to this user."""
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()

    if not cart:
        cart = Cart(id=str(uuid.uuid4()), user_id=user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


def get_cart_lines(db, cart):
    """Return cart items with their dish records."""
    rows = db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).all()

    result = []

    for row in rows:
        dish = db.query(Dish).filter(Dish.id == row.dish_id).first()
        if dish:
            result.append((row, dish))

    return result


def build_snapshot(db, user, cart):
    """Validate the cart and create a snapshot for order confirmation."""
    lines = get_cart_lines(db, cart)

    if not lines:
        raise ValueError("Your cart is empty.")

    snapshot = []
    total = 0.0
    restaurant_ids = set()

    for item, dish in lines:
        if not is_dish_allowed(dish, user):
            raise ValueError(
                f"{dish.name} does not satisfy your dietary or allergen restrictions."
            )

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise ValueError(
                "A restaurant in your cart is closed or unavailable."
            )

        restaurant_ids.add(restaurant.id)

        line_total = float(dish.price) * item.quantity
        total += line_total

        snapshot.append({
            "dish_id": dish.id,
            "name": dish.name,
            "quantity": item.quantity,
            "unit_price": float(dish.price),
            "line_total": round(line_total, 2),
        })

    if len(restaurant_ids) != 1:
        raise ValueError(
            "Your cart must contain dishes from only one restaurant."
        )

    return snapshot, round(total, 2), next(iter(restaurant_ids))


def authenticated_user():
    """Return the user ID set by the MCP authentication middleware."""
    user_id = current_user_id.get()
    if not user_id:
        raise ValueError("Authentication required.")
    return user_id


class AuthenticatedMCP:
    """Require a valid Twiggy Genie bearer token for every MCP request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode()

        if not authorization.lower().startswith("bearer "):
            response = JSONResponse(
                {"detail": "A valid bearer token is required."},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        token = authorization.split(" ", 1)[1].strip()

        try:
            user_id = decode_token(token)

            with SessionLocal() as db:
                user = db.query(User).filter(User.id == user_id).first()
                if not user:
                    raise ValueError("User not found.")

            request_user = current_user_id.set(user_id)

            try:
                await self.app(scope, receive, send)
            finally:
                current_user_id.reset(request_user)

        except Exception:
            response = JSONResponse(
                {"detail": "Invalid or expired bearer token."},
                status_code=401,
            )
            await response(scope, receive, send)

@mcp.tool()
async def search_restaurants(
    city: str = "",
    cuisine: str = "",
    min_rating: float = 0,
    vegetarian_only: bool = False,
    max_dish_price: float = 0,
) -> dict:
    """Search open restaurants by city, cuisine, rating, diet and dish price."""
    with SessionLocal() as db:
        user = get_user(db)

        selected_city = city.strip() if city.strip() else user.city

        query = db.query(Restaurant).filter(
            Restaurant.city.ilike(selected_city),
            Restaurant.is_open.is_(True),
        )

        if cuisine:
            query = query.filter(
                Restaurant.cuisine.ilike(f"%{cuisine.strip()}%")
            )

        if min_rating > 0:
            query = query.filter(Restaurant.rating >= min_rating)

        restaurants = query.all()
        results = []

        for restaurant in restaurants:
            dishes = db.query(Dish).filter(
                Dish.restaurant_id == restaurant.id
            ).all()

            allowed = [
                dish for dish in dishes
                if is_dish_allowed(dish, user)
            ]

            if vegetarian_only:
                allowed = [
                    dish for dish in allowed
                    if normalize(dish.veg_type) in ("veg", "vegetarian")
                ]

            if max_dish_price > 0:
                allowed = [
                    dish for dish in allowed
                    if float(dish.price) <= max_dish_price
                ]

            if not allowed:
                continue

            results.append({
                "restaurant_id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "description": restaurant.description,
                "available_matching_dishes": len(allowed),
                "lowest_matching_dish_price": min(
                    float(d.price) for d in allowed
                ),
            })

        return {"restaurants": results, "count": len(results)}

@mcp.tool()
async def get_menu(restaurant_id: str) -> dict:
    """Get a restaurant's menu, excluding dishes that violate user restrictions."""
    with SessionLocal() as db:
        user = get_user(db)

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id
        ).first()

        if not restaurant:
            raise ValueError("Restaurant not found.")

        dishes = db.query(Dish).filter(
            Dish.restaurant_id == restaurant_id
        ).all()

        menu = [
            {
                "dish_id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "allergens": dish.allergens or [],
                "price": float(dish.price),
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating,
            }
            for dish in dishes
            if is_dish_allowed(dish, user)
        ]

        return {
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "is_open": restaurant.is_open,
            "menu": menu,
            "count": len(menu),
        }

@mcp.tool()
async def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a permitted dish to the authenticated user's cart."""
    if quantity < 1 or quantity > 20:
        raise ValueError("Quantity must be between 1 and 20.")

    with SessionLocal() as db:
        user = get_user(db)

        dish = db.query(Dish).filter(Dish.id == dish_id).first()
        if not dish:
            raise ValueError("Dish not found.")

        if not is_dish_allowed(dish, user):
            raise ValueError(
                "This dish violates your dietary or allergen restrictions."
            )

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise ValueError("This restaurant is closed.")

        cart = get_cart(db, user)
        existing_lines = get_cart_lines(db, cart)

        if existing_lines and any(
            item_dish.restaurant_id != dish.restaurant_id
            for _, item_dish in existing_lines
        ):
            raise ValueError(
                "Your cart already contains food from another restaurant. Clear it first."
            )

        item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id,
        ).first()

        if item:
            if item.quantity + quantity > 20:
                raise ValueError("Maximum quantity per dish is 20.")
            item.quantity += quantity
        else:
            item = CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
            )
            db.add(item)

        db.commit()

        return {
            "message": "Dish added to cart.",
            "dish": dish.name,
            "quantity": item.quantity,
        }

@mcp.tool()
async def view_cart() -> dict:
    """View the authenticated user's cart and total amount."""
    with SessionLocal() as db:
        user = get_user(db)
        cart = get_cart(db, user)
        lines = get_cart_lines(db, cart)

        items = []
        total = 0.0

        for item, dish in lines:
            line_total = float(dish.price) * item.quantity
            total += line_total

            items.append({
                "dish_id": dish.id,
                "name": dish.name,
                "quantity": item.quantity,
                "unit_price": float(dish.price),
                "line_total": round(line_total, 2),
            })

        return {
            "items": items,
            "total": round(total, 2),
            "budget": float(user.budget),
            "within_budget": total <= float(user.budget),
        }

@mcp.tool()
async def preview_order() -> dict:
    """Validate the cart and create a confirmation ID valid for ten minutes."""
    with SessionLocal() as db:
        user = get_user(db)
        cart = get_cart(db, user)

        snapshot, total, restaurant_id = build_snapshot(db, user, cart)

        previous = db.query(OrderConfirmation).filter(
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.used.is_(False),
        ).all()

        for old in previous:
            old.used = True

        confirmation_id = str(uuid.uuid4())

        confirmation = OrderConfirmation(
            id=confirmation_id,
            user_id=user.id,
            cart_snapshot=snapshot,
            total_amount=total,
            expires_at=datetime.utcnow() + timedelta(minutes=10),
            used=False,
        )

        db.add(confirmation)
        db.commit()

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id
        ).first()

        return {
            "confirmation_id": confirmation_id,
            "expires_in_minutes": 10,
            "restaurant": restaurant.name,
            "items": snapshot,
            "total": total,
            "budget": float(user.budget),
            "within_budget": total <= float(user.budget),
            "requires_extra_confirmation": total > 2000,
            "message": (
                "Show this complete order preview and ask the user to confirm "
                "before placing the order."
            ),
        }
@mcp.tool()
async def place_order(
    confirmation_id: str,
    confirm_over_2000: bool = False,
) -> dict:
    """Place an order only with a valid preview confirmation and user approval."""
    with SessionLocal() as db:
        user = get_user(db)

        confirmation = db.query(OrderConfirmation).filter(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user.id,
        ).first()

        if not confirmation:
            raise ValueError("Invalid confirmation ID.")

        if confirmation.used:
            raise ValueError("This confirmation has already been used.")

        if confirmation.expires_at < datetime.utcnow():
            raise ValueError("Confirmation expired. Preview your order again.")

        if confirmation.total_amount > 2000 and not confirm_over_2000:
            raise ValueError(
                "The order exceeds ₹2,000. Ask the user for additional confirmation."
            )

        cart = get_cart(db, user)
        snapshot, total, restaurant_id = build_snapshot(db, user, cart)

        if snapshot != confirmation.cart_snapshot:
            raise ValueError(
                "Your cart changed after preview. Create a new preview."
            )

        if round(total, 2) != round(confirmation.total_amount, 2):
            raise ValueError("Order total changed. Create a new preview.")

        if not user.address:
            raise ValueError("Please add a delivery address before ordering.")

        order_id = str(uuid.uuid4())

        order = Order(
            id=order_id,
            user_id=user.id,
            restaurant_id=restaurant_id,
            status="PLACED",
            total_amount=total,
            delivery_address=user.address,
        )
        db.add(order)

        for line in snapshot:
            db.add(OrderItem(
                order_id=order_id,
                dish_id=line["dish_id"],
                dish_name=line["name"],
                quantity=line["quantity"],
                unit_price=line["unit_price"],
            ))

        for item, _ in get_cart_lines(db, cart):
            db.delete(item)

        confirmation.used = True
        db.commit()

        return {
            "message": "Order placed successfully.",
            "order_id": order_id,
            "status": "PLACED",
            "total": total,
        }
@mcp.tool()
async def track_order(order_id: str) -> dict:
    """Track an order belonging to the authenticated user."""
    with SessionLocal() as db:
        user = get_user(db)

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id,
        ).first()

        if not order:
            raise ValueError("Order not found.")

        return {
            "order_id": order.id,
            "status": order.status,
            "total": order.total_amount,
            "delivery_address": order.delivery_address,
            "created_at": str(order.created_at),
        }
@mcp.tool()
async def cancel_order(order_id: str) -> dict:
    """Cancel the user's order if it has not progressed beyond acceptance."""
    with SessionLocal() as db:
        user = get_user(db)

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id,
        ).first()

        if not order:
            raise ValueError("Order not found.")

        if order.status not in ("PLACED", "ACCEPTED"):
            raise ValueError(
                "This order can no longer be cancelled at its current status."
            )

        order.status = "CANCELLED"
        db.commit()

        return {
            "order_id": order.id,
            "status": "CANCELLED",
            "message": "Order cancelled successfully.",
        }


mcp_asgi_app = AuthenticatedMCP(mcp.streamable_http_app())
