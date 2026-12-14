"""
Invoice fields: the "form with fixed boxes" the model must fill in.

This Pydantic model is the single source of truth: the engine turns it into
the JSON schema sent to the API, and uses it again to parse the reply.
Change a field here and both change together.
"""
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str
    quantity: float
    unit_price: float = Field(description="Price per unit, excluding VAT")
    line_total: float = Field(description="Line amount as printed, excluding VAT")


class Invoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Optional[...] = the model may return null. It is still a required key,
    # so the model must make a decision for every field instead of skipping it.
    supplier_name: Optional[str]
    supplier_vat_number: Optional[str] = Field(description="Supplier's VAT registration number, exactly as printed. null if not printed.")
    invoice_number: Optional[str] = Field(description="Invoice / bill reference, exactly as printed, without a leading '#'")
    invoice_date: Optional[str] = Field(description="Issue date as YYYY-MM-DD")
    due_date: Optional[str] = Field(description="Payment due date as YYYY-MM-DD, null if not printed")
    currency: Optional[str] = Field(description="ISO currency code, e.g. EUR")
    line_items: list[LineItem]
    subtotal: Optional[float] = Field(description="Total before VAT")
    vat_amount: Optional[float] = Field(description="Total VAT amount")
    total: Optional[float] = Field(description="Total including VAT, exactly as printed")

