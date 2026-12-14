"""
The "form with fixed boxes" the model must fill in.

One Pydantic model is the single source of truth:
  1. We turn it into a JSON schema and send it to the API (structured output),
     so the reply is guaranteed to have this shape.
  2. We use it again to parse the reply into Python objects, as a second check.
Change a field here and both the API request and the parsing change together.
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


def json_schema() -> dict:
    """Pydantic's schema, cleaned up so both Claude and OpenAI accept it.

    - Inlines nested models ($defs/$ref) so the schema is one flat object.
    - Drops Pydantic's auto-generated "title" keys (noise for the model).
    """
    raw = Invoice.model_json_schema()
    defs = raw.pop("$defs", {})

    def clean(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return clean(defs[node["$ref"].split("/")[-1]])
            return {k: clean(v) for k, v in node.items() if k != "title"}
        if isinstance(node, list):
            return [clean(v) for v in node]
        return node

    return clean(raw)
