#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Versions module tests.
"""

import os
import pytest
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core import Versions


class TestVersions:
    """Test version information."""

    def test_server_version(self):
        """Server version should use the Testerman 3.0.0 version."""
        version = Versions.getServerVersion()
        assert isinstance(version, str)
        assert version == '3.0.0'

    def test_testerman_run_api_version(self):
        """TESTERMAN-RUN should use its initial logical API version."""
        assert Versions.getTestermanRunApiVersion() == '1.0'

    def test_testerman_events_api_version(self):
        """TESTERMAN-EVENTS should use its initial logical API version."""
        assert Versions.getTestermanEventsApiVersion() == '1.0'

    def test_te_log_api_version(self):
        """TE-LOG should use its initial logical API version."""
        assert Versions.getTeLogApiVersion() == '1.0'
