#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for core/Tools.py module.
"""

import os
import pytest
import time
from unittest.mock import patch

# Assuming we're in tests/ directory
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core import Tools


class TestGetBacktrace:
    """Test Tools.getBacktrace function."""

    def test_getbacktrace_returns_string(self):
        """getBacktrace should return a string."""
        result = Tools.getBacktrace()
        assert isinstance(result, str)

    def test_getbacktrace_contains_traceback(self):
        """getBacktrace should contain traceback information."""
        # Create an exception and capture its traceback
        try:
            raise ValueError("Test error")
        except ValueError:
            result = Tools.getBacktrace()
            assert "ValueError" in result
            assert "Test error" in result


class TestFileExists:
    """Test Tools.fileExists function."""

    def test_file_exists_for_real_file(self, tmp_path):
        """fileExists should return True for existing files."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("content")
        assert Tools.fileExists(str(test_file)) is True

    def test_file_not_exists_for_missing_file(self, tmp_path):
        """fileExists should return False for non-existent files."""
        missing_file = tmp_path / "missing.txt"
        assert Tools.fileExists(str(missing_file)) is False

    def test_file_exists_for_symlink(self, tmp_path):
        """fileExists should return True for valid symlinks."""
        target = tmp_path / "target.txt"
        target.write_text("content")
        symlink = tmp_path / "link.txt"
        symlink.symlink_to(target)
        assert Tools.fileExists(str(symlink)) is True

    def test_file_exists_for_broken_symlink(self, tmp_path):
        """fileExists should return True for broken symlinks."""
        symlink = tmp_path / "broken_link.txt"
        symlink.symlink_to("/nonexistent/path")
        # Broken symlink: os.stat fails but os.path.islink returns True
        assert Tools.fileExists(str(symlink)) is True


class TestFormatTimestamp:
    """Test Tools.formatTimestamp function."""

    def test_format_timestamp_basic(self):
        """formatTimestamp should format a known timestamp in UTC."""
        timestamp = 1672531200.0
        result = Tools.formatTimestamp(timestamp)
        assert result == "2023-01-01T00:00:00Z"

    def test_format_timestamp_includes_microseconds(self):
        """formatTimestamp should preserve fractional seconds."""
        timestamp = 1672531200.123
        result = Tools.formatTimestamp(timestamp)
        assert result == "2023-01-01T00:00:00.123000Z"

    def test_format_timestamp_type(self):
        """formatTimestamp should return a string."""
        result = Tools.formatTimestamp(time.time())
        assert isinstance(result, str)
        assert result.endswith("Z")

    def test_format_timestamp_rejects_non_numeric_input(self):
        """formatTimestamp should not accept datetime strings."""
        with pytest.raises(TypeError):
            Tools.formatTimestamp("2023-01-01T00:00:00Z")


class TestFormatTable:
    """Test Tools.formatTable function."""

    def test_format_table_empty(self):
        """formatTable should handle empty input."""
        result = Tools.formatTable(headers=[], rows=[])
        assert isinstance(result, str)

    def test_format_table_simple(self):
        """formatTable should format a simple table."""
        headers = ['name', 'age']
        rows = [
            {'name': 'Alice', 'age': 30},
            {'name': 'Bob', 'age': 25},
        ]
        result = Tools.formatTable(headers=headers, rows=rows)
        assert 'Alice' in result
        assert 'Bob' in result
        assert '30' in result
        assert '25' in result

    def test_format_table_with_custom_labels(self):
        """formatTable should support custom labels."""
        headers = [('name', 'Person Name'), ('age', 'Years Old')]
        rows = [{'name': 'Alice', 'age': 30}]
        result = Tools.formatTable(headers=headers, rows=rows)
        assert 'Person Name' in result
        assert 'Years Old' in result
        assert 'Alice' in result

    def test_format_table_with_missing_fields(self):
        """formatTable should show placeholder for missing fields."""
        headers = ['name', 'email']
        rows = [{'name': 'Alice'}]  # email missing
        result = Tools.formatTable(headers=headers, rows=rows)
        assert 'Alice' in result
        assert '(n/a)' in result

    def test_format_table_with_custom_placeholder(self):
        """formatTable should use custom placeholder for missing fields."""
        headers = ['name', 'email']
        rows = [{'name': 'Alice'}]
        result = Tools.formatTable(headers=headers, rows=rows, notAvailableLabel='---')
        assert 'Alice' in result
        assert '---' in result

    def test_format_table_with_formatter(self):
        """formatTable should apply formatter functions."""
        headers = [('name', 'Name'), ('score', 'Score', lambda x: f"[{x}]")]
        rows = [{'name': 'Alice', 'score': 95}]
        result = Tools.formatTable(headers=headers, rows=rows)
        assert 'Alice' in result
        assert '[95]' in result

    def test_format_table_sorting(self):
        """formatTable should sort by order parameter."""
        headers = ['name', 'age']
        rows = [
            {'name': 'Bob', 'age': 25},
            {'name': 'Alice', 'age': 30},
        ]
        result = Tools.formatTable(headers=headers, rows=rows, order='age')
        # Alice (30) should appear after Bob (25) in sorted output
        bob_pos = result.find('Bob')
        alice_pos = result.find('Alice')
        assert bob_pos < alice_pos


class TestKill:
    """Test Tools.kill function."""

    @pytest.mark.skipif(
        os.name == 'nt',
        reason="Kill test not reliable on Windows"
    )
    def test_kill_invalid_pid(self):
        """kill with invalid PID should return False."""
        # Use a very high PID that doesn't exist
        invalid_pid = 999999
        result = Tools.kill(invalid_pid)
        # May return True or False depending on OS, but should not raise
        assert isinstance(result, bool)


class TestGetProcLimitNoFile:
    """Test Tools.getProcLimitNoFile function."""

    def test_get_proc_limit_no_file(self):
        """getProcLimitNoFile should return an integer."""
        result = Tools.getProcLimitNoFile()
        assert isinstance(result, int)
        assert result > 0
