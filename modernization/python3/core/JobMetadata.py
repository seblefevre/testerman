# -*- coding: utf-8 -*-
"""Canonical job metadata names and compatibility with older records."""

from typing import Any, Dict, Optional


def normalize_job_record(record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Return a job record using the TESTERMAN-RUN metadata names.

    Older records used ``status``, ``te_egg`` and ``te-command-line``. Accept
    those names at the persistence boundary, but emit only canonical names.
    For old records containing both TE paths, ``te_egg`` is the executable
    artifact and therefore takes precedence for ``te_file``.
    """
    if not record:
        return {}

    normalized = dict(record)

    if normalized.get("state") is None and normalized.get("status") is not None:
        normalized["state"] = normalized["status"]
    normalized.pop("status", None)

    if normalized.get("te_egg") is not None:
        normalized["te_file"] = normalized["te_egg"]
    normalized.pop("te_egg", None)

    if (
        normalized.get("te_command_line") is None
        and normalized.get("te-command-line") is not None
    ):
        normalized["te_command_line"] = normalized["te-command-line"]
    normalized.pop("te-command-line", None)

    if (
        normalized.get("te_profile") is None
        and normalized.get("ats_profile") is not None
    ):
        normalized["te_profile"] = normalized["ats_profile"]
    if (
        normalized.get("ats_profile") is None
        and normalized.get("te_profile") is not None
    ):
        normalized["ats_profile"] = normalized["te_profile"]

    return normalized
