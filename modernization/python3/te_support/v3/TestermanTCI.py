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
# Python 3 port of core/TestermanTCI.py
# Logger module for Testerman. Implements TCI tli logging methods.
#
# Changes from original (Python 2):
# - Removed import TestermanMessages / TestermanNodes (not available in TE egg)
# - IlClient replaced by stub that delegates to LocalIlClient
# - import cgi → import html; cgi.escape() → html.escape()
# - import StringIO → import io; StringIO.StringIO() → io.StringIO()
# - base64.encodestring() → base64.encodebytes().decode('ascii')
# - isinstance(x, unicode) → isinstance(x, str)
# - unicode(x) → str(x)
# - print statement / print >> → print() function
# - except X, e: → except X as e:
# - filter() → list(filter())
##

import base64
import html
import sys
import time
import threading
import io
import traceback


# These global variables are set during the TE initialization,
# through initialize()
TheIlClient = None
MaxLogPayloadSize = 65535


################################################################################
# General purpose functions
################################################################################

def getBacktrace():
	"""
	Returns the current backtrace.
	"""
	backtrace = io.StringIO()
	traceback.print_exc(None, backtrace)
	ret = backtrace.getvalue()
	backtrace.close()
	return ret


################################################################################
# Il Client implementations
################################################################################

class IlClient:
	"""
	Stub IlClient for the TE context.

	The original IlClient (Python 2) connected to the Testerman Server via
	TestermanNodes/TestermanMessages (not available in the portable TE egg).
	This stub simply delegates to a LocalIlClient, which writes logs to a file
	or stdout.  A future version could reconnect to a real server.
	"""
	def __init__(self, jobId, serverAddress, localAddress=('', 0), logFilename=None):
		self._local = LocalIlClient(logFilename)

	def sendLogNotification(self, logClass, xml):
		self._local.sendLogNotification(logClass, xml)

	def start(self):
		pass

	def stop(self):
		pass

	def finalize(self):
		pass


class LocalIlClient:
	"""
	A local Il client that writes logs to a file or stdout instead of
	sending log notifications to an Il Server.
	"""
	def __init__(self, logFilename=None):
		self.logFilename = logFilename
		self.mutex = threading.RLock()

	def sendLogNotification(self, logClass, xml):
		"""
		Locally logs the notification.
		"""
		if not self.logFilename:
			return

		self.mutex.acquire()
		try:
			if self.logFilename == '-':
				print(xml)
			else:
				try:
					with open(self.logFilename, 'a', encoding='utf-8') as f:
						f.write('%s\n' % xml)
				except Exception:
					pass
		finally:
			self.mutex.release()


def initialize(logFilename, ilServerAddress=None, jobId=None, maxPayloadSize=65535):
	"""
	Sets module variables, starts connecting the IlClient to the TL subsystem
	or initializes the logger for local logging only.
	"""
	global TheIlClient
	global MaxLogPayloadSize

	MaxLogPayloadSize = maxPayloadSize

	if ilServerAddress and jobId:
		TheIlClient = IlClient(jobId, serverAddress=ilServerAddress, logFilename=logFilename)
		TheIlClient.start()
	else:
		TheIlClient = LocalIlClient(logFilename)


def finalize():
	"""
	Finalizes the module: stops the Il Client.
	"""
	if TheIlClient:
		TheIlClient.stop()
		TheIlClient.finalize()


################################################################################
# Log level selection
################################################################################

ExcludedLogLevels = ['internal']

def setExcludedLogLevels(levels):
	# Cannot exclude some low-level levels
	global ExcludedLogLevels
	ExcludedLogLevels = list(filter(lambda x: x not in ['core', 'action'], levels))

def getExcludedLogLevels():
	return ExcludedLogLevels

def enableDebugLogs():
	setExcludedLogLevels([])

def disableLogs():
	setExcludedLogLevels(['internal', 'system', 'event', 'user', 'match', 'mismatch'])  # 'action' is always enabled

def enableLogs():
	setExcludedLogLevels(['internal'])

def enableLogLevel(level):
	global ExcludedLogLevels
	if level in ExcludedLogLevels:
		ExcludedLogLevels.remove(level)

def disableLogLevel(level):
	global ExcludedLogLevels
	if level in ['core', 'action']:
		# cannot deactivate these levels
		return
	if level not in ExcludedLogLevels:
		ExcludedLogLevels.append(level)


################################################################################
# TLI interface: main entry point for all logging.
################################################################################

def toXml(element, attributes, value=''):
	return '<%s %s>%s</%s>' % (
		element,
		' '.join(['%s="%s"' % (k, str(v)) for k, v in attributes.items()]),
		value,
		element,
	)

def logAtsStarted(id_):
	tliLog('core', toXml('ats-started', {'class': 'event', 'timestamp': time.time(), 'id': id_}))

def logAtsStopped(id_, result, message=''):
	tliLog('core', toXml('ats-stopped', {'class': 'event', 'timestamp': time.time(), 'id': id_, 'result': str(result)}, html.escape(message)))

