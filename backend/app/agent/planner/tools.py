"""Typed Tool Layer with Risk Tiers (T0, T1, T2).

No Swiggy MCP, payment, or arbitrary outbound network tools are exposed here.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional, Type, Union

from pydantic import BaseModel, ConfigDict, Field


class RiskTier(str, Enum):
    T0 = "T0"  # Read / chat / clarify (no side effects)
    T1 = "T1"  # Reversible cart / preference edits
    T2 = "T2"  # Irreversible or money / address / subscription


class SearchMenuArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=120)
    prefer_veg: Optional[bool] = None
    budget_rupees: Optional[int] = Field(default=None, ge=10, le=5000)


class ShowCartArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ViewDabbaMenuArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    day: Optional[str] = Field(default=None, max_length=20)


class CheckCreditsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OrderStatusArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AddItemArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(default=1, ge=1, le=10)
    restaurant_name: Optional[str] = Field(default=None, max_length=120)


class RemoveItemArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_name: str = Field(min_length=1, max_length=120)


class UpdateQuantityArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(ge=1, le=10)


class UndoCartArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VoteMenuArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_name: str = Field(min_length=1, max_length=120)
    day: Optional[str] = Field(default=None, max_length=20)


class SetDropPointArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    drop_point: str = Field(min_length=1, max_length=120)


class SetAddressArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    address_label: str = Field(min_length=1, max_length=80)


class SubscribePlanArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_id: Optional[str] = Field(default=None, max_length=64)
    drop_point: Optional[str] = Field(default=None, max_length=120)


class PlaceOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: bool = False


class CancelOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: bool = False


ToolName = Literal[
    "search_menu",
    "show_cart",
    "view_dabba_menu",
    "check_credits",
    "order_status",
    "add_item",
    "remove_item",
    "update_quantity",
    "undo_cart",
    "vote_menu",
    "set_drop_point",
    "set_address",
    "subscribe_plan",
    "place_order",
    "cancel_order",
]

TOOL_REGISTRY: dict[str, tuple[RiskTier, Type[BaseModel]]] = {
    # T0: Read / no side effects
    "search_menu": (RiskTier.T0, SearchMenuArgs),
    "show_cart": (RiskTier.T0, ShowCartArgs),
    "view_dabba_menu": (RiskTier.T0, ViewDabbaMenuArgs),
    "check_credits": (RiskTier.T0, CheckCreditsArgs),
    "order_status": (RiskTier.T0, OrderStatusArgs),
    # T1: Reversible cart / vote edits
    "add_item": (RiskTier.T1, AddItemArgs),
    "remove_item": (RiskTier.T1, RemoveItemArgs),
    "update_quantity": (RiskTier.T1, UpdateQuantityArgs),
    "undo_cart": (RiskTier.T1, UndoCartArgs),
    "vote_menu": (RiskTier.T1, VoteMenuArgs),
    # T2: Irreversible / money / address
    "set_drop_point": (RiskTier.T2, SetDropPointArgs),
    "set_address": (RiskTier.T2, SetAddressArgs),
    "subscribe_plan": (RiskTier.T2, SubscribePlanArgs),
    "place_order": (RiskTier.T2, PlaceOrderArgs),
    "cancel_order": (RiskTier.T2, CancelOrderArgs),
}


class PlannedToolCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: str
    args: dict = Field(default_factory=dict)


class PlannerOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool_calls: list[PlannedToolCall] = Field(default_factory=list)
    clarifying_question: Optional[str] = Field(default=None, max_length=300)
