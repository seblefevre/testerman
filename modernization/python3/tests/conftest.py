#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
conftest.py - pytest configuration and shared fixtures.
"""

import sys
import os

# Add core module to path for tests
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


def pytest_configure(config):
    """Configure pytest."""
    config.addinivalue_line(
        "markers",
        "integration: mark test as an integration test (deselect with '-m \"not integration\"')"
    )
    config.addinivalue_line(
        "markers",
        "unit: mark test as a unit test"
    )


# Shared fixtures can be added here