def logUser(message, tc=None):
	if tc is None:
		tliLog('user', toXml('user', {'class': 'user', 'timestamp': time.time()}, html.escape(str(message))))
	else:
		tliLog('user', toXml('user', {'class': 'user', 'timestamp': time.time(), 'tc': tc}, html.escape(str(message))))

def logInternal(message):
	tliLog('internal', toXml('internal', {'class': 'internal', 'timestamp': time.time()}, html.escape(str(message))))

def logMessageSent(fromTc, fromPort, toTc, toPort, message, address=None):
	if not address:
		address = ''
	try:
		tliLog('event', toXml('message-sent', {
			'class': 'event', 'timestamp': time.time(),
			'from-tc': fromTc, 'from-port': fromPort,
			'to-tc': toTc, 'to-port': toPort,
		}, '%s%s' % (testermanToXml(message, 'message'), testermanToXml(address, 'address'))))
	except Exception as e:
		ret = getBacktrace()
		logUser(str(e) + '\n' + str(ret))

def logTestcaseCreated(id_, role):
	tliLog('core', toXml('testcase-created', {'class': 'event', 'timestamp': time.time(), 'id': id_, 'role': role}))

def logTestcaseStarted(id_, title):
	tliLog('core', toXml('testcase-started', {'class': 'event', 'timestamp': time.time(), 'id': id_}, html.escape(str(title))))

def logTestcaseStopped(id_, verdict, description):
	tliLog('core', toXml('testcase-stopped', {'class': 'event', 'timestamp': time.time(), 'id': id_, 'verdict': verdict}, '<![CDATA[%s]]>' % (description or '')))

def logTimerStarted(id_, tc, duration):
	tliLog('event', toXml('timer-started', {'class': 'event', 'timestamp': time.time(), 'id': id_, 'duration': str(duration), 'tc': tc}))

def logTimerStopped(id_, tc, runningTime):
	tliLog('event', toXml('timer-stopped', {'class': 'event', 'timestamp': time.time(), 'id': id_, 'running-time': str(runningTime), 'tc': tc}))

def logTimerExpiry(id_, tc):
	tliLog('event', toXml('timer-expiry', {'class': 'event', 'timestamp': time.time(), 'id': id_, 'tc': tc}))

def logTestComponentCreated(id_):
	tliLog('event', toXml('tc-created', {'class': 'event', 'timestamp': time.time(), 'id': id_}))

def logTestComponentStarted(id_, behaviour):
	tliLog('event', toXml('tc-started', {'class': 'event', 'timestamp': time.time(), 'id': id_, 'behaviour': behaviour}))

def logTestComponentStopped(id_, verdict, message=''):
	tliLog('event', toXml('tc-stopped', {'class': 'event', 'timestamp': time.time(), 'id': id_, 'verdict': verdict}, html.escape(str(message))))

def logTestComponentKilled(id_, message=''):
	tliLog('event', toXml('tc-killed', {'class': 'event', 'timestamp': time.time(), 'id': id_}, html.escape(str(message))))

def logVerdictUpdated(tc, verdict):
	tliLog('event', toXml('verdict-updated', {'class': 'event', 'timestamp': time.time(), 'tc': tc, 'verdict': verdict}))

def logTemplateMatch(tc, port, message, template, encodedMessage=None):
	try:
		if encodedMessage:
			tliLog('match', toXml('template-match', {
				'class': 'event', 'timestamp': time.time(), 'tc': tc, 'port': port,
			}, '%s%s%s' % (testermanToXml(message, 'message'), testermanToXml(template, 'template'), testermanToXml(encodedMessage, 'encoded-message'))))
		else:
			tliLog('match', toXml('template-match', {
				'class': 'event', 'timestamp': time.time(), 'tc': tc, 'port': port,
			}, '%s%s' % (testermanToXml(message, 'message'), testermanToXml(template, 'template'))))
	except Exception as e:
		ret = getBacktrace()
		logUser(str(e) + '\n' + str(ret))

def logTemplateMismatch(tc, port, message, template, encodedMessage=None, mismatchedPath=None):
	attributes = {'class': 'event', 'timestamp': time.time(), 'tc': tc, 'port': port}
	if mismatchedPath:
		attributes['path'] = mismatchedPath
	try:
		if encodedMessage:
			tliLog('mismatch', toXml('template-mismatch', attributes,
				'%s%s%s' % (testermanToXml(message, 'message'), testermanToXml(template, 'template'), testermanToXml(encodedMessage, 'encoded-message'))))
		else:
			tliLog('mismatch', toXml('template-mismatch', attributes,
				'%s%s' % (testermanToXml(message, 'message'), testermanToXml(template, 'template'))))
	except Exception as e:
		ret = getBacktrace()
		logUser(str(e) + '\n' + str(ret))

def logTimeoutBranchSelected(id_):
	tliLog('match', toXml('timeout-branch', {'class': 'event', 'timestamp': time.time(), 'id': id_}))

def logDoneBranchSelected(id_):
	tliLog('match', toXml('done-branch', {'class': 'event', 'timestamp': time.time(), 'id': id_}))

