# -*- coding: utf-8 -*-
"""Server-owned execution log paths for Testerman jobs."""

import os


EXECUTION_LOG_FILENAME = "execution.jsonl"


def execution_log_path(directory: str) -> str:
    """Return the JSONL log path assigned to a job data directory."""
    return os.path.join(directory, EXECUTION_LOG_FILENAME)
