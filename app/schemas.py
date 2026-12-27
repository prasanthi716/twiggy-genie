
from pydantic import BaseModel, Field, EmailStr
from typing import Literal


class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=6)
    address: str
    city: str
    diet: Literal["veg", "nonveg", "jain", "eggetarian"] = "veg"
    allergens: list[str] = []
    budget: float = Field(default=500, gt=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = []
    city: str
    budget: float = Field(default=500, gt=0)
