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
Testerman server and protocol version information - Python 3 port.
"""

#: Main TS implementation version
TESTERMAN_SERVER_VERSION = '1.4.8-py3.0'

#: Main TACS implementation version
TESTERMAN_AGENT_CONTROLLER_VERSION = '1.4.0-py3.0'

#: API versions: major.minor
#: major += 1 if not backward compatible,
#: minor += 1 if feature-enriched, backward compatible
XC_VERSION = '1.1'
IA_VERSION = '1.1'
IL_VERSION = '1.0'
XA_VERSION = '1.1'

# Modern API versions for Python 3
REST_API_VERSION = '1.0'
GRPC_API_VERSION = '1.0'
WEBSOCKET_API_VERSION = '1.0'


def getServerVersion() -> str:
    """Returns the Testerman Server version."""
    return TESTERMAN_SERVER_VERSION


def getXcVersion() -> str:
    """Returns the Xc (event) interface API version."""
    return XC_VERSION


def getWsVersion() -> str:
    """Returns the WebServices (Ws) interface API version."""
    # Lazy import to avoid circular dependencies
    try:
        import WebServices
        return WebServices.WS_VERSION
    except (ImportError, AttributeError):
        return '1.8'


def getAgentControllerVersion() -> str:
    """Returns the Agent Controller (TACS) version."""
    return TESTERMAN_AGENT_CONTROLLER_VERSION


def getIlVersion() -> str:
    """Returns the IL (Test Logger) interface API version."""
    return IL_VERSION


def getXaVersion() -> str:
    """Returns the Xa (Agent) interface API version."""
    return XA_VERSION


def getRestApiVersion() -> str:
    """Returns the REST API version (Python 3+)."""
    return REST_API_VERSION


def getGrpcApiVersion() -> str:
    """Returns the gRPC API version (Python 3+)."""
    return GRPC_API_VERSION


def getWebSocketApiVersion() -> str:
    """Returns the WebSocket API version (Python 3+)."""
    return WEBSOCKET_API_VERSION
