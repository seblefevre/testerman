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
# - The legacy logging stub is replaced by TeLogClient for TE-LOG ingestion
# - XML event and payload serialization replaced by JSON Lines serialization
# - import StringIO → import io; StringIO.StringIO() → io.StringIO()
# - base64.encodestring() → base64.encodebytes().decode('ascii')
# - isinstance(x, unicode) → isinstance(x, str)
# - unicode(x) → str(x)
# - print statement / print >> → print() function
# - except X, e: → except X as e:
# - filter() → list(filter())
##

import base64
import json
import math
import time
import threading
import io
import traceback
from typing import Any, Dict, Optional


# These global variables are set during the TE initialization,
# through initialize()
TheTeLogClient = None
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
# TE Log Client implementations
################################################################################

class TeLogClient:
	"""Send TE log events to the server through the TE-LOG WebSocket."""

	def __init__(self, jobId, teLogUrl):
		from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

		if not teLogUrl:
			raise ValueError("A TE-LOG base URL is required")
		base = str(teLogUrl).strip()
		if '://' not in base:
			base = 'ws://' + base
		parts = urlsplit(base)
		scheme = {'http': 'ws', 'https': 'wss'}.get(parts.scheme, parts.scheme)
		if scheme not in ('ws', 'wss') or not parts.netloc:
			raise ValueError("TE-LOG URL must use ws, wss, http, or https")
		path = parts.path.rstrip('/')
		if not path.endswith('/te/log/v1'):
			path += '/te/log/v1'
		query = dict(parse_qsl(parts.query, keep_blank_values=True))
		query['job_id'] = str(jobId)
		self.jobId = str(jobId)
		self.url = urlunsplit((scheme, parts.netloc, path, urlencode(query), ''))
		self._connection = None
		self.mutex = threading.RLock()

	def start(self):
		if self._connection is not None:
			return
		from websockets.sync.client import connect
		self._connection = connect(self.url)

	def sendLogNotification(self, logClass, event):
		if not isinstance(event, str):
			event = _json_dumps(_json_value(event))
		with self.mutex:
			if self._connection is None:
				self.start()
			self._connection.send(event)

	def stop(self):
		with self.mutex:
			connection = self._connection
			self._connection = None
			if connection is not None:
				connection.close()

	def finalize(self):
		self.stop()


class LocalTeLogClient:
	"""Write log events locally for standalone TE execution."""
	def __init__(self, logFilename=None):
		self.logFilename = logFilename
		self.mutex = threading.RLock()

	def sendLogNotification(self, logClass, event):
		"""Write one JSON event as a JSON Lines record."""
		if not self.logFilename:
			return

		if not isinstance(event, str):
			event = _json_dumps(_json_value(event))
		with self.mutex:
			if self.logFilename == '-':
				print(event, flush=True)
			else:
				try:
					with open(self.logFilename, 'a', encoding='utf-8') as f:
						f.write('%s\n' % event)
				except Exception:
					pass

	def start(self):
		pass

	def stop(self):
		pass

	def finalize(self):
		pass


def initialize(logFilename=None, teLogUrl=None, jobId=None, maxPayloadSize=65535):
	"""Initialize TE-LOG WebSocket ingestion or local JSONL logging."""
	global TheTeLogClient
	global MaxLogPayloadSize

	MaxLogPayloadSize = maxPayloadSize

	if teLogUrl and jobId is not None:
		TheTeLogClient = TeLogClient(jobId, teLogUrl)
		TheTeLogClient.start()
	else:
		TheTeLogClient = LocalTeLogClient(logFilename)


def finalize():
	"""Finalize the active TE log client."""
	if TheTeLogClient:
		TheTeLogClient.stop()
		TheTeLogClient.finalize()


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

def _json_dumps(value: Any) -> str:
	"""Serialize a JSON-compatible value without non-standard NaN values."""
	return json.dumps(
		value, ensure_ascii=False, separators=(',', ':'), allow_nan=False
	)


