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
# Python 3 port of core/CodecManager.py
# Codec manager - view from the codecs (either for pyagent-based probes or TE)
#
# Changes from original (Python 2):
# - import StringIO → import io; StringIO.StringIO() → io.StringIO()
# - has_key() → 'in' operator (3 places in CodecManager class)
##


##
# Codec-related exceptions
##
class CodecNotFoundException(Exception): pass

##
# Utilities
##
import traceback
import io

def getBacktrace():
	"""
	Returns the current backtrace.
	"""
	backtrace = io.StringIO()
	traceback.print_exc(None, backtrace)
	ret = backtrace.getvalue()
	backtrace.close()
	return ret

##
# Main Codec Class to implement
##
class Codec:
	"""
	Codec base class for all codec plugins.
	Subclass it to create your own codec.
	"""

	# These constant are used for incremental decoding only.
	DECODING_ERROR = -2
	DECODING_NEED_MORE_DATA = -1
	DECODING_OK = 0

	def __init__(self):
		self._properties = {}

	# Internal use only: called from the CodecManager
	def _setProperty(self, name, value):
		"""
		This function is called by the codec manager or codec adapter
		to inject some properties into the codec instance.
		You should never call this.

		If you need to set default properties in your codec constructor,
		use setDefaultProperty() instead.

		@type  name: string
		@param name: the name of the property to set
		@type  value: obj
		@param value: its associated value
		"""
		self._properties[name] = value

	##
	# Provided for the codec implementor's convenience
	##
	def setDefaultProperty(self, name, value):
		"""
		Use this method to set a default value for your codec properties.

		Properties are codec parameters that can be customized by the
		user from the userland using the define_codec_alias Testerman function.
		Convenient to create multiple variants of the same codec
		(for instance, xml pretty printed or raw, etc).

		@type  name: string
		@param name: the name of the property to set
		@type  value: obj
		@param value: its associated default value
		"""
		self._properties[name] = value

	def getProperty(self, name, defaultValue=None):
		"""
		Use this method to get a property's value that may not have been
		set before (either by a setDefaultProperty or by the user when
		defining a codec alias).

		You may prefer __getitem__ to get a well known value
		if you don't need an inline default value capability.

		@type  name: string
		@param name: the name of the property you want the value from
		@type  defaultValue: obj
		@param defaultValue: a default value to return if the property was not set

		@rtype: obj
		@returns: the property's value, or the default value if not set
		"""
		return self._properties.get(name, defaultValue)

	def __getitem__(self, name):
		"""
		Convenience function. Same as above, without inline default value support.

		@type  name: string
		@param name: the name of the property you want the value from
		@rtype: obj
		@returns: the property's value, or None if not set
		"""
		return self._properties.get(name, None)

	def log(self, message):
		"""
		Call this function to log something.
		Depending on the codec adapter, leads to different log traces.
		- agent logger when the codec is used in a pyagent,
		- tli logger as "internal" class level when used in a TE

		@type  message: string
		@param message: the message to log
		"""
		instance().log(message)

	def incrementalDecode(self, data, complete):
		"""
		Provided for compatibility: so that non-incremental implementations
		can be called transparently from code that assumes that an
		incremental decoding method is available.

		Incremental decoders must reimplement this one,
		usually by subclassing IncrementalCodec instead of this class.
		"""
		try:
			(message, summary) = self.decode(data)
		except Exception:
			return (self.DECODING_ERROR, 0, None, None)
		if message is None:
			return (self.DECODING_ERROR, 0, None, None)
		# We assume that the whole data was consumed.
		return (self.DECODING_OK, len(data), message, summary)

	# To reimplement in your own codecs

	def encode(self, template):
		"""
		To implement in your Codec subclass.

		Given a Testerman fully valuated message, try to encode it
		to an octetstring.

		You may raise exceptions in case of encoding errors.

		@type  template: obj
		@param template: a valid, fully valuated Testerman message

		@rtype: (string (as a buffer), string), or (None, None)
		@returns: (encoded payload, summary):
		  the encoded payload, or None in case of an error,
		  and an optional summary indicating what has been encoded.
		"""
		raise Exception("Encoding method not implemented")

	def decode(self, data):
		"""
		To implement in your Codec subclass.

		Try to decode some data to a Testerman message.

		@type  data: string (as a buffer)
		@param data: the encoded payload

		@rtype: tuple (obj, string)
		@return: tuple (message, summary)
		"""
		raise Exception("Decoding method not implemented")


