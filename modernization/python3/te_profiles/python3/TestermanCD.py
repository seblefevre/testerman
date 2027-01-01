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

##
# Python 3 port of core/TestermanCD.py
# Codec Dispatcher - thin wrapper around CodecManager for TTCN-3 layer.
#
# No Python 2→3 changes needed in this file itself; it's a clean wrapper.
##

import CodecManager
import TestermanTCI
from CodecManager import CodecNotFoundException

# Importing the bundled codecs registers them with the same manager used by
# external codec plugins. The complete plugin tree is bundled beside this
# module in both directory and egg execution.
from plugins.codecs import (  # noqa: F401
	BuiltinCodecs,
	Gzip,
	Http,
	MapCodec,
	Rtsp,
	Sdp,
	Sip,
	SipBasic,
	SmsTpdu,
	SnmpCodecs,
	TcapCodec,
	Telephony,
	XerLite,
)

CodecManager.instance().setLogCallback(lambda x: TestermanTCI.logInternal("CD: %s" % x))

def instance():
	return CodecManager.instance()

def alias(name, codec, **kwargs):
	return CodecManager.alias(name, codec, **kwargs)

def registerCodecClass(name, class_):
	return CodecManager.registerCodecClass(name, class_)

def encode(name, template):
	return CodecManager.encode(name, template)

def decode(name, data):
	return CodecManager.decode(name, data)
