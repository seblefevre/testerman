# -*- coding: utf-8 -*-
"""Shared imports and Python 3 value conversion helpers for codec plugins."""

try:
    # Generated TEs provide CodecManager beside the entry point.
    import CodecManager
except ModuleNotFoundError as exc:
    if exc.name != "CodecManager":
        raise
    # Installed agents can reuse the same plugin package.
    from te_profiles.python3 import CodecManager


def is_binary(value):
    """Return whether *value* is a Python 3 binary value."""
    return isinstance(value, (bytes, bytearray, memoryview))


def as_bytes(value, encoding="utf-8"):
    """Convert text or a binary value to ``bytes``."""
    if isinstance(value, bytes):
        return value
    if isinstance(value, (bytearray, memoryview)):
        return bytes(value)
    if isinstance(value, str):
        return value.encode(encoding)
    raise TypeError("expected str or bytes-like value")


def as_text(value, encoding="utf-8"):
    """Convert text or a binary value to ``str``."""
    if isinstance(value, str):
        return value
    if is_binary(value):
        return bytes(value).decode(encoding)
    raise TypeError("expected str or bytes-like value")


def text_value(value, encoding="utf-8"):
    """Convert a scalar template value to text for a text protocol."""
    if isinstance(value, str):
        return value
    if is_binary(value):
        return bytes(value).decode(encoding)
    return str(value)
