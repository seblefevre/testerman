#!/usr/bin/env python3
# -*- coding: utf-8 -*-
##
# This file is part of Testerman, a test automation system.
# Copyright (c) 2008,2009,2010 Sebastien Lefevre and other contributors
#
# This program is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free Software
# Foundation; either version 2 of the License, or (at your option) any later
# version.
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more
# details.
##

"""
Some basic tools - Python 3 port.

Minimal core utilities for Testerman.
"""

import glob
import os
import re
import resource
import time
import traceback
from datetime import datetime, timezone
from io import StringIO
from typing import Any, Optional


def getBacktrace() -> str:
    """
    Gets the current backtrace as a string.
    
    Returns:
        str: The current Python stack trace.
    """
    backtrace = StringIO()
    traceback.print_exc(None, backtrace)
    ret = backtrace.getvalue()
    backtrace.close()
    return ret


def fileExists(f: str) -> bool:
    """
    Check if a file or symlink exists.
    
    Args:
        f: File path.
        
    Returns:
        bool: True if file exists or is a valid symlink.
    """
    try:
        os.stat(f)
        return True
    except OSError:
        return os.path.islink(f)


# Pretty formatters

def _asDatetime(value: Any) -> datetime:
    """Convert a datetime, Unix timestamp, or ISO string to a datetime."""
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, bool):
        raise TypeError("Boolean values are not datetimes")
    elif isinstance(value, (int, float)):
        dt = datetime.fromtimestamp(value, tz=timezone.utc)
    elif isinstance(value, str):
        try:
            dt = datetime.fromtimestamp(float(value), tz=timezone.utc)
        except ValueError:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        raise TypeError(f"Unsupported datetime value: {type(value)!r}")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def formatIsoDatetime(value: Any) -> Optional[str]:
    """Format a datetime or Unix timestamp as UTC ISO 8601 with a Z suffix."""
    if value is None:
        return None
    return _asDatetime(value).isoformat().replace("+00:00", "Z")


def parseIsoDatetime(value: Any) -> float:
    """Return a datetime or Unix timestamp as a numeric Unix timestamp."""
    if value is None:
        raise ValueError("A datetime value is required")
    return _asDatetime(value).timestamp()


def formatTimestamp(timestamp: float) -> str:
    """
    Format a Unix timestamp to a readable string.
    
    Args:
        timestamp: Unix epoch timestamp.
        
    Returns:
        str: Formatted timestamp (YYYYMMdd HH:MM:SS.mmm).
    """
    return time.strftime(
        "%Y%m%d %H:%M:%S",
        time.localtime(timestamp)
    ) + ".%3.3d" % int((timestamp * 1000) % 1000)


def formatTable(
    headers=None,
    rows=None,
    order=None,
    notAvailableLabel="(n/a)"
) -> str:
    """
    Pretty format a list of dicts as a table.
    
    Args:
        headers: List of column headers. Each can be:
            - str: Simple column name (used for both key and label)
            - tuple: (key, label) or (key, label, formatter_fn)
        rows: List of dicts to display.
        order: Optional dict key to sort by.
        notAvailableLabel: String to display for missing values.
        
    Returns:
        str: Formatted table string.
    """
    if headers is None:
        headers = []
    if rows is None:
        rows = []
    
    def formatRow(cols, widths):
        """Format a single row with padded columns."""
        line = " %s%s " % (cols[0], (widths[0] - len(cols[0])) * ' ')
        for i in range(1, len(cols)):
            line = line + "| %s%s " % (cols[i], (widths[i] - len(cols[i])) * ' ')
        return line

    def expand(header):
        """Extract name, label, and formatter from header entry."""
        if isinstance(header, tuple):
            if len(header) == 2:
                return header[0], header[1], lambda x: str(x)
            elif len(header) == 3:
                return header
            else:
                raise ValueError("Invalid header: must be 2 or 3 elements")
        else:
            return header, header, lambda x: str(x)

    headers = [expand(h) for h in headers]

    # Initialize column widths
    colLabels = []
    widths = []
    for name, label, _ in headers:
        widths.append(len(label))
        colLabels.append(label)

    if order:
        rows = sorted(rows, key=lambda x: x.get(order, ""))

    lines = []
    for entry in rows:
        i = 0
        line_cols = []
        for name, label, formatter in headers:
            if name in entry:
                e = formatter(entry[name])
                if len(e) > widths[i]:
                    widths[i] = len(e)
                line_cols.append(e)
            else:
                line_cols.append(notAvailableLabel)
            i += 1
        lines.append(line_cols)

    # Display header
    res = formatRow(colLabels, widths)
    res += "\n" + '-' * len(res) + "\n"

    # Display rows
    for line in lines:
        res += formatRow(line, widths) + "\n"

    return res


def kill(pid: int) -> bool:
    """
    Kill a process by PID. Platform-specific implementation.
    
    Args:
        pid: Process ID to kill.
        
    Returns:
        bool: True if kill succeeded.
    """
    import os
    import signal
    import sys
    
    try:
        if sys.platform in ['win32', 'cygwin']:
            os.system(f"taskkill /PID {pid} /F")
        else:
            os.kill(pid, signal.SIGKILL)
        return True
    except OSError:
        return False


def getProcLimitNoFile() -> int:
    """
    Get the maximum number of open file descriptors for current process.
    
    Returns:
        int: Limit in bytes.
    """
    try:
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        return hard
    except Exception:
        return 1024  # Safe default
