
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.models import Restaurant, Dish


@pytest.fixture
def test_environment():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    db = TestingSessionLocal()

    restaurant = Restaurant(
        id="TEST_R001",
        name="Test Tiffin House",
        city="Hyderabad",
        cuisine="South Indian",
        description="Test restaurant",
        rating=4.5,
        is_open=True,
        price_band=1
    )

    db.add(restaurant)

    db.add_all([
        Dish(
            id="TEST_D001",
            restaurant_id="TEST_R001",
            name="Idli",
            veg_type="veg",
            jain_friendly=True,
            spice_level=1,
            allergens=[],
            price=50,
            prep_minutes=10,
            rating=4.5
        ),
        Dish(
            id="TEST_D002",
            restaurant_id="TEST_R001",
            name="Chicken Curry",
            veg_type="nonveg",
            jain_friendly=False,
            spice_level=3,
            allergens=[],
            price=200,
            prep_minutes=20,
            rating=4.2
        )
    ])

    db.commit()
    db.close()

    client = TestClient(app)

    yield client

    client.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def auth_headers(test_environment):
    response = test_environment.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Hyderabad",
            "budget": 500
        }
    )

    assert response.status_code == 200

    token = response.json()["token"]

    return {"Authorization": f"Bearer {token}"}


# Test homepage
def test_home_endpoint(test_environment):
    response = test_environment.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "<html" in response.text.lower()


# Test health endpoint
def test_health_endpoint(test_environment):
    response = test_environment.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# Test registration and login
def test_register_and_login(test_environment):
    registration = test_environment.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "testuser@example.com",
            "password": "testpass123",
            "address": "Hyderabad",
            "city": "Hyderabad",
            "diet": "veg",
            "allergens": [],
            "budget": 500
        }
    )

    assert registration.status_code == 200
    assert "token" in registration.json()

    login = test_environment.post(
        "/api/auth/login",
        json={
            "email": "testuser@example.com",
            "password": "testpass123"
        }
    )

    assert login.status_code == 200
    assert "token" in login.json()


# Test incorrect password
def test_login_rejects_wrong_password(test_environment):
    test_environment.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "wrongpass@example.com",
            "password": "correct123",
            "address": "Hyderabad",
            "city": "Hyderabad",
            "diet": "veg",
            "allergens": [],
            "budget": 500
        }
    )

    response = test_environment.post(
        "/api/auth/login",
        json={
            "email": "wrongpass@example.com",
            "password": "incorrect123"
        }
    )

    assert response.status_code == 401


# Test restaurant search and vegetarian menu
def test_restaurant_search_and_vegetarian_menu(
    test_environment, auth_headers
):
    search = test_environment.get(
        "/api/restaurants",
        params={"veg": True},
        headers=auth_headers
    )

    assert search.status_code == 200
    assert search.json()["count"] == 1

    menu = test_environment.get(
        "/api/restaurants/TEST_R001/menu",
        headers=auth_headers
    )

    assert menu.status_code == 200
    dishes = menu.json()["dishes"]

    assert any(dish["name"] == "Idli" for dish in dishes)

    assert not any(
        dish["name"] == "Chicken Curry" for dish in dishes
    )


# Test vegetarian user cannot add nonvegetarian dish
def test_cart_rejects_nonvegetarian_dish(
    test_environment, auth_headers
):
    response = test_environment.post(
        "/api/cart/items",
        json={"dish_id": "TEST_D002", "quantity": 1},
        headers=auth_headers
    )

    assert response.status_code == 400


# Test invalid quantity
def test_cart_rejects_invalid_quantity(
    test_environment, auth_headers
):
    response = test_environment.post(
        "/api/cart/items",
        json={"dish_id": "TEST_D001", "quantity": 0},
        headers=auth_headers
    )

    assert response.status_code == 422


# Test order preview, placement, tracking and cancellation
def test_order_preview_place_track_and_cancel(
    test_environment, auth_headers
):
    add = test_environment.post(
        "/api/cart/items",
        json={"dish_id": "TEST_D001", "quantity": 2},
        headers=auth_headers
    )

    assert add.status_code == 200

    cart = test_environment.get(
        "/api/cart",
        headers=auth_headers
    )

    assert cart.status_code == 200
    assert cart.json()["total_amount"] == 100

    preview = test_environment.post(
        "/api/orders/preview",
        headers=auth_headers
    )

    assert preview.status_code == 200
    preview_data = preview.json()
    assert preview_data["total_amount"] == 100

    place = test_environment.post(
        "/api/orders/place",
        json={
            "confirmation_id": preview_data["confirmation_id"]
        },
        headers=auth_headers
    )

    assert place.status_code == 200
    order_id = place.json()["order_id"]
    assert place.json()["status"] == "PLACED"

    duplicate = test_environment.post(
        "/api/orders/place",
        json={
            "confirmation_id": preview_data["confirmation_id"]
        },
        headers=auth_headers
    )

    assert duplicate.status_code == 400

    track = test_environment.get(
        f"/api/orders/{order_id}",
        headers=auth_headers
    )

    assert track.status_code == 200
    assert track.json()["status"] == "PLACED"

    cancel = test_environment.post(
        f"/api/orders/{order_id}/cancel",
        headers=auth_headers
    )

    assert cancel.status_code == 200
    assert cancel.json()["status"] == "CANCELLED"


# Test protected endpoint rejects missing token
def test_protected_endpoint_rejects_missing_token(
    test_environment
):
    response = test_environment.get("/api/cart")

    assert response.status_code in (401, 403)
