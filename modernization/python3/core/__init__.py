#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Testerman Core - Python 3 port.

Minimal core modules for Testerman server, excluding web clients,
GUI clients, probes, and agent implementations.

This is part of the modernization effort to port Testerman to Python 3
with a REST + WebSocket client interface and gRPC agent protocol.
"""

__version__ = '1.4.8-py3.0'
__author__ = 'Sebastien Lefevre'
__license__ = 'GPL-2.0'

# Core module exports
from . import ConfigManager
from . import CounterManager
from . import Tools
from . import Versions

__all__ = [
    'ConfigManager',
    'CounterManager',
    'Tools',
    'Versions',
]