def _json_value(obj: Any) -> Any:
	"""Convert a Testerman value to a JSON-compatible Python value."""
	try:
		obj = obj.toMessage()
	except Exception:
		pass

	if isinstance(obj, list):
		return [_json_value(item) for item in obj]

	if isinstance(obj, tuple):
		if len(obj) != 2:
			return None
		choice_name, choice_value = obj
		return {
			'choice': str(choice_name),
			'value': _json_value(choice_value),
		}

	if isinstance(obj, dict):
		return {
			str(field_name): _json_value(field_value)
			for field_name, field_value in obj.items()
		}

	if isinstance(obj, (bytes, bytearray, memoryview)):
		return {
			'encoding': 'base64',
			'value': base64.b64encode(bytes(obj)).decode('ascii'),
		}

	if isinstance(obj, str):
		if not isPrintable(obj):
			return {
				'encoding': 'base64',
				'value': base64.b64encode(obj.encode('utf-8')).decode('ascii'),
			}
		return obj

	if obj is None or isinstance(obj, (bool, int)):
		return obj

	if isinstance(obj, float):
		return obj if math.isfinite(obj) else str(obj)

	try:
		value = str(obj)
	except Exception:
		return ''
	if not isPrintable(value):
		return {
			'encoding': 'base64',
			'value': base64.b64encode(value.encode('utf-8')).decode('ascii'),
		}
	return value


def toJson(element: str, attributes: Dict[str, Any], value: Any = None) -> str:
	"""Return one Testerman log event as a compact JSON object string."""
	event = {'event': element}
	event.update(_json_value(attributes))
	if 'timestamp' in event:
		event['ts'] = event.pop('timestamp')
	if value is not None:
		event['value'] = _json_value(value)
	return _json_dumps(event)


def logAtsStarted(id_):
	tliLog('core', toJson('ats-started', {'class': 'event', 'ts': time.time(), 'id': id_}))

def logAtsStopped(id_, result, message=''):
	tliLog('core', toJson('ats-stopped', {'class': 'event', 'ts': time.time(), 'id': id_, 'result': str(result)}, message))

def logUser(message, tc=None):
	attributes = {'class': 'user', 'ts': time.time()}
	if tc is not None:
		attributes['tc'] = tc
	tliLog('user', toJson('user', attributes, str(message)))

def logInternal(message):
	tliLog('internal', toJson('internal', {'class': 'internal', 'ts': time.time()}, str(message)))

def logMessageSent(fromTc, fromPort, toTc, toPort, message, address=None):
	if not address:
		address = ''
	try:
		tliLog('event', toJson('message-sent', {
			'class': 'event', 'ts': time.time(),
			'from-tc': fromTc, 'from-port': fromPort,
			'to-tc': toTc, 'to-port': toPort,
		}, {'message': message, 'address': address}))
	except Exception as e:
		ret = getBacktrace()
		logUser(str(e) + '\n' + str(ret))

def logTestcaseCreated(id_, role):
	tliLog('core', toJson('testcase-created', {'class': 'event', 'ts': time.time(), 'id': id_, 'role': role}))

def logTestcaseStarted(id_, title):
	tliLog('core', toJson('testcase-started', {'class': 'event', 'ts': time.time(), 'id': id_}, str(title)))

def logTestcaseStopped(id_, verdict, description):
	tliLog('core', toJson('testcase-stopped', {'class': 'event', 'ts': time.time(), 'id': id_, 'verdict': verdict}, description or ''))

def logTimerStarted(id_, tc, duration):
	tliLog('event', toJson('timer-started', {'class': 'event', 'ts': time.time(), 'id': id_, 'duration': str(duration), 'tc': tc}))

def logTimerStopped(id_, tc, runningTime):
	tliLog('event', toJson('timer-stopped', {'class': 'event', 'ts': time.time(), 'id': id_, 'running-time': str(runningTime), 'tc': tc}))

def logTimerExpiry(id_, tc):
	tliLog('event', toJson('timer-expiry', {'class': 'event', 'ts': time.time(), 'id': id_, 'tc': tc}))

def logTestComponentCreated(id_):
	tliLog('event', toJson('tc-created', {'class': 'event', 'ts': time.time(), 'id': id_}))

