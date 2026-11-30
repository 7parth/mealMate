"""initial schema

Revision ID: 0001
Revises:
Create Date: 2025-01-01 00:00:00
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enums
    diet_type = sa.Enum("veg", "non_veg", name="diettype")
    spice_level = sa.Enum("mild", "medium", "hot", "very_hot", name="spicelevel")
    platform_enum = sa.Enum("swiggy", "zomato", name="platform")
    session_status = sa.Enum("active", "confirmed", "cancelled", name="sessionstatus")
    order_status = sa.Enum(
        "pending_confirmation", "confirmed", "cancelled", name="orderstatus"
    )

    op.create_table(
        "restaurants",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("cuisine", sa.String(80), nullable=False),
        sa.Column("rating_tenths", sa.Integer, nullable=False),
        sa.Column("locality", sa.String(120), nullable=False),
        sa.Column(
            "created_at", sa.DateTime, server_default=sa.func.now(), nullable=False
        ),
    )

    op.create_table(
        "dishes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "restaurant_id",
            sa.Integer,
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("diet_type", diet_type, nullable=False),
        sa.Column("spice_level", spice_level, nullable=False),
        sa.Column("base_price_paise", sa.Integer, nullable=False),
        sa.Column("is_available", sa.Boolean, nullable=False, server_default="true"),
    )

    op.create_table(
        "platform_listings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "dish_id",
            sa.Integer,
            sa.ForeignKey("dishes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("platform", platform_enum, nullable=False),
        sa.Column("item_price_paise", sa.Integer, nullable=False),
        sa.Column("delivery_fee_paise", sa.Integer, nullable=False),
        sa.Column("platform_fee_paise", sa.Integer, nullable=False),
        sa.Column("packaging_fee_paise", sa.Integer, nullable=False),
        sa.Column("tax_paise", sa.Integer, nullable=False),
        sa.Column(
            "coupon_discount_paise", sa.Integer, nullable=False, server_default="0"
        ),
        sa.Column("delivery_time_minutes", sa.Integer, nullable=False),
        sa.Column("is_available", sa.Boolean, nullable=False, server_default="true"),
        sa.UniqueConstraint("dish_id", "platform", name="uq_dish_platform"),
    )

    op.create_table(
        "conversation_sessions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "status", session_status, nullable=False, server_default="active"
        ),
        sa.Column("language", sa.String(10), nullable=False, server_default="en-IN"),
        sa.Column(
            "created_at", sa.DateTime, server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime, server_default=sa.func.now(), nullable=False
        ),
        sa.Column("state_json", sa.Text, nullable=True),
    )

    op.create_table(
        "cart_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "session_id",
            sa.String(64),
            sa.ForeignKey("conversation_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "listing_id",
            sa.Integer,
            sa.ForeignKey("platform_listings.id"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Integer, nullable=False, server_default="1"),
        sa.Column("person_name", sa.String(80), nullable=True),
    )

    op.create_table(
        "demo_orders",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "session_id",
            sa.String(64),
            sa.ForeignKey("conversation_sessions.id"),
            nullable=False,
        ),
        sa.Column("platform", platform_enum, nullable=False),
        sa.Column("delivery_address", sa.Text, nullable=False),
        sa.Column("items_total_paise", sa.Integer, nullable=False),
        sa.Column("delivery_fee_paise", sa.Integer, nullable=False),
        sa.Column("platform_fee_paise", sa.Integer, nullable=False),
        sa.Column("packaging_fee_paise", sa.Integer, nullable=False),
        sa.Column("tax_paise", sa.Integer, nullable=False),
        sa.Column(
            "discount_paise", sa.Integer, nullable=False, server_default="0"
        ),
        sa.Column("grand_total_paise", sa.Integer, nullable=False),
        sa.Column(
            "status",
            order_status,
            nullable=False,
            server_default="pending_confirmation",
        ),
        sa.Column(
            "created_at", sa.DateTime, server_default=sa.func.now(), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_table("demo_orders")
    op.drop_table("cart_items")
    op.drop_table("conversation_sessions")
    op.drop_table("platform_listings")
    op.drop_table("dishes")
    op.drop_table("restaurants")
    for name in ("diettype", "spicelevel", "platform", "sessionstatus", "orderstatus"):
        sa.Enum(name=name).drop(op.get_bind(), checkfirst=True)
