# -*- coding: utf-8 -*-
"""Profile-independent ATS metadata schema and normalization."""

from typing import Any, Dict, List, Optional


PARAMETER_TYPES = ("boolean", "integer", "string", "float")


def _string_list(value: Any) -> List[str]:
    """Normalize a string or a list of strings to a list of strings."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if item is not None]
    return [str(value)]


def _parameter_default(value: Any, parameter_type: str) -> Any:
    """Convert a default value to the declared parameter type."""
    if parameter_type == "boolean":
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("true", "1", "yes", "on")
    if parameter_type == "integer":
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0
    if parameter_type == "float":
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
    return "" if value is None else str(value)


def normalize_metadata(
    metadata: Optional[Dict[str, Any]],
    ats_profile: str,
) -> Dict[str, Any]:
    """Return the common ATS metadata schema, ignoring unknown fields.

    The public schema is::

        {
            "description": str,
            "groups": [str, ...],
            "prerequisites": [str, ...],
            "ats_profile": str,
            "parameters": [
                {
                    "name": str,
                    "type": "boolean" | "integer" | "string" | "float",
                    "description": str,
                    "default": bool | int | float | str,
                },
                ...
            ],
        }

    Parameters may be supplied as a list of objects or as a name-keyed
    dictionary for compatibility with existing ATS sources.
    """
    metadata = metadata or {}
    raw_parameters = metadata.get("parameters", [])
    if isinstance(raw_parameters, dict):
        raw_parameters = [
            dict(value, name=name) if isinstance(value, dict) else {"name": name, "default": value}
            for name, value in raw_parameters.items()
        ]
    if not isinstance(raw_parameters, list):
        raw_parameters = []

    parameters = []
    for parameter in raw_parameters:
        if not isinstance(parameter, dict):
            continue
        name = parameter.get("name")
        if not name:
            continue
        parameter_type = parameter.get("type", "string")
        if parameter_type not in PARAMETER_TYPES:
            parameter_type = "string"
        parameters.append({
            "name": str(name),
            "type": parameter_type,
            "description": str(parameter.get("description") or ""),
            "default": _parameter_default(parameter.get("default"), parameter_type),
        })

    return {
        "description": str(metadata.get("description") or ""),
        "groups": _string_list(metadata.get("groups")),
        "prerequisites": _string_list(metadata.get("prerequisites")),
        "ats_profile": str(ats_profile),
        "parameters": parameters,
    }