def logTestComponentStarted(id_, behaviour):
	tliLog('event', toJson('tc-started', {'class': 'event', 'ts': time.time(), 'id': id_, 'behaviour': behaviour}))

def logTestComponentStopped(id_, verdict, message=''):
	tliLog('event', toJson('tc-stopped', {'class': 'event', 'ts': time.time(), 'id': id_, 'verdict': verdict}, str(message)))

def logTestComponentKilled(id_, message=''):
	tliLog('event', toJson('tc-killed', {'class': 'event', 'ts': time.time(), 'id': id_}, str(message)))

def logVerdictUpdated(tc, verdict):
	tliLog('event', toJson('verdict-updated', {'class': 'event', 'ts': time.time(), 'tc': tc, 'verdict': verdict}))

def logTemplateMatch(tc, port, message, template, encodedMessage=None):
	try:
		value = {'message': message, 'template': template}
		if encodedMessage:
			value['encoded-message'] = encodedMessage
		tliLog('match', toJson('template-match', {
			'class': 'event', 'ts': time.time(), 'tc': tc, 'port': port,
		}, value))
	except Exception as e:
		ret = getBacktrace()
		logUser(str(e) + '\n' + str(ret))

def logTemplateMismatch(tc, port, message, template, encodedMessage=None, mismatchedPath=None):
	attributes = {'class': 'event', 'ts': time.time(), 'tc': tc, 'port': port}
	if mismatchedPath:
		attributes['path'] = mismatchedPath
	try:
		value = {'message': message, 'template': template}
		if encodedMessage:
			value['encoded-message'] = encodedMessage
		tliLog('mismatch', toJson('template-mismatch', attributes, value))
	except Exception as e:
		ret = getBacktrace()
		logUser(str(e) + '\n' + str(ret))

def logTimeoutBranchSelected(id_):
	tliLog('match', toJson('timeout-branch', {'class': 'event', 'ts': time.time(), 'id': id_}))

def logDoneBranchSelected(id_):
	tliLog('match', toJson('done-branch', {'class': 'event', 'ts': time.time(), 'id': id_}))

def logKilledBranchSelected(id_):
	tliLog('match', toJson('killed-branch', {'class': 'event', 'ts': time.time(), 'id': id_}))

def logSystemSent(tsiPort, label, payload, sutAddress=None):
	if sutAddress is None:
		sutAddress = ''
	tliLog('system', toJson('system-sent', {'class': 'system', 'ts': time.time(), 'tsi-port': tsiPort},
		{'label': label, 'payload': payload, 'sut-address': sutAddress}))

def logSystemReceived(tsiPort, label, payload, sutAddress=None):
	if sutAddress is None:
		sutAddress = ''
	tliLog('system', toJson('system-received', {'class': 'system', 'ts': time.time(), 'tsi-port': tsiPort},
		{'label': label, 'payload': payload, 'sut-address': sutAddress}))

def logActionRequested(message, timeout, tc):
	tliLog('action', toJson('action-requested', {'class': 'action', 'ts': time.time(), 'timeout': timeout, 'tc': tc},
		{'message': message}))

def logActionCleared(reason, tc):
	tliLog('action', toJson('action-cleared', {'class': 'action', 'ts': time.time(), 'tc': tc, 'reason': reason}))

def tliLog(level, event):
	if level not in getExcludedLogLevels():
		# Fire a log event
		if TheTeLogClient:
			TheTeLogClient.sendLogNotification(level, event)


################################################################################
# Main Testerman log format: JSON serializer
################################################################################

def testermanToJson(obj: Any, element: Optional[str] = None) -> str:
	"""Serialize a Testerman structure to a JSON string.

	``element`` is accepted for compatibility with the former XML serializer;
	JSON payloads do not need an element name.
	"""
	return _json_dumps(_json_value(obj))


def convertToAttribute(value: Any) -> str:
	"""Return a string suitable for use as a JSON object key."""
	return str(value)


def convertToElement(e: Any) -> str:
	"""Return a stable string representation of an event or field name."""
	return str(e).replace('#', '')


def isPrintable(s: str) -> bool:
	"""Return False for strings containing XML-forbidden null characters."""
	return '\x00' not in s
