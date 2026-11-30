"""SQLAlchemy ORM models for MealMate AI.

Money is stored as integer paise (1 INR = 100 paise) throughout.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# ── Enums ─────────────────────────────────────────────────────────────────────

class DietType(str, enum.Enum):
    veg = "veg"
    non_veg = "non_veg"


class SpiceLevel(str, enum.Enum):
    mild = "mild"
    medium = "medium"
    hot = "hot"
    very_hot = "very_hot"


class Platform(str, enum.Enum):
    swiggy = "swiggy"
    zomato = "zomato"


class SessionStatus(str, enum.Enum):
    active = "active"
    confirmed = "confirmed"
    cancelled = "cancelled"


class OrderStatus(str, enum.Enum):
    pending_confirmation = "pending_confirmation"
    confirmed = "confirmed"
    cancelled = "cancelled"


# ── Restaurant ────────────────────────────────────────────────────────────────

class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    cuisine: Mapped[str] = mapped_column(String(80), nullable=False)
    # Rating stored as integer tenths (e.g. 43 = 4.3 stars)
    rating_tenths: Mapped[int] = mapped_column(Integer, nullable=False)
    locality: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    dishes: Mapped[list[Dish]] = relationship(back_populates="restaurant")

    @property
    def rating(self) -> float:
        return self.rating_tenths / 10


# ── Dish ──────────────────────────────────────────────────────────────────────

class Dish(Base):
    __tablename__ = "dishes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    diet_type: Mapped[DietType] = mapped_column(Enum(DietType), nullable=False)
    spice_level: Mapped[SpiceLevel] = mapped_column(Enum(SpiceLevel), nullable=False)
    # Base price in paise — platform listings may override this
    base_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")
    platform_listings: Mapped[list[PlatformListing]] = relationship(
        back_populates="dish"
    )


# ── PlatformListing ───────────────────────────────────────────────────────────
# Per-platform pricing for each dish. All money values in paise.

class PlatformListing(Base):
    __tablename__ = "platform_listings"
    __table_args__ = (
        UniqueConstraint("dish_id", "platform", name="uq_dish_platform"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dish_id: Mapped[int] = mapped_column(
        ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False
    )
    platform: Mapped[Platform] = mapped_column(Enum(Platform), nullable=False)

    # Item price may differ from base (platform surcharge/discount)
    item_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)

    # Fees in paise
    delivery_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    platform_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    packaging_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    # Tax in paise (pre-computed for mock data, 5% GST on food)
    tax_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    # Best available coupon discount in paise (0 = no coupon)
    coupon_discount_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Delivery time estimate in minutes
    delivery_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False)

    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    dish: Mapped[Dish] = relationship(back_populates="platform_listings")


# ── Session ───────────────────────────────────────────────────────────────────

class ConversationSession(Base):
    __tablename__ = "conversation_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus), default=SessionStatus.active, nullable=False
    )
    language: Mapped[str] = mapped_column(String(10), default="en-IN", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # JSON-serialised conversation state (agent graph checkpoint)
    state_json: Mapped[str] = mapped_column(Text, nullable=True)

    cart_items: Mapped[list[CartItem]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    orders: Mapped[list[DemoOrder]] = relationship(back_populates="session")


# ── CartItem ──────────────────────────────────────────────────────────────────

class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_sessions.id", ondelete="CASCADE"), nullable=False
    )
    listing_id: Mapped[int] = mapped_column(
        ForeignKey("platform_listings.id"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Optionally track which person in a group order
    person_name: Mapped[str] = mapped_column(String(80), nullable=True)

    session: Mapped[ConversationSession] = relationship(back_populates="cart_items")
    listing: Mapped[PlatformListing] = relationship()


# ── DemoOrder ─────────────────────────────────────────────────────────────────

class DemoOrder(Base):
    __tablename__ = "demo_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_sessions.id"), nullable=False
    )
    platform: Mapped[Platform] = mapped_column(Enum(Platform), nullable=False)
    delivery_address: Mapped[str] = mapped_column(Text, nullable=False)
    # Snapshot totals in paise
    items_total_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    platform_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    packaging_fee_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    tax_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    grand_total_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus), default=OrderStatus.pending_confirmation, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    session: Mapped[ConversationSession] = relationship(back_populates="orders")
