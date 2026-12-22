"""Strict JSON serialization helpers for Agent Core."""
import json
import math


def _validate_json_value(value, active):
    """Reject values that Python's JSON encoder would silently coerce."""
    value_type = type(value)

    if value is None or value_type in (str, bool, int):
        return

    if value_type is float:
        if not math.isfinite(value):
            raise ValueError("non_finite_number")
        return

    if value_type not in (dict, list):
        raise TypeError("unsupported_json_type")

    object_id = id(value)

    if object_id in active:
        raise ValueError("circular_reference")

    active.add(object_id)

    try:
        if value_type is dict:
            for key, item in value.items():
                if type(key) is not str:
                    raise TypeError("json_object_keys_must_be_strings")
                _validate_json_value(item, active)
        else:
            for item in value:
                _validate_json_value(item, active)
    finally:
        active.remove(object_id)


def strict_json_dumps(value, *, max_bytes=None):
    """Serialize standard JSON values without implicit type coercion."""
    if max_bytes is not None:
        if type(max_bytes) is not int or max_bytes < 1:
            raise ValueError("max_bytes_must_be_positive_integer")

    _validate_json_value(value, set())

    serialized = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )

    encoded = serialized.encode("utf-8")

    if max_bytes is not None and len(encoded) > max_bytes:
        raise ValueError("json_payload_too_large")

    return serialized