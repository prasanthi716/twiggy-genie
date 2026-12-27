
import json
from pathlib import Path

from .database import Base, engine, SessionLocal
from .models import Restaurant, Dish


DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_json(filename):
    file_path = DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(
            f"Dataset file not found: {file_path}"
        )

    if file_path.stat().st_size == 0:
        raise ValueError(
            f"{filename} is empty. Copy the original dataset into data/."
        )

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(f"{filename} must contain a JSON list.")

    return data


def seed_database():
    Base.metadata.create_all(bind=engine)

    restaurants_data = load_json("restaurants.json")
    dishes_data = load_json("dishes.json")

    print("Restaurants found:", len(restaurants_data))
    print("Dishes found:", len(dishes_data))

    db = SessionLocal()

    try:
        for item in restaurants_data:
            db.merge(Restaurant(**item))

        # Insert or update dishes next
        for item in dishes_data:
            db.merge(Dish(**item))

        db.commit()

        print("\nDataset loaded successfully!")
        print("Restaurants in database:", db.query(Restaurant).count())
        print("Dishes in database:", db.query(Dish).count())

    except Exception as error:
        db.rollback()
        print("\nDatabase seeding failed:", error)
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