class IncrementalCodec(Codec):
	"""
	Same as Codec, but with incremental decoding capabilities.
	"""

	# Convenience functions related to incremental decoding only
	def decodingError(self):
		return (self.DECODING_ERROR, 0, None, None)

	def needMoreData(self, consumedBytes=0):
		return (self.DECODING_NEED_MORE_DATA, consumedBytes, None, None)

	def decoded(self, decodedMessage, summary, consumedBytes=0):
		return (self.DECODING_OK, consumedBytes, decodedMessage, summary)

	# Functions to implement
	def incrementalDecode(self, data, complete):
		"""
		To implement in your IncrementalCodec subclass.

		@type  data: string (as a buffer)
		@param data: the encoded payload
		@type  complete: bool
		@param complete: set to true when no more data will be available

		@rtype: tuple (int, int, obj, string)
		@return: tuple (status, consumedBytes, message, summary)
		"""
		raise Exception("Incremental decoding method not implemented")

	def decode(self, data):
		"""
		Turns an incremental decoder into something callable from a non-incremental feeder.
		"""
		(status, consumedSize, decodedMessage, summary) = self.incrementalDecode(data, complete=True)
		if status == self.DECODING_OK:
			return (decodedMessage, summary)
		else:
			return (None, None)


##
# Internal class - do not use
##
class CodecManager(object):
	"""
	A CodecManager is adapted according to the
	target context (a TE or a PyAgent) via the following methods:
	- setLogCallback(): enables to implement logging according to the target context
	"""
	def __init__(self):
		#: dict[codec/aliasname] = (codec class, params)
		self._codecs = {}
		self._logCallback = None

	def log(self, txt):
		if self._logCallback:
			self._logCallback(txt)

	def setLogCallback(self, cb):
		self._logCallback = cb

	def registerCodecClass(self, name, class_):
		if name not in self._codecs:
			self._codecs[name] = (class_, {})
			self.log("Codec class %s registered as codec %s" % (class_.__name__, name))

	def alias(self, name, codec, **kwargs):
		"""
		Configure a codec and alias it.
		Aliasing of configured codecs subclasses its properties, so
		that we can create different specialized configurations based on
		the same alias.
		"""
		if codec not in self._codecs:
			raise Exception("Unable to alias codec %s to %s: codec %s is not registered" % (codec, name, codec))
		(codecClass, properties) = self._codecs[codec]
		mergedProperties = {}
		for n, p in properties.items():
			mergedProperties[n] = p
		for n, p in kwargs.items():
			mergedProperties[n] = p
		self._codecs[name] = (codecClass, mergedProperties)

	def _getCodecInstance(self, name):
		"""
		Creates and returns a configured codec instance.
		"""
		if name not in self._codecs:
			return None
		else:
			codecClass, properties = self._codecs[name]
			c = codecClass()
			for n, p in properties.items():
				c._setProperty(n, p)
			return c

	def encode(self, name, template, **properties):
		# NB: we instantiate a codec each time to be thread safe and parallel.
		codec = self._getCodecInstance(name)
		if codec:
			for k, v in properties.items():
				codec._setProperty(k, v)
			return codec.encode(template)
		else:
			raise CodecNotFoundException("Codec '%s' not found" % name)

	def decode(self, name, data, **properties):
		# NB: we instantiate a codec each time to be thread safe and parallel
		codec = self._getCodecInstance(name)
		if codec:
			for k, v in properties.items():
				codec._setProperty(k, v)
			return codec.decode(data)
		else:
			raise CodecNotFoundException("Codec '%s' not found" % name)

	def incrementalDecode(self, name, data, complete, **properties):
		# NB: we instantiate a codec each time to be thread safe and parallel
		codec = self._getCodecInstance(name)
		if codec:
			for k, v in properties.items():
				codec._setProperty(k, v)
			(ret, a, b, c) = codec.incrementalDecode(data, complete)
			# If the codec expects more data and we can't provide more: decoding error
			if ret == codec.DECODING_NEED_MORE_DATA and complete:
				ret = codec.DECODING_ERROR
			return (ret, a, b, c)
		else:
			raise CodecNotFoundException("Codec '%s' not found" % name)


TheInstance = None

def instance():
	global TheInstance
	if TheInstance is None:
		TheInstance = CodecManager()
	return TheInstance

def alias(name, codec, **kwargs):
	"""
	Creates a configured codec with an alias.
	"""
	return instance().alias(name, codec, **kwargs)

def registerCodecClass(name, class_):
	return instance().registerCodecClass(name, class_)

def encode(name, template, **properties):
	"""
	@type  name: string
	@param name: the codec name
	@type  template: <any>
	@param template: the template to encode.

	@throws CodecNotFoundException, Exception in case of an error.

	@rtype: (buffer, string), or None
	@returns: (encoded payload, summary), or raises.
	"""
	return instance().encode(name, template, **properties)

def decode(name, data, **properties):
	"""
	@type  name: string
	@param name: the codec name
	@type  data: buffer string
	@param data: the buffer to decode

	@rtype: (obj, string), or None
	@returns: the decoded (message, summary) according to the codec.
	"""
	return instance().decode(name, data, **properties)

def incrementalDecode(name, data, complete, **properties):
	"""
	@type  name: string
	@param name: the codec name
	@type  data: buffer string
	@param data: the buffer to decode

	@rtype: (int, int, obj, string)
	@returns: (status, consumedBytes, message, summary)
	"""
	return instance().incrementalDecode(name, data, complete, **properties)
