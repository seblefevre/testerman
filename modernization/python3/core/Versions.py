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
Testerman server and logical interface version information.
"""

#: Main Testerman Server implementation version
TESTERMAN_SERVER_VERSION = '3.0.0'

#: Logical API versions. Each interface has its own independent version.
TESTERMAN_RUN_API_VERSION = '1.0'
TESTERMAN_EVENTS_API_VERSION = '1.0'
TE_LOG_API_VERSION = '1.0'


def getServerVersion() -> str:
    """Returns the Testerman Server implementation version."""
    return TESTERMAN_SERVER_VERSION


def getTestermanRunApiVersion() -> str:
    """Returns the TESTERMAN-RUN management API version."""
    return TESTERMAN_RUN_API_VERSION


def getTestermanEventsApiVersion() -> str:
    """Returns the TESTERMAN-EVENTS client event API version."""
    return TESTERMAN_EVENTS_API_VERSION


def getTeLogApiVersion() -> str:
    """Returns the TE-LOG ingestion API version."""
    return TE_LOG_API_VERSION
