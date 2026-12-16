"""
Turn any document type's Pydantic model into a JSON schema both APIs accept.

Lives in the engine (not in a pack) because every document type needs it.
"""
from pydantic import BaseModel


def json_schema(model: type[BaseModel]) -> dict:
    """Pydantic's schema, cleaned up for Claude and OpenAI structured output.

    - Inlines nested models ($defs/$ref) so the schema is one flat object.
    - Drops Pydantic's auto-generated "title" keys (noise for the model).
    """
    raw = model.model_json_schema()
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
