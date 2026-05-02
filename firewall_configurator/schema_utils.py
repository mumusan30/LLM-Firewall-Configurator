from copy import deepcopy
from typing import Any, Type

from pydantic import BaseModel


def build_safe_response_schema(model_class: Type[BaseModel]) -> dict[str, Any]:
    """移除 Gemini schema 中容易触发校验报错的字段。"""

    raw_schema = deepcopy(model_class.model_json_schema())
    return _clean_schema(raw_schema)


def _clean_schema(value: Any) -> Any:
    if isinstance(value, dict):
        value.pop("additionalProperties", None)
        value.pop("title", None)
        for key, nested_value in list(value.items()):
            value[key] = _clean_schema(nested_value)
        return value

    if isinstance(value, list):
        return [_clean_schema(item) for item in value]

    return value
