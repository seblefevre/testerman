#!/usr/bin/env python
# -*- coding: utf-8 -*-
##
# This file is part of Testerman, a test automation system.
# Copyright (c) 2017 Sebastien Lefevre and other contributors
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

##
# Ws implemented as a REST-like API so that modern web-based clients
# can be implemented too
##

import ConfigManager
import WebServices
import WebServer

class WsApiApplication(WebServer.WebApplicationBase):
	"""
	A REST-like wrapper over our set of core Ws functions.
	"""
	pass
	
