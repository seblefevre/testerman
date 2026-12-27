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

    def test_agent_controller_version(self):
        """Agent controller version should be a string."""
        version = Versions.getAgentControllerVersion()
        assert isinstance(version, str)

    def test_xc_version(self):
        """Xc API version should be a string."""
        version = Versions.getXcVersion()
        assert isinstance(version, str)
        assert '.' in version

    def test_ws_version(self):
        """WebServices API version should be a string."""
        version = Versions.getWsVersion()
        assert isinstance(version, str)

    def test_il_version(self):
        """IL version should be a string."""
        version = Versions.getIlVersion()
        assert isinstance(version, str)

    def test_xa_version(self):
        """Xa version should be a string."""
        version = Versions.getXaVersion()
        assert isinstance(version, str)

    def test_rest_api_version(self):
        """REST API version should be a string."""
        version = Versions.getRestApiVersion()
        assert isinstance(version, str)
        assert version == '1.0'

    def test_grpc_api_version(self):
        """gRPC API version should be a string."""
        version = Versions.getGrpcApiVersion()
        assert isinstance(version, str)
        assert version == '1.0'

    def test_websocket_api_version(self):
        """WebSocket API version should be a string."""
        version = Versions.getWebSocketApiVersion()
        assert isinstance(version, str)
        assert version == '1.0'