def logKilledBranchSelected(id_):
	tliLog('match', toXml('killed-branch', {'class': 'event', 'timestamp': time.time(), 'id': id_}))

def logSystemSent(tsiPort, label, payload, sutAddress=None):
	if sutAddress is None:
		sutAddress = ''
	tliLog('system', toXml('system-sent', {'class': 'system', 'timestamp': time.time(), 'tsi-port': tsiPort},
		'%s%s%s' % (testermanToXml(label, 'label'), testermanToXml(payload, 'payload'), testermanToXml(sutAddress, 'sut-address'))))

def logSystemReceived(tsiPort, label, payload, sutAddress=None):
	if sutAddress is None:
		sutAddress = ''
	tliLog('system', toXml('system-received', {'class': 'system', 'timestamp': time.time(), 'tsi-port': tsiPort},
		'%s%s%s' % (testermanToXml(label, 'label'), testermanToXml(payload, 'payload'), testermanToXml(sutAddress, 'sut-address'))))

def logActionRequested(message, timeout, tc):
	tliLog('action', toXml('action-requested', {'class': 'action', 'timestamp': time.time(), 'timeout': timeout, 'tc': tc},
		'%s' % testermanToXml(message, 'message')))

def logActionCleared(reason, tc):
	tliLog('action', toXml('action-cleared', {'class': 'action', 'timestamp': time.time(), 'tc': tc, 'reason': reason}))

def tliLog(level, xml):
	if level not in getExcludedLogLevels():
		# Fire a log event
		if TheIlClient:
			TheIlClient.sendLogNotification(level, xml)


################################################################################
# Main Testerman log format: XML serializer
################################################################################

def testermanToXml(obj, element):
	"""
	Serializes a Testerman structure to an XML representation in an element named element.

	@type  obj: python object
	@param obj: the structure to serialize
	@type  element: string
	@param element: the name of the element to build.

	@rtype: str
	@returns: the XML encoded string representing the structure.
	"""
	(value, encoding) = _testermanToXml(obj)
	if encoding:
		return '<%s encoding="%s">%s</%s>' % (element, encoding, value, element)
	else:
		return '<%s>%s</%s>' % (element, value, element)

def _testermanToXml(obj):
	"""
	@rtype: (str, str or None)
	@returns: a tuple (data, encoding), encoding is None if none was applied.
	"""
	# Tries to apply the 'to message' transformation (useful for template proxies)
	try:
		obj = obj.toMessage()
	except Exception:
		pass

	if isinstance(obj, list):
		ret = ['<l>']
		for item in obj:
			ret.append(testermanToXml(item, 'i'))
		ret.append('</l>')
		return (''.join(ret), None)

	if isinstance(obj, tuple):
		if len(obj) != 2:
			return ('', None)
		(choiceName, choiceValue) = obj
		(value, encoding) = _testermanToXml(choiceValue)
		if encoding:
			ret = '<c n="%s" encoding="%s">%s</c>' % (convertToAttribute(str(choiceName)), encoding, value)
		else:
			ret = '<c n="%s">%s</c>' % (convertToAttribute(str(choiceName)), value)
		return (ret, None)

	if isinstance(obj, dict):
		ret = ['<r>']  # record
		for fieldName, fieldValue in obj.items():
			value, encoding = _testermanToXml(fieldValue)
			if encoding:
				ret.append('<f n="%s" encoding="%s">%s</f>' % (convertToAttribute(str(fieldName)), encoding, value))
			else:
				ret.append('<f n="%s">%s</f>' % (convertToAttribute(str(fieldName)), value))
		ret.append('</r>')
		return (''.join(ret), None)

	# Other (simple) types.
	encoding = None

	if isinstance(obj, bytes):
		# Raw bytes: always base64 encode
		ret = base64.encodebytes(obj).decode('ascii')
		encoding = 'base64'
	elif isinstance(obj, str):
		# Unicode string in Python 3
		if not isPrintable(obj):
			# base64-encode the UTF-8 representation
			ret = base64.encodebytes(obj.encode('utf-8')).decode('ascii')
			encoding = 'base64'
		else:
			ret = html.escape(obj)
	else:
		# Numeric types, bool, None, custom objects: convert to string
		try:
			s = str(obj)
			if not isPrintable(s):
				ret = base64.encodebytes(s.encode('utf-8')).decode('ascii')
				encoding = 'base64'
			else:
				ret = html.escape(s)
		except Exception:
			ret = ''

	return (ret, encoding)


def convertToAttribute(value):
	"""
	Escapes the usual characters so that the value can be used as an attribute value.
	"""
	return html.escape(str(value), quote=True)

def convertToElement(e):
	"""
	Makes sure e can be used as a valid element name.
	"""
	ret = e
	if e and (e[0] >= '0') and (e[0] <= '9'):
		ret = "_%s" % e
	ret = ret.replace('#', '')
	return ret

def isPrintable(s):
	"""
	Returns True if the string s is 'printable' (no null characters, etc.)
	"""
	if '\x00' in s:
		return False
	return True
