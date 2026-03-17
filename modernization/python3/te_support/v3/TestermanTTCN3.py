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
# Python 3 port of core/TestermanTTCN3.py
# Testerman default TTCN-3 Adapter.
# The main module that provides ATS with entry points to TTCN-3 logic.
#
# Changes from original (Python 2):
# - threading.currentThread() -> threading.current_thread()
# - has_key() -> 'in' operator throughout
# - except X, e: -> except X as e:
# - os.write(fd, 'r') -> os.write(fd, b'r')  (bytes required in Python 3)
# - select.error -> OSError  (merged in Python 3)
# - basestring -> str
# - unicode(x) -> str(x); isinstance(x, unicode) -> isinstance(x, str)
# - docstring.decode('utf-8') removed from trim() (str already in Python 3)
# - print statement -> print()
#
# Usable, stable API for ATS:
# - only function names in lower_case
# - and not starting with a _
##

import TestermanSA
import TestermanPA
import TestermanCD
from TestermanTCI import *
import TestermanTCI

import binascii
import random
import re
import threading
import time
import os
import select

# 1.1:
# - added control:bind()
# 1.2:
# - added TestCase.stop_ats_on_testcase_failure(stop = True),
# - added control:stop_testcase_on_failure(stop = True)
# 1.3:
# - added set_(*args)
API_VERSION = "1.3"

################################################################################
# Some general functions
# (non-TTCN3-related)
################################################################################

VERDICT_PASS = 'pass'
VERDICT_FAIL = 'fail'
VERDICT_ERROR = 'error'
VERDICT_INCONC = 'inconc'
VERDICT_NONE = 'none'

pass_ = VERDICT_PASS
fail_ = VERDICT_FAIL
error_ = VERDICT_ERROR
inconc_ = VERDICT_INCONC
none_ = VERDICT_NONE

# Public aliases for userland modules
PASS = VERDICT_PASS
FAIL = VERDICT_FAIL
ERROR = VERDICT_ERROR
INCONC = VERDICT_INCONC
NONE = VERDICT_NONE

_GeneratorBaseId = 0
_GeneratorBaseIdMutex = threading.RLock()

def _getNewId():
	"""
	Generates a new unique ID.

	@rtype: int
	@returns: a new unique ID
	"""
	global _GeneratorBaseId
	_GeneratorBaseIdMutex.acquire()
	_GeneratorBaseId += 1
	ret = _GeneratorBaseId
	_GeneratorBaseIdMutex.release()
	return ret

# docstring trimmer - from PEP 257 sample code
def trim(docstring):
	if not docstring:
		return ''
	# In Python 3, docstrings are already str - no decode needed
	# Convert tabs to spaces (following the normal Python rules)
	# and split into a list of lines:
	lines = docstring.expandtabs().splitlines()
	# Determine minimum indentation (first line doesn't count):
	indent = 2147483647
	for line in lines[1:]:
		stripped = line.lstrip()
		if stripped:
			indent = min(indent, len(line) - len(stripped))
	# Remove indentation (first line is special):
	trimmed = [lines[0].strip()]
	if indent < 2147483647:
		for line in lines[1:]:
			trimmed.append(line[indent:].rstrip())
	# Strip off trailing and leading blank lines:
	while trimmed and not trimmed[-1]:
		trimmed.pop()
	while trimmed and not trimmed[0]:
		trimmed.pop(0)
	# Return a single string:
	return '\n'.join(trimmed)


# Contexts are general containers similar to TLS (Thread Local Storages).
# We don't use Python TLS because they may evolve to something else than
# thread-based once node-based PTC execution is available.
_ContextMap = {}  # a dict of TLS, per thread
_ContextMapMutex = threading.RLock()


class TestermanContext:
	"""
	A Context store several info about the associated timers,
	test component, test case it belongs.
	Well, this is the local test component context at any time.

	TODO: this context may be distributed on any TestermanNode.
	"""
	def __init__(self):
		# Current timers
		self._timers = []
		# Current Test Component (a PTC or the MTC)
		self._tc = None
		# Current Test Case
		self._testcase = None
		# Current matched values for value()
		self._values = {}
		# Current matched senders for sender()
		self._senders = {}
		# Current activated default alternatives
		self._defaultAlternatives = []
		self._defaultAltsteps = {}
		# The pipe used for system queue notifications in alt()
		self._systemQueueNotifier = None
		self._systemQueueNotifierUserCount = 0  # smart counter, multiple nested alt() can use the same notifier

	def getValues(self):
		return self._values

	def getValue(self, name):
		return self._values.get(name, None)

	def setValue(self, name, value):
		self._values[name] = value

	def getSender(self, name):
		return self._senders.get(name, None)

	def setSender(self, name, sender):
		self._senders[name] = sender

	def getTc(self):
		return self._tc

	def setTc(self, tc):
		self._tc = tc

	def getTestCase(self):
		return self._testcase

	def setTestCase(self, testcase):
		self._testcase = testcase

	def addDefaultAltstep(self, altstep):
		altstepReference = "default_altstep_%s" % _getNewId()
		self._defaultAltsteps[altstepReference] = altstep
		for alternative in altstep:
			self._defaultAlternatives.append(alternative)
		TestermanTCI.logInternal("Activated default altstep %s" % altstepReference)
		return altstepReference

	def removeDefaultAltstep(self, ref):
		if ref not in self._defaultAltsteps:
			TestermanTCI.logInternal("Unable to deactivate altstep %s: not activated" % ref)
			return False
		altstep = self._defaultAltsteps[ref]
		for alternative in altstep:
			if alternative in self._defaultAlternatives:
				self._defaultAlternatives.remove(alternative)
		TestermanTCI.logInternal("Default altstep %s deactivated" % ref)
		return True

	def getDefaultAlternatives(self):
		return self._defaultAlternatives

	def registerTimer(self, timer):
		self._timers.append(timer)

	def unregisterTimer(self, timer):
		if timer in self._timers:
			self._timers.remove(timer)

	def getSystemQueueNotifier(self):
		if not self._systemQueueNotifier:
			self._systemQueueNotifier = os.pipe()
			self._systemQueueNotifierUserCount = 0
		self._systemQueueNotifierUserCount += 1
		return self._systemQueueNotifier

	def cleanSystemQueueNotifier(self, force=False):
		self._systemQueueNotifierUserCount -= 1
		if (force or self._systemQueueNotifierUserCount <= 0) and self._systemQueueNotifier:
			try:
				os.close(self._systemQueueNotifier[0])
				os.close(self._systemQueueNotifier[1])
			except Exception:
				pass
			self._systemQueueNotifierUserCount = 0
			self._systemQueueNotifier = None
			logInternal("tc %s does not use the system queue notifier any more - cleaned up" % self._tc)


def getLocalContext():
	"""
	Returns the current TC context.
	Creates a new one if it does not exist.
	Currently, "current" means "in the same thread", since
	we have one thread per TC.

	@rtype: TestermanContext object
	@returns: the current TC context.
	"""
	global _ContextMap, _ContextMapMutex
	_ContextMapMutex.acquire()
	current = threading.current_thread()
	if current in _ContextMap:
		context = _ContextMap[current]
	else:
		context = TestermanContext()
		_ContextMap[current] = context
	_ContextMapMutex.release()
	return context


def _stopAllTimers():
	"""
	Stops all registered timers.
	(to call at the end of testcases)
	"""
	_ContextMapMutex.acquire()
	for thr, context in _ContextMap.items():
		for timer in context._timers:
			timer.stop()
	_ContextMapMutex.release()


def _clearLocalContexts():
	"""
	Clears the existing local contexts.
	"""
	_ContextMapMutex.acquire()
	for context in _ContextMap.values():
		context.cleanSystemQueueNotifier(force=True)
	_ContextMap.clear()
	_ContextMapMutex.release()


class _BranchCondition:
	"""
	This class represents a branch condition in an alternative.
	"""
	def __init__(self, port, template=None, value=None, sender=None, from_=None):
		self.port = port
		self.template = template
		self.value = value
		self.sender = sender
		self.from_ = from_


################################################################################
# ATS Context: ATS-wide
################################################################################

################################################################################
# Some tools: Variable & StateManager (to implement alt-based state machines)
################################################################################

class StateManager:
	"""
	This object is a convenience object to:
	- set a value from a lambda (within a alt()) that can be retrieved
	from outside
	- as a side effect, enables to build state machines using alt() only

	Ex:
	s = StateManager('idle')

	alt([
		[ lambda: s.get() == 'idle':
			control.RECEIVE(templateNewCall()),
			lambda: s.set('ringing'),
		],
		...
	])
	"""
	def __init__(self, state=None):
		self._state = state

	def get(self):
		return self._state

	def set(self, state):
		self._state = state


class Variable(StateManager):
	"""
	Alias to render the StateManager a general-purpose
	variable that can be set in alt/lambda.
	"""
	pass


################################################################################
# Exceptions
################################################################################

# Implementation exception
class TestermanException(Exception): pass

# Control-oriented exceptions
class TestermanKillException(TestermanException): pass

class TestermanStopException(TestermanException):
	def __init__(self, retcode=None):
		"""
		Retcode is used as a return code for the ATS.
		"""
		self.retcode = retcode

class TestermanCancelException(TestermanException): pass

# Exception for TTCN-3 related problems
class TestermanTtcn3Exception(TestermanException): pass


################################################################################
# TTCN-3 Timers
################################################################################

class Timer:
	"""
	Almost straightforward implementation of TTCN-3 Timers.
	Same API.

	The actual timer low-level implementation lies in TestermanPA.
	"""
	def __init__(self, duration=None, name=None):
		self._name = name
		self._timerId = None
		self._defaultDuration = duration
		self._TIMEOUT_EVENT = {'event': 'timeout', 'timer': self}
		if self._name is None:
			self._name = "timer_%d" % _getNewId()

		self.TIMEOUT = _BranchCondition(_getSystemQueue(), self._TIMEOUT_EVENT)
		getLocalContext().registerTimer(self)
		self._tc = getLocalContext().getTc()

		logInternal("%s created" % str(self))

	def __str__(self):
		return self._name

	def _onTimeout(self):
		self._timerId = None
		logTimerExpiry(tc=str(self._tc), id_=str(self))
		# post a message into the system component special port
		_postSystemEvent(self._TIMEOUT_EVENT, self)
		getLocalContext().unregisterTimer(self)

	# TTCN-3 compliant interface

	def start(self, duration=None):
		"""
		Starts the timer, with its default duration if not set here.
		@type  duration: float, or None
		@param duration: the timer duration, in s (if provided)
		"""
		if self._timerId:
			self.stop()

		if duration is None:
			duration = self._defaultDuration

		if duration is None:
			raise TestermanTtcn3Exception("No duration set for this timer")

		# We remove any TIMEOUT event that may be in the system queue for this timer,
		# so that a previous timer.TIMEOUT / timer.timeout() does not match after a restart().
		_removeSystemEvent(self._TIMEOUT_EVENT, self)

		self._timerId = _getNewId()
		_registerTimer(self._timerId, self)
		TestermanPA.triStartTimer(self._timerId, duration)

		logTimerStarted(tc=str(self._tc), id_=str(self), duration=duration)

	def stop(self):
		"""
		Stops the timer. Does nothing if it was not running.
		"""
		if self._timerId:
			TestermanPA.triStopTimer(self._timerId)
			_unregisterTimer(self._timerId)
			self._timerId = None
			logTimerStopped(tc=str(self._tc), id_=str(self), runningTime=0.0)

	def running(self):
		"""
		@rtype: bool
		@returns: True if the timer is running, False otherwise
		"""
		return TestermanPA.triTimerRunning(self._timerId)

	def timeout(self):
		"""
		Only returns when the timer expires.
		Immediately returns if the timer is not started.
		"""
		if self._timerId:
			alt([[self.TIMEOUT, lambda: RETURN]])
		else:
			return

	def read(self):
		"""
		Returns the number of s (decimal) since last start, and 0 if not started.
		@rtype: float
		@returns: running duration
		"""
		return TestermanPA.triReadTimer(self._timerId)


# Internal Timer management and TRI associations
_TimersLock = threading.RLock()
_Timers = {}

def _registerTimer(timerId, timer):
	_TimersLock.acquire()
	_Timers[timerId] = timer
	_TimersLock.release()

def _unregisterTimer(timerId):
	_TimersLock.acquire()
	if timerId in _Timers:
		del _Timers[timerId]
	_TimersLock.release()

def triTimeout(timerId):
	timer = None
	_TimersLock.acquire()
	if timerId in _Timers:
		timer = _Timers[timerId]
		del _Timers[timerId]
	_TimersLock.release()
	if timer:
		timer._onTimeout()


################################################################################
# TTCN-3 Test Component (TC)
################################################################################

class TestComponent:
	"""
	Implements most of the TestComponent TTCN-3 interface.
	"""
	# TC states
	STATE_INACTIVE = 0
	STATE_RUNNING = 1
	STATE_KILLED = 2
	STATE_STOPPED = 3

	# Static events - emitted conditionally on done, killed
	_ALL_DONE_EVENT = {'event': 'all.c.done'}
	_ALL_KILLED_EVENT = {'event': 'all.c.killed'}

	_ANY_DONE_EVENT = {'event': 'any.c.done'}
	_ANY_KILLED_EVENT = {'event': 'any.c.killed'}

	def __init__(self, name=None, alive=False):
		"""
		Creates a new Test Component (TC), that is theoretically
		suitable for MTC or PTC.

		@type  name: string, or None
		@param name: the name of the component.
		@type  alive: bool
		@param alive: TTCN-3 alive parameter.
		"""
		self._name = name
		if not self._name:
			self._name = "tc_%d" % _getNewId()

		self._mutex = threading.RLock()

		# exposed Ports, indexed by their name (string)
		self._ports = {}

		# The parent testcase
		self._testcase = None

		# Taints this TC as MTC or not
		self._mtc = False

		# (P)TC state
		self._state = self.STATE_INACTIVE
		# (P)TC aliveness
		self._alive = alive
		# PTC local verdict
		self._verdict = VERDICT_NONE

		# Special internal events used by stop() and kill()
		self._STOP_COMMAND = {'event': 'stop_ptc', 'ptc': self}
		self._KILL_COMMAND = {'event': 'kill_ptc', 'ptc': self}

		# The event fired (through the system queue) when the TC is done()
		self._DONE_EVENT = {'event': 'done', 'ptc': self}
		# ... and when it's killed()
		self._KILLED_EVENT = {'event': 'killed', 'ptc': self}
		# The associated branch conditions to use in alt
		self.DONE = _BranchCondition(_getSystemQueue(), self._DONE_EVENT)
		self.KILLED = _BranchCondition(_getSystemQueue(), self._KILLED_EVENT)

		# Filled when executing a behaviour
		self.system = None

		logTestComponentCreated(id_=str(self))

	def _lock(self):
		self._mutex.acquire()

	def _unlock(self):
		self._mutex.release()

	def _setState(self, state):
		self._lock()
		self._state = state
		self._unlock()
		logInternal("%s switched its state to %s" % (str(self), str(state)))

	def _getState(self):
		self._lock()
		state = self._state
		self._unlock()
		return state

	def _finalize(self):
		"""
		Prepares the TC for discarding: purge all port queues.
		"""
		for port in self._ports.values():
			logInternal("Finalizing port %s" % port)
			port.stop()
			port._finalize()

	def _makeMtc(self, testcase):
		"""
		Flags this TC as being the MTC for the given testcase.
		"""
		self._mtc = True
		self._testcase = testcase

	def __str__(self):
		return self._name

	def __getitem__(self, name):
		"""
		Returns a port instance.
		@rtype: Port instance
		@returns: the port associated to portName.
		"""
		if name not in self._ports:
			port = Port(self, name)
			self._ports[name] = port
			port.start()
		return self._ports[name]

	# Behaviour thread management

	def _start(self, behaviour, **kwargs):
		"""
		This method is called within the new PTC thread.
		Additional startup code, etc.
		"""
		logTestComponentStarted(id_=str(self), behaviour=behaviour._name)
		try:
			# Initialize the local context associated to this PTC
			getLocalContext().setTc(self)
			getLocalContext().setTestCase(self._testcase)
			self.system = self._testcase.system

			# Execute the user code
			behaviour._execute(**kwargs)

			self._doStop("PTC %s ended normally" % str(self))  # Non-alive components are automatically killed by a stop.

		except TestermanStopException:
			self._doStop("PTC %s stopped explicitly" % str(self))

		except TestermanKillException:
			# In this special case, we don't update the testcase verdict (violent death)
			self._doStop("PTC %s killed" % str(self), forward_verdict=False)
			self._doKill()

		except Exception:
			# Non-control exception.
			self._setverdict(VERDICT_ERROR)
			logUser(tc=str(self), message="PTC %s stopped on error:\n%s" % (str(self), getBacktrace()))
			self._doStop("PTC %s stopped on error" % str(self))
			# Kill it
			self._doKill()

	def _setverdict(self, verdict):
		"""
		Updates the local verdict (may be the testcase verdict if the tc is the mtc)

		TTCN-3 overwriting rules:
		fail > [ pass, inconc, none ]
		pass > none
		inconc > pass, none

		to sum it up: fail > inconc > pass.

		'error' overwrites them all.

		@type  verdict: string in [ "none", "pass", "fail", "inconc", "error" ]
		@param verdict: the new verdict
		"""
		updated = False
		self._lock()

		if verdict == VERDICT_ERROR and self._verdict != VERDICT_ERROR:
			self._verdict = verdict
			updated = True
		elif verdict == VERDICT_FAIL and self._verdict in [VERDICT_NONE, VERDICT_PASS, VERDICT_INCONC]:
			self._verdict = verdict
			updated = True
		elif verdict == VERDICT_INCONC and self._verdict in [VERDICT_NONE, VERDICT_PASS]:
			self._verdict = verdict
			updated = True
		elif verdict == VERDICT_PASS and self._verdict in [VERDICT_NONE]:
			self._verdict = verdict
			updated = True

		self._unlock()

		logVerdictUpdated(tc=str(self), verdict=self._verdict)

		# Auto-stop management
		if self._mtc:
			if self._testcase._stopOnFailure and verdict in [VERDICT_FAIL]:
				logInternal("Stopping TestCase on failure (autostop is set)")
				stop()

	def _getverdict(self):
		"""
		Returns the current local verdict.
		@rtype: string in [ "none", "pass", "fail", "inconc", "error" ]
		@returns: the current verdict
		"""
		self._lock()
		ret = self._verdict
		self._unlock()
		return ret

	def _updateTestCaseVerdict(self):
		"""
		Pushes the local verdict to the MTC verdict.
		"""
		self._testcase._mtc._setverdict(self._verdict)

	def _doStop(self, message, forward_verdict=True):
		"""
		Sets to stopped state, emit signals, additional transitions to killed, etc - if needed.
		"""
		logTestComponentStopped(id_=str(self), verdict=self._verdict, message=message)
		if forward_verdict:
			self._updateTestCaseVerdict()

		if not self._alive:
			if not self._getState() == self.STATE_KILLED:
				# According to TTCN-3, a stopped non-alive component is a killed component.
				logTestComponentKilled(id_=str(self), message="PTC %s, non-alive, automatically killed after stop" % str(self))
				self._setState(self.STATE_KILLED)
				self._finalize()
				self._emitDoneEvent()
				self._emitKilledEvent()
		else:
			if not self._getState() == self.STATE_STOPPED:
				self._setState(self.STATE_STOPPED)
				self._emitDoneEvent()

	def _emitDoneEvent(self):
		_postSystemEvent(self._DONE_EVENT, self)
		# If we are the last DONE, emit a all_component._DONE_EVENT too
		for ptc in self._testcase._ptcs:
			if ptc.alive():
				return
		# OK, Last one.
		_postSystemEvent(self._ALL_DONE_EVENT, None)

	def _emitKilledEvent(self):
		_postSystemEvent(self._KILLED_EVENT, self)
		# If we are the last KILLED, emit a all_component._KILLED_EVENT too
		for ptc in self._testcase._ptcs:
			if ptc.alive():
				return
		# OK, Last one.
		_postSystemEvent(self._ALL_KILLED_EVENT, None)

	def _doKill(self):
		"""
		Sets to killed state, emits killed signal, etc - if needed.
		"""
		if self._getState() != self.STATE_KILLED:
			logTestComponentKilled(id_=str(self), message="killed")
			self._setState(self.STATE_KILLED)
			self._finalize()
			self._emitKilledEvent()

	def _raiseStopException(self):
		"""
		Wrapper function due to the fact that we cannot raise an exception in a lambda.
		"""
		raise TestermanStopException()

	def _raiseKillException(self):
		"""
		Wrapper function due to the fact that we cannot raise an exception in a lambda.
		"""
		raise TestermanKillException()

	def _getAltPrefix(self):
		"""
		Provides some additional messages to catch in an alt for internal reasons.
		"""
		return [
			[_BranchCondition(_getSystemQueue(), self._STOP_COMMAND), self._raiseStopException],
			[_BranchCondition(_getSystemQueue(), self._KILL_COMMAND), self._raiseKillException],
		]

	# TTCN-3 compliant interface

	def _log(self, msg):
		logUser(tc=str(self), message=str(msg))

	def alive(self):
		"""
		TTCN-3 alive():
		For alive TC:
		Returns True is the TC is inactive, running, or stopped,
		or false if killed.
		For non-alive TC:
		Returns True if the TC is inactive or running, False otherwise.

		@rtype: bool
		@returns: True if the component is alive, False otherwise.
		"""
		if self._mtc:
			return True

		if self._alive:
			return not (self._getState() == self.STATE_KILLED)

		return (self._getState() in [self.STATE_INACTIVE, self.STATE_RUNNING])

	def running(self):
		"""
		TTCN-3 running()
		Returns true if the TC is executing a behaviour.

		@rtype: bool
		@returns: True if the TC is running, False otherwise.
		"""
		if self._mtc:
			return True
		return (self._getState() == self.STATE_RUNNING)

	def start(self, behaviour, **kwargs):
		"""
		TTCN-3 start()
		Binds and runs a behaviour to a TC.

		@type  behaviour: a Behaviour object
		@param behaviour: the behaviour to bind to the PTC
		"""
		if self._mtc:
			return

		if not self.alive():
			raise TestermanTtcn3Exception("Invalid operation: you cannot start a behaviour on a PTC which is not alive anymore.")

		if self._getState() == self.STATE_RUNNING:
			raise TestermanTtcn3Exception("Invalid operation: you cannot start a behaviour on a running PTC.")

		_removeSystemEvent(self._DONE_EVENT, self)
		_removeSystemEvent(self._ALL_DONE_EVENT, None)

		logInternal("Starting %s..." % str(self))
		self._setState(self.STATE_RUNNING)
		behaviour._setPtc(self)

		behaviourThread = threading.Thread(target=self._start, args=(behaviour,), kwargs=kwargs)
		behaviourThread.start()

	def stop(self):
		"""
		TTCN-3 stop()
		Stops the TC.
		"""
		if self._mtc:
			raise TestermanStopException()
		else:
			if self._getState() == self.STATE_RUNNING:
				logInternal("Stopping %s..." % str(self))
				_postSystemEvent(self._STOP_COMMAND, self)

	def kill(self):
		"""
		TTCN-3 kill()
		Kills a TC.
		"""
		if self._mtc:
			self._testcase.stop()
		else:
			if self._getState() == self.STATE_RUNNING:
				_postSystemEvent(self._KILL_COMMAND, self)

	def done(self):
		"""
		TTCN-3 done()
		Waits for the TC termination (warning: no timeout).
		"""
		if not self._getState() == self.STATE_RUNNING:
			return
		alt([[self.DONE, lambda: RETURN]])

	def killed(self):
		"""
		TTCN-3 killed()
		Waits for the TC termination (warning: no timeout).
		"""
		if self._getState() == self.STATE_KILLED:
			return
		alt([[self.KILLED, lambda: RETURN]])


###############################################################################
# TTCN-3 Port
###############################################################################

class Port:
	"""
	TTCN-3 Port object.
	"""
	def __init__(self, tc, name=None):
		self._name = name
		if not self._name:
			self._name = "port_%d" % _getNewId()
		self._mutex = threading.RLock()

		# The internal port's message queue
		self._messageQueue = []

		# The port state.
		self._started = False
		# associated test component.
		self._tc = tc

		# Ports connected to this port.
		self._connectedPorts = []
		# The test system interface we are mapped to, if any.
		self._mappedTsiPort = None

		# a pipe ((r, w) fds) to notify that the port has something new in it.
		self._notifier = None

	def getNotifierFd(self):
		"""
		Returns the (pipe) fd to watch to be notified
		of a new message on this port.
		"""
		return self._notifier[0]

	def _lock(self):
		self._mutex.acquire()

	def _unlock(self):
		self._mutex.release()

	def __str__(self):
		return "%s.%s" % (str(self._tc), self._name)

	def _finalize(self):
		pass

	def _isMapped(self):
		return self._mappedTsiPort is not None

	def _isConnectedTo(self, port):
		return port in self._connectedPorts

	def _enqueue(self, message, from_):
		self._lock()
		if self._started:
			self._messageQueue.append((message, from_))
			try:
				os.write(self._notifier[1], b'r')
				logInternal("port %s: notifying a new message for reader on %s" % (self, self._notifier[0]))
			except Exception as e:
				logInternal("port %s: async notifier error %s" % (self, e))
				pass
		# else not started: not enqueueing anything.
		self._unlock()

	# TTCN-3 compliant operations
	def send(self, message, to=None):
		"""
		Sends a message to the connected ports or the mapped port.

		@type  message: any structure
		@param message: the message to send through this port
		@type  to: string, or component instance, or list of component instances
		@param to: an optional SUT address (string) or target component(s).

		@rtype: bool
		@returns: True if the message has been sent, False if not (port stopped)
		"""
		logInternal("sending a message through %s" % str(self))
		if self._started:
			messageToLog = _expandTemplate(message)
			messageToSend = _encodeTemplate(message)

			# Mapped port first.
			if self._mappedTsiPort:
				logMessageSent(fromTc=str(self._tc), fromPort=self._name, toTc="system", toPort=self._mappedTsiPort._name, message=messageToLog, address=to)
				self._mappedTsiPort.send(messageToSend, to)
			else:
				for port in self._connectedPorts:
					if not to or port._tc == to or (isinstance(to, list) and port._tc in to):
						logMessageSent(fromTc=str(self._tc), fromPort=self._name, toTc=str(port._tc), toPort=port._name, message=messageToLog, address=to)
						port._enqueue(messageToSend, self._tc)
			return True
		else:
			return False

	def receive(self, template=None, value=None, sender=None, from_=None, timeout=None, on_timeout=None):
		"""
		Waits (blocking if timeout = None) for template to be received on this port.
		"""
		if self._started:
			if timeout:
				timer = Timer(timeout, name='implicit receive timer')
				timer.start()
				alt([
					[self.RECEIVE(template, value, sender, from_)],
					[timer.TIMEOUT,
					 lambda: on_timeout()
					],
				])
				timer.stop()
			else:
				alt([[self.RECEIVE(template, value, sender, from_)]])

	def start(self):
		"""
		Starts the port (after purging its queue)
		"""
		self._lock()
		if not self._started:
			self._messageQueue = []
			self._started = True
			try:
				self._notifier = os.pipe()
			except Exception as e:
				self._unlock()
				raise Exception("Unable to start port %s: %s" % (str(self), e))
		self._unlock()
		logInternal("%s started" % str(self))

	def stop(self):
		"""
		Stops the port, keeping it from receiving further messages.
		Current enqueued messages are kept.
		"""
		self._lock()
		if self._started:
			self._started = False
			try:
				os.close(self._notifier[0])
				os.close(self._notifier[1])
			except Exception:
				pass
			self._notifier = None
		self._unlock()
		logInternal("%s stopped" % str(self))

	def clear(self):
		"""
		Purges the internal queue, without stopping the port.
		"""
		self._lock()
		self._messageQueue = []
		self._unlock()
		logInternal("%s cleared" % str(self))

	def RECEIVE(self, template=None, value=None, sender=None, from_=None):
		"""
		Returns the branch condition to use in alt()

		@type  template: any structure valid for a template
		@param template: the template to match
		@type  value: string
		@param value: the name of the value() variable to store the received message to.
		@type  sender: string
		@param sender: the name of the value() variable to store the sender of the message to.
		@type  from_: string
		@param from_: the SUT address from which the message should be received
		"""
		return _BranchCondition(self, template, value, sender, from_)


###############################################################################
# TTCN-3 Behaviour
###############################################################################

class Behaviour:
	"""
	The class to subclass and whose body(self, args) must be implemented
	to run as a behaviour within a PTC.
	"""
	def __init__(self):
		self._name = self.__class__.__name__
		#: associated PTC
		self._ptc = None

	def __str__(self):
		return self._name

	def _setPtc(self, ptc):
		self._ptc = ptc

	def __getitem__(self, name):
		"""
		Convenience/Diversion to the associated PTC ports.
		"""
		return self._ptc[name]

	def _log(self, msg):
		"""
		Diversion to the associated PTC log.
		"""
		self._ptc._log(msg)

	# body does not exist in the base class, but must be implemented in the user class.

	def _execute(self, **kwargs):
		"""
		Executes the body part.
		Or nothing if no body has been defined.
		"""
		body = getattr(self, 'body')
		if callable(body):
			body(**kwargs)

	def stop(self):
		"""
		TTCN-3: stop interface from within a PTC - equivalent to the stop statement.
		"""
		stop()


################################################################################
# TTCN-3 Testcase
################################################################################

class TestCase:
	"""
	Main TestCase class, representing a TTCN-3 testcase.
	"""

	# The role the testcase is used for: preamble, postamble, or testcase/None,
	# i.e. as an actual testcase.
	_role = "testcase"

	def __init__(self, title=None, id_suffix=None):
		self._title = title
		if not self._title:
			self._title = ''
		self._idSuffix = id_suffix
		self._description = trim(self.__doc__)
		self._mutex = threading.RLock()
		self._name = self.__class__.__name__
		# This is a list of the ptc created by/within this testcase.
		self._ptcs = []
		self._stopOnFailure = False
		logTestcaseCreated(str(self), role=self._role)

		self._mtc = None
		self._system = None

		# Aliases, provided for convenience in user part.
		self.system = None
		self.mtc = None

	def __str__(self):
		"""
		Returns the testcase identifier.
		"""
		if self._idSuffix is not None:
			return '%s_%s' % (self._name, self._idSuffix)
		else:
			return self._name

	def _lock(self):
		self._mutex.acquire()

	def _unlock(self):
		self._mutex.release()

	def _createMtc(self):
		"""
		Creates the MTC component.
		"""
		tc = TestComponent(name="mtc")
		tc._testcase = self
		tc._makeMtc(self)
		return tc

	def _finalize(self):
		"""
		Performs a test case finalization:
		- stop all PTCs
		- stop all timers
		- cleanup the system component
		"""
		for ptc in self._ptcs:
			ptc.stop()
		for ptc in self._ptcs:
			ptc.done()

		self._mtc._finalize()

		_stopAllTimers()

		self._system._finalize()

	def setverdict(self, verdict):
		"""
		Sets the testcase verdict.
		Provided for convenience - DEPRECATED.
		"""
		return self._mtc._setverdict(verdict)

	def getverdict(self):
		"""
		Returns the current testcase verdict.
		Provided for convenience - DEPRECATED.
		"""
		return self._mtc._getverdict()

	def set_description(self, description):
		"""
		Sets an extended, possibly dynamic description for the testcase.
		@type  description: string
		@param description: the description
		"""
		self._description = description

	def create(self, name=None, alive=False):
		"""
		Creates and returns a (P)TC.
		The resulting TC will be associated to the testcase.

		@type  name: string
		@param name: the name of the PTC.
		@type  alive: bool
		@param alive: TTCN-3 TC alive parameter.

		@rtype: TestComponent
		@returns: a new TestComponent.
		"""
		tc = TestComponent(name, alive)
		tc._testcase = self
		self._ptcs.append(tc)
		# Remove state events that are no longer relevant
		_removeSystemEvent(TestComponent._ALL_KILLED_EVENT, None)
		return tc

	# NB: No default implementation of body() since its signature would not be
	# matched by most testcases, anyway.

	def execute(self, **kwargs):
		try:
			self._mtc = self._createMtc()
			self._system = SystemTestComponent()
			# Aliases kept for compatibility
			self.mtc = self._mtc
			self.system = self._system

			# Let's set the global context
			getLocalContext().setTc(self._mtc)
			getLocalContext().setTestCase(self)

			# Make sure no old system messages remain in queue
			_resetSystemQueue()

			logTestcaseStarted(str(self), title=self._title)

			# Install a default Test Adapter configuration if none is already set
			if not _getCurrentTestAdapterConfiguration():
				TestermanTCI.logInternal("Using default test adapter configuration")
				with_test_adapter_configuration(DEFAULT_TEST_ADAPTER_CONFIGURATION_NAME)

			# Initialize static connections
			if _getCurrentTestAdapterConfiguration():
				tsiPortList = _getCurrentTestAdapterConfiguration()._getTsiPortList()
			else:
				tsiPortList = []
			TestermanSA.triExecuteTestCase(str(self), tsiPortList)

			# Call the body
			body = getattr(self, 'body')
			if callable(body):
				body(**kwargs)

		except TestermanStopException:
			logInternal("Testcase explicitly stop()'d")

		except Exception:
			self._mtc._setverdict(VERDICT_ERROR)
			log("Testcase stopped on error:\n%s" % getBacktrace())

		try:
			self._finalize()
		except Exception:
			logInternal("Exception while finalizing testcase:\n%s" % getBacktrace())

		# Final static connection reset
		TestermanSA.triSAReset()

		# Reset the system queue
		_resetSystemQueue()

		# Register the execution status in the ATS map
		_AtsResults.append(dict(testcase_id=str(self), verdict=self._mtc._verdict))
		logTestcaseStopped(str(self), verdict=self._mtc._verdict, description=self._description)

		# Make sure we clean the local contexts
		_clearLocalContexts()

		# Now check if we can continue or stop here if the ATS has been cancelled
		if _isAtsCancelled():
			raise TestermanCancelException()

		verdict = self._mtc._getverdict()
		# Support for auto ATS stop on failure
		if _StopOnTestCaseFailure and verdict != PASS:
			logUser("Stopping ATS due to a testcase failure (autostop is set)")
			stop()
		else:
			return verdict

	def _log(self, message):
		"""
		Logging at testcase level is equivalent to logging at MTC level.
		"""
		self._mtc._log(message)

	def stop(self):
		"""
		TTCN-3: the stop operation can be applied to the MTC too.
		"""
		stop()

	def stop_testcase_on_failure(self, stop=True):
		"""
		Set whether the TestCase should stop automatically as soon as its MTC verdict
		is set to ERROR or FAIL.
		"""
		self._stopOnFailure = stop


################################################################################
# Some tools: Preamble & Postamble
################################################################################

class Preamble(TestCase):
	_role = "preamble"

class Postamble(TestCase):
	_role = "postamble"


###############################################################################
# System TC
###############################################################################

class SystemTestComponent:
	"""
	This is a special object interfacing the TRI, via its test system interface
	ports, to the TTCN-3 userland.
	"""
	def __init__(self):
		self._name = "system"
		self._tsiPorts = {}
		logTestComponentCreated(id_=str(self))

	def __str__(self):
		return self._name

	def __getitem__(self, name):
		"""
		Returns (and creates, if needed) a tsi port instance.
		"""
		if name not in self._tsiPorts:
			self._tsiPorts[name] = TestSystemInterfacePort(name)
		return self._tsiPorts[name]

	def _finalize(self):
		"""
		Unmap all mapped tsi ports.
		"""
		for (name, tsiPort) in self._tsiPorts.items():
			for port in [p for p in tsiPort._mappedPorts]:  # copy the list
				port_unmap(port, tsiPort)


################################################################################
# Test System Interface Port
################################################################################

class TestSystemInterfacePort:
	"""
	This Port "specialization" interfaces the TRI with the userland.
	"""
	def __init__(self, name):
		self._name = name
		self._mappedPorts = []

	def __str__(self):
		return "system.%s" % self._name

	def _enqueue(self, message, sutAddress):
		"""
		Forwards an incoming message (from TRI) to the ports mapped to this tsi port.
		Called by triEnqueueMsg.
		"""
		for port in self._mappedPorts:
			logMessageSent(fromTc="system", fromPort=self._name, toTc=str(port._tc), toPort=port._name, message=message, address=sutAddress)
			port._enqueue(message, sutAddress)

	def send(self, message, sutAddress):
		"""
		Specialized reimplementation. Calls the tri interface.
		"""
		return TestermanSA.triSend(None, self._name, sutAddress, message)


################################################################################
# TTCN-3 primitives for Testcase and Control part
################################################################################

def stop(retcode=0):
	"""
	Stops the current testcase or ATS, depending on where the instruction appears.

	When executed from a testcase/behaviour, stops the testcase/behaviour
	with the last known verdict. 'code' is ignored in this case.

	When used from the control part, stops the ATS, setting its result code to
	code, if provided.

	@type  retcode: integer
	@param retcode: the return code, only valid for Control part.
	"""
	raise TestermanStopException(retcode)


def log(msg):
	"""
	Logs a user message.

	@type  msg: string
	@param msg: the message to log
	"""
	tc = getLocalContext().getTc()
	if tc:
		tc._log(msg)
	else:
		logUser(msg)


def setverdict(verdict):
	"""
	Sets the local verdict.
	"local" means: the currently running PTC (or MTC)

	@type  verdict: string in [ "none", "pass", "fail", "inconc", "error" ]
	@param verdict: the new verdict
	"""
	tc = getLocalContext().getTc()
	if tc:
		tc._setverdict(verdict)
	else:
		raise TestermanTtcn3Exception("Setting a verdict in control part - not applicable")


def getverdict():
	"""
	Gets the local verdict.
	"local" means: the currently running PTC (or MTC)

	@rtype: string in [ "none", "pass", "fail", "inconc", "error" ]
	@returns: the current verdict
	"""
	tc = getLocalContext().getTc()
	if tc:
		return tc._getverdict()
	else:
		raise TestermanTtcn3Exception("Getting a verdict in control part - not applicable")


def connect(portA, portB):
	"""
	Connects portA and portB (symmetrical connection).

	@type  portA: Port
	@param portA: one of the port to connect.
	@type  portB: Port
	@param portB: the other port to connect.
	"""
	if portA._isConnectedTo(portB):
		logInternal("Multiple connection attempts between %s and %s. Discarding." % (str(portA), str(portB)))
		return

	if portA._isMapped() or portB._isMapped():
		raise TestermanTtcn3Exception("Cannot connect %s and %s: at least one of these ports is already mapped." % (str(portA), str(portB)))

	for port in portA._connectedPorts:
		if port._tc == portB._tc:
			raise TestermanTtcn3Exception("Cannot connect %s and %s: %s is already connected to %s" % (str(portA), str(portB), str(portA), str(port)))
	for port in portB._connectedPorts:
		if port._tc == portA._tc:
			raise TestermanTtcn3Exception("Cannot connect %s and %s: %s is already connected to %s" % (str(portA), str(portB), str(portB), str(port)))

	portA._connectedPorts.append(portB)
	portB._connectedPorts.append(portA)


def disconnect(portA, portB):
	"""
	Disconnects portA and portB.
	Does nothing if they are not connected.
	"""
	if portA in portB._connectedPorts:
		portB._connectedPorts.remove(portA)
	if portB in portA._connectedPorts:
		portA._connectedPorts.remove(portB)


# Map[tsiPort._name] = tsiPort
_TsiPorts = {}
_TsiPortsLock = threading.RLock()

def port_map(port, tsiPort):
	"""
	TTCN-3 map()
	Maps a port to a test system interface port.

	@type  port: Port
	@param port: the port to map
	@type  tsiPort: TestSystemInterfacePort
	@param tsiPort: the test system interface to map the port to
	"""
	if port._isMapped():
		raise TestermanTtcn3Exception("Cannot map %s to %s: %s is already mapped" % (str(port), str(tsiPort), str(port)))

	status = TestermanSA.triMap(port, tsiPort._name)
	if status == TestermanSA.TR_Error:
		raise TestermanTtcn3Exception("Cannot map %s to %s: triMap returned TR_Error, probably a missing binding" % (str(port), str(tsiPort._name)))

	_TsiPortsLock.acquire()
	_TsiPorts[tsiPort._name] = tsiPort
	_TsiPortsLock.release()
	port._mappedTsiPort = tsiPort
	tsiPort._mappedPorts.append(port)


def port_unmap(port, tsiPort):
	"""
	TTCN-3 unmap()
	Unmaps a mapped port.

	@type  port: Port
	@param port: the port to unmap from the tsiPort
	@type  tsiPort: TestSystemInterfacePort
	@param tsiPort: the tsi port to unmap
	"""
	TestermanSA.triUnmap(port, tsiPort._name)
	_TsiPortsLock.acquire()
	if tsiPort._name in _TsiPorts:
		port._mappedTsiPort = None
		if port in tsiPort._mappedPorts:
			tsiPort._mappedPorts.remove(port)
		if tsiPort._mappedPorts == []:
			del _TsiPorts[tsiPort._name]
	_TsiPortsLock.release()


################################################################################
# Some built-in functions (both TTCN-3 and for convenience)
################################################################################

def octetstring(s):
	"""
	Enables to get a human-readable representation for TTCN-3 octetstring:
	'aabb00'O
	-> octetstring('aabb00')
	"""
	return binascii.unhexlify(s)


################################################################################
# alt() management
################################################################################

def _setValue(name, message):
	"""
	Called by alt() to store a message to a variable.
	"""
	getLocalContext().setValue(name, message)


def value(name):
	"""
	Gets a saved value after a match.

	@type  name: string
	@param name: the name of the value to retrieve

	@rtype: object, or None
	@returns: the matched value object, if any, or None if the value was not set.
	"""
	return getLocalContext().getValue(name)


def _setSender(name, sender):
	"""
	Called by alt() to store a sender to a variable.
	"""
	getLocalContext().setSender(name, sender)


def sender(name):
	"""
	Gets a saved sender after a match.

	@type  name: string
	@param name: the name of the sender to retrieve

	@rtype: string, or None
	@returns: the matched sender, if any, or None if the sender was not set.
	"""
	return getLocalContext().getSender(name)


def alt(alternatives):
	"""
	TTCN-3 alt(),
	with some minor modifications to make it more convenient.

	@type  alternatives: list of [ callable, (Port, any, string), callable, callable, ... ]
	@param alternatives: a list of alternatives
	"""
	# Gets some basic things to intercept whenever we enter an alt
	additionalInternalAlternatives = getLocalContext().getTc()._getAltPrefix()
	for a in additionalInternalAlternatives:
		alternatives.insert(0, a)

	# Now add default alternatives from altstep activations
	for a in getLocalContext().getDefaultAlternatives():
		alternatives.append(a)

	logInternal("Number of alternatives for this alt: %s" % str(len(alternatives)))

	# Step 1. Preparation.
	portAlternatives = {}
	watchedPortsFds = []

	systemQueueWatched = False

	for alternative in alternatives:
		guard = None
		if callable(alternative[0]):
			guard = alternative[0]
			condition = alternative[1]
			actions = alternative[2:]
		else:
			guard = None
			condition = alternative[0]
			actions = alternative[1:]

		if condition.port not in portAlternatives and condition.port._started:
			portAlternatives[condition.port] = []
			if condition.port is _getSystemQueue():
				condition.port._registerListener()
				systemQueueWatched = True
			watchedPortsFds.append(condition.port.getNotifierFd())
		if condition.port in portAlternatives:
			portAlternatives[condition.port].append((guard, condition, actions))

	logInternal("alt: tc %s is watching the following fds: %s - watching the system queue: %s" % (getLocalContext().getTc(), watchedPortsFds, systemQueueWatched))

	# Step 2.
	matchedInfo = None
	repeat = False
	try:
		while (not matchedInfo) or repeat:
			# Reset info in case of a repeat
			matchedInfo = None
			repeat = False

			for (port, portAltList) in portAlternatives.items():

				if port is _getSystemQueue():
					port._lock()
					try:
						port._acknowledgeNotification()
						for (message, from_) in port._messageQueue:
							for (guard, condition, actions) in portAltList:
								match = False
								# Special message matches
								if isinstance(message, dict) and condition.template['event'].startswith('any.'):
									if condition.template['event'] == 'any.c.done':
										if message.get('event') == 'done':
											match = True
									elif condition.template['event'] == 'any.c.killed':
										if message.get('event') == 'killed':
											match = True

									if match:
										matchedInfo = (guard, condition, actions, message, None)
										break

								# Standard system message matches - consumed if matched
								else:
									(match, _, _) = templateMatch(message, condition.template)
									if match:
										matchedInfo = (guard, condition, actions, message, None)
										port._remove(message, from_)
										break

							if matchedInfo:
								break
					except Exception as e:
						port._unlock()
						logInternal("Exception while analyzing system events: %s" % str(e))
						raise
					port._unlock()
					if matchedInfo:
						(guard, condition, actions, message, _) = matchedInfo
						branch = condition.template['event']
						if branch == 'timeout':
							logTimeoutBranchSelected(id_=str(condition.template['timer']))
						elif branch == 'done':
							logDoneBranchSelected(id_=str(condition.template['ptc']))
						elif branch == 'killed':
							logKilledBranchSelected(id_=str(condition.template['ptc']))
						elif branch == 'all.c.done':
							logDoneBranchSelected(id_='all')
						elif branch == 'all.c.killed':
							logKilledBranchSelected(id_='all')
						elif branch == 'any.c.done':
							logDoneBranchSelected(id_='any')
						elif branch == 'any.c.killed':
							logKilledBranchSelected(id_='any')
						else:
							logInternal('system event received in system queue: %s' % repr(condition.template))

						for action in actions:
							if callable(action):
								action = action()
							if action == REPEAT:
								repeat = True
								break
							elif action == RETURN:
								return
						if repeat:
							break

					else:
						pass

				else:
					# Normal port. Always consume the popped message.
					message = None
					port._lock()
					try:
						if port._messageQueue:
							(message, from_) = port._messageQueue[0]
							port._messageQueue = port._messageQueue[1:]
							try:
								os.read(port._notifier[0], 1)
							except Exception:
								pass
					except Exception as e:
						port._unlock()
						logInternal("Exception while consuming standard port message: %s" % str(e))
						raise e
					port._unlock()
					if message is not None:
						for (guard, condition, actions) in [x for x in portAltList if (x[0] and x[0]()) or (x[0] is None)]:
							if condition.from_ and condition.from_ != from_:
								logInternal("not matching condition: not received from the expected address (expected: %s, got: %s)" % (condition.from_, from_))
								match = False
								decodedMessage = message
							else:
								(match, decodedMessage, mismatchedPath) = templateMatch(message, condition.template)
							if not match:
								logTemplateMismatch(tc=port._tc, port=port._name, message=decodedMessage, template=_expandTemplate(condition.template), encodedMessage=message, mismatchedPath=mismatchedPath)
							else:
								matchedInfo = (guard, condition, actions, message, decodedMessage)
								logTemplateMatch(tc=port._tc, port=port._name, message=decodedMessage, template=_expandTemplate(condition.template), encodedMessage=message)
								if condition.value:
									_setValue(condition.value, decodedMessage)
								if condition.sender:
									_setSender(condition.sender, from_)
								for action in actions:
									if callable(action):
										action = action()
									if action == REPEAT:
										repeat = True
										break
									elif action == RETURN:
										return
								break
						if matchedInfo:
							break
						else:
							pass
					else:
						pass

			# Now wait until another message arrives on one of our watched ports (if we have to wait)
			if (not matchedInfo) or repeat:
				try:
					logInternal("alt: tc %s is renewing its subscription on the following fds: %s" % (getLocalContext().getTc(), watchedPortsFds))
					r, w, e = select.select(watchedPortsFds, [], [], 1)
				except OSError as e:
					if e.args[0] == 4:  # EINTR: Interrupted system call
						stop()
					else:
						raise

	except Exception as e:
		logInternal("exception in alt(): %s (%s)" % (str(e), repr(e)))
		if systemQueueWatched:
			_getSystemQueue()._unregisterListener()
		raise e

	if systemQueueWatched:
		_getSystemQueue()._unregisterListener()


# Control "Keywords" for alt().
def REPEAT():
	return REPEAT

def RETURN():
	return RETURN


################################################################################
# System/internal queue
################################################################################

class SystemQueue(Port):
	"""
	A special internal communication port used as a system messaging queue for:
	- timeout management
	- inter-TC control events (kill-, stop-related operations)

	Each alt() watching the system queue should register a dedicated notifier.
	"""
	def __init__(self):
		Port.__init__(self, tc=None, name='__system_queue__')
		self._pipes = []

	def _registerListener(self):
		pipe = getLocalContext().getSystemQueueNotifier()
		self._lock()
		if pipe not in self._pipes:
			self._pipes.append(pipe)
		self._unlock()
		logInternal("system queue: tc %s registered as a listener (fd %s)" % (getLocalContext().getTc(), pipe[0]))
		return pipe

	def getNotifierFd(self):
		pipe = getLocalContext().getSystemQueueNotifier()
		return pipe[0]

	def _unregisterListener(self):
		pipe = getLocalContext().getSystemQueueNotifier()
		self._lock()
		try:
			self._pipes.remove(pipe)
		except Exception:
			pass
		self._unlock()
		getLocalContext().cleanSystemQueueNotifier()
		logInternal("system queue: tc %s unregistered as a listener (fd %s)" % (getLocalContext().getTc(), pipe[0]))

	def _notifyListeners(self):
		"""
		Notify current system queue listeners.
		"""
		for p in self._pipes:
			try:
				os.write(p[1], b'r')
				logInternal("system queue: notifying a new message for reader on %s" % (p[0]))
			except Exception as e:
				logInternal("system queue: async notifier error %s" % (e))
				pass

	def _enqueue(self, message, from_):
		"""
		The system queue implementation for enqueue.
		"""
		logInternal("system queue: enqueuing message from %s" % (str(from_)))
		self._lock()
		self._messageQueue.append((message, from_))
		self._notifyListeners()
		self._unlock()

	def _acknowledgeNotification(self):
		"""
		To be called by a listener when it acknowledges new messages.
		Purges its notification pipe to avoid overflow.
		"""
		pipe = getLocalContext().getSystemQueueNotifier()
		try:
			f = pipe[0]
			r, w, e = select.select([f], [], [], 0)
			if f in r:
				os.read(f, 1000)
				logInternal("system queue: tc %s acknowledged new message notification on fd %s" % (getLocalContext().getTc(), f))
		except Exception:
			pass

	def _remove(self, message, from_):
		"""
		Consumes a particular message from the system queue.
		"""
		self._lock()
		try:
			self._messageQueue.remove((message, from_))
		except ValueError:
			pass
		self._unlock()


_SystemQueue = SystemQueue()

def _getSystemQueue():
	return _SystemQueue

def _resetSystemQueue():
	"""
	Resets the system queue by restarting the implementing Port.
	"""
	_getSystemQueue().stop()
	_getSystemQueue().start()

def _postSystemEvent(event, from_):
	"""
	Posts an event into the system bus.
	"""
	_getSystemQueue()._enqueue(event, from_)

def _removeSystemEvent(event, from_):
	"""
	Removes an event from the system bus.
	"""
	_getSystemQueue()._remove(event, from_)


################################################################################
# Test Adapter Configuration management - System Bindings management
################################################################################

_CurrentTestAdapterConfiguration = None
_AvailableTestAdapterConfigurations = {}


class TestAdapterConfiguration:
	def __init__(self, name):
		self._name = name
		self._tac = TestermanSA.TestAdapterConfiguration(name=name)
		_registerAvailableTestAdapterConfiguration(name, self)

	def bindByUri(self, tsiPort, uri, type_, **kwargs):
		return self._tac.bindByUri(tsiPort, uri, type_, **kwargs)

	def bind(self, tsiPort, uri, type_, **kwargs):
		"""
		The "default" binding method: by URI
		"""
		return self._tac.bindByUri(tsiPort, uri, type_, **kwargs)

	def _getTsiPortList(self):
		return self._tac.getTsiPortList()


def with_test_adapter_configuration(name):
	"""
	Testerman API function.

	Activates a Test Adapter Configuration:
	this installs the bindings (and desinstalls the previous ones, if any).
	"""
	return useTestAdapterConfiguration(name)


def useTestAdapterConfiguration(name):
	"""
	Activates a Test Adapter Configuration.
	"""
	global _CurrentTestAdapterConfiguration
	if _CurrentTestAdapterConfiguration:
		_CurrentTestAdapterConfiguration._tac._uninstall()
	if name in _AvailableTestAdapterConfigurations:
		tac = _AvailableTestAdapterConfigurations[name]
		tac._tac._install()
		_CurrentTestAdapterConfiguration = tac
	else:
		raise TestermanException("Unknown Test Adapter Configuration %s" % name)


def _registerAvailableTestAdapterConfiguration(name, tac):
	_AvailableTestAdapterConfigurations[name] = tac


def _getCurrentTestAdapterConfiguration():
	return _CurrentTestAdapterConfiguration


# Support for a default, built-in test adapter configuration.
DEFAULT_TEST_ADAPTER_CONFIGURATION_NAME = '__default__'
_DefaultTestAdapterConfiguration = TestAdapterConfiguration(DEFAULT_TEST_ADAPTER_CONFIGURATION_NAME)

def bind(tsiPort, uri, type_, **kwargs):
	log("TSI port '%s' bound to %s [%s]" % (tsiPort, uri, type_))
	return _DefaultTestAdapterConfiguration.bind(tsiPort, uri, type_, **kwargs)


################################################################################
# Template Conditions, i.e. Matching Mechanisms
################################################################################

class ConditionTemplate:
	"""
	This is a template proxy, like a CodecTemplate.
	"""
	def match(self, message, path=''):
		return True

	def value(self):
		"""
		Called when encoding a template.
		"""
		raise TestermanException("Matching mechanism %s cannot be valuated and used in a sent message." % self)


##
# Terminal conditions
##

class greater_than(ConditionTemplate):
	def __init__(self, value):
		self._value = value

	def match(self, message, path=''):
		try:
			return float(message) >= float(self._value)
		except Exception:
			return False

	def __repr__(self):
		return "(>= %s)" % str(self._value)

	def value(self):
		return self._value


class lower_than(ConditionTemplate):
	def __init__(self, value):
		self._value = value

	def match(self, message, path=''):
		try:
			return float(message) <= float(self._value)
		except Exception:
			return False

	def __repr__(self):
		return "(<= %s)" % str(self._value)

	def value(self):
		return self._value


class between(ConditionTemplate):
	def __init__(self, a, b):
		if a < b:
			self._a = a
			self._b = b
		else:
			self._a = b
			self._b = a

	def match(self, message, path=''):
		try:
			return float(message) <= float(self._b) and float(message) >= float(self._a)
		except Exception:
			return False

	def __repr__(self):
		return "(between %s and %s)" % (str(self._a), str(self._b))

	def value(self):
		return random.randint(self._a, self._b)


class any(ConditionTemplate):
	"""
	Following the TTCN-3 standard, equivalent to ?.
	- must be present
	- contains at least one element for dict/list/string
	"""
	def __init__(self):
		pass

	def match(self, message, path=''):
		if isinstance(message, (list, dict, str)):
			return bool(message)
		# Primitives/non-constructed types (and tuple)
		return True

	def __repr__(self):
		return "(?)"

	def value(self):
		return None


class any_or_none(ConditionTemplate):
	"""
	Equivalent to * in TTCN-3.
	"""
	def __init__(self):
		pass

	def match(self, message, path=''):
		return True

	def __repr__(self):
		return "(*)"

	def value(self):
		return None


class empty(ConditionTemplate):
	"""
	Applies to lists, strings, dict
	"""
	def __init__(self):
		pass

	def match(self, message, path=''):
		try:
			return len(message) == 0
		except Exception:
			return False

	def __repr__(self):
		return "(empty)"

	def value(self):
		return None


class pattern(ConditionTemplate):
	def __init__(self, pattern):
		self._pattern = pattern

	def match(self, message, path=''):
		if re.search(self._pattern, message):
			return True
		return False

	def __repr__(self):
		return "(pattern %s)" % str(self._pattern)


class omit(ConditionTemplate):
	"""
	Special template.
	Use it when you want to be sure you did not receive
	an entry in a dict (a field in a record).
	"""
	def __init__(self):
		pass

	def match(self, message, path=''):
		return False

	def __repr__(self):
		return "(omitted)"

	def value(self):
		return None


class equals_to(ConditionTemplate):
	"""
	Case-insensitive equality.
	"""
	def __init__(self, value):
		self._value = value

	def match(self, message, path=''):
		return str(message).lower() == str(self._value).lower()

	def __repr__(self):
		return "(=== %s)" % str(self._value)


##
# Non-terminal conditions
##

class not_(ConditionTemplate):
	def __init__(self, template):
		self._template = template

	def match(self, message, path=''):
		(m, _, _) = templateMatch(message, self._template, path)
		return not m

	def toMessage(self):
		return ('(not)', self._template)

	def __repr__(self):
		return "(not %s)" % str(self._template)


class ifpresent(ConditionTemplate):
	def __init__(self, template):
		self._template = template

	def match(self, message, path=''):
		(m, _, _) = templateMatch(message, self._template, path)
		return m

	def __repr__(self):
		return "(%s, if present)" % str(self._template)

	def toMessage(self):
		return ('(ifpresent)', self._template)


class length(ConditionTemplate):
	def __init__(self, template):
		self._template = template

	def match(self, message, path=''):
		(m, _, _) = templateMatch(len(message), self._template, path)
		return m

	def __repr__(self):
		return "(length %s)" % str(self._template)


class superset(ConditionTemplate):
	"""
	contains at least each element of the value (1 or more times)
	(list only)
	"""
	def __init__(self, *templates):
		self._templates = list(templates)

	def match(self, message, path=''):
		if not isinstance(message, list):
			return False
		for tmplt in self._templates:
			ret = False
			for e in message:
				(ret, _, _) = templateMatch(e, tmplt, path)
				if ret:
					break
			if not ret:
				return False
		return True

	def __repr__(self):
		return "(superset of [%s])" % ', '.join([str(x) for x in self._templates])

	def toMessage(self):
		return ('(superset)', self._templates)

	def value(self):
		return self._templates


class subset(ConditionTemplate):
	"""
	contains only elements from the template (1 or more times each)
	(list only)
	"""
	def __init__(self, *templates):
		self._templates = list(templates)

	def match(self, message, path=''):
		if not isinstance(message, list):
			return False
		for e in message:
			ret = False
			for tmplt in self._templates:
				(ret, _, _) = templateMatch(e, tmplt, path)
				if ret:
					break
			if not ret:
				return False
		return True

	def __repr__(self):
		return "(subset of [%s])" % ', '.join([str(x) for x in self._templates])

	def toMessage(self):
		return ('(subset)', self._templates)

	def value(self):
		return self._templates


class set_(ConditionTemplate):
	"""
	Contains the elements from the template, exactly one time each, in any order.
	"""
	def __init__(self, *templates):
		self._templates = list(templates)

	def match(self, message, path=''):
		if not isinstance(message, list):
			return False

		matchedElementIndexes = []
		for t in self._templates:
			satisfied = False
			for i in range(len(message)):
				if i not in matchedElementIndexes:
					(ret, _, _) = templateMatch(message[i], t, path)
					if ret:
						matchedElementIndexes.append(i)
						satisfied = True
						break
			if not satisfied:
				return False

		satisfiedElementIndexes = []
		for e in message:
			matched = False
			for i in range(len(self._templates)):
				if i not in satisfiedElementIndexes:
					(ret, _, _) = templateMatch(e, self._templates[i], path)
					if ret:
						satisfiedElementIndexes.append(i)
						matched = True
						break
			if not matched:
				return False

		return True

	def __repr__(self):
		return "(set of [%s])" % ', '.join([str(x) for x in self._templates])

	def toMessage(self):
		return ('(set)', self._templates)

	def value(self):
		return self._templates


class contains(ConditionTemplate):
	"""
	Dict/list/string content check.
	"""
	def __init__(self, template):
		self._template = template

	def match(self, message, path=''):
		if isinstance(message, str) and isinstance(self._template, str):
			return self._template in message
		if not isinstance(message, list):
			return False
		for element in message:
			(m, _, _) = templateMatch(element, self._template, path)
			if m:
				return True
		return False

	def toMessage(self):
		return ('(contains)', self._template)

	def __str__(self):
		return "(contains %s)" % str(self._template)


class in_(ConditionTemplate):
	"""
	'included in' a set/list of other templates.
	"""
	def __init__(self, *template):
		self._template = template

	def match(self, message, path=''):
		for element in self._template:
			(m, _, _) = templateMatch(message, element, path)
			if m:
				return True
		return False

	def __repr__(self):
		return "(in %s)" % str(self._template)


class complement(ConditionTemplate):
	"""
	'not included in a list'.
	Equivalent to not_(in_)
	"""
	def __init__(self, *templates):
		self._templates = templates

	def match(self, message, path=''):
		for element in self._templates:
			(m, _, _) = templateMatch(message, element, path)
			if m:
				return False
		return True

	def __repr__(self):
		return "(complements %s)" % str(self._templates)


class and_(ConditionTemplate):
	"""
	And condition operator.
	"""
	def __init__(self, templateA, templateB):
		self._templateA = templateA
		self._templateB = templateB

	def match(self, message, path=''):
		(m, _, _) = templateMatch(message, self._templateA, path)
		if m:
			return templateMatch(message, self._templateB, path)[0]
		return False

	def __repr__(self):
		return "(%s and %s)" % (str(self._templateA), str(self._templateB))


class or_(ConditionTemplate):
	"""
	Or condition operator.
	"""
	def __init__(self, templateA, templateB):
		self._templateA = templateA
		self._templateB = templateB

	def match(self, message, path=''):
		(m, _, _) = templateMatch(message, self._templateA, path)
		if not m:
			return templateMatch(message, self._templateB, path)[0]
		else:
			return True

	def __repr__(self):
		return "(%s or %s)" % (str(self._templateA), str(self._templateB))


################################################################################
# Extractor
################################################################################

class extract(ConditionTemplate):
	"""
	Partial value extractor.
	Use value(name) to retrieve the associated value if matched.
	"""
	def __init__(self, template, value):
		self._template = template
		self._name = value

	def match(self, message, path):
		(matched, decodedMessage, _) = templateMatch(message, self._template, path)
		if matched:
			_setValue(self._name, decodedMessage)
			return True
		else:
			return False

	def __repr__(self):
		return "%s -> %s" % (str(self._template), self._name)

	def value(self):
		if hasattr(self._template, "value"):
			return self._template.value()
		else:
			return self._template


################################################################################
# "Global" Variables Management
################################################################################

_SessionVariables = {}
_AtsVariables = {}

# Contains a list of dict (testcase_id, verdict) to get an ATS-level summary
_AtsResults = []

# Enable to stop the ATS automatically as soon as a testcase is not passed
_StopOnTestCaseFailure = False

_VariableMutex = threading.RLock()

def get_variable(name, default_value=None):
	ret = default_value
	_VariableMutex.acquire()
	if name.startswith('PX_'):
		ret = _SessionVariables.get(name, default_value)
	elif name.startswith('P_'):
		ret = _AtsVariables.get(name, default_value)
	_VariableMutex.release()
	return ret

def set_variable(name, value):
	_VariableMutex.acquire()
	if name.startswith('PX_'):
		_SessionVariables[name] = value
	elif name.startswith('P_'):
		_AtsVariables[name] = value
	_VariableMutex.release()

def _get_all_session_variables():
	return _SessionVariables

def stop_ats_on_testcase_failure(stop=True):
	global _StopOnTestCaseFailure
	_StopOnTestCaseFailure = stop


################################################################################
# codec management: 'with' support
################################################################################

def _encodeTemplate(template):
	"""
	Valuates a template:
	- calls encoders,
	- valuates matching mechanisms, if possible
	- if it's a function, call it (0-arity)
	"""
	if callable(template):
		template = template()

	if isinstance(template, CodecTemplate):
		return template.encode()

	if isinstance(template, list):
		ret = []
		for e in template:
			ret.append(_encodeTemplate(e))
		return ret

	if isinstance(template, dict):
		ret = {}
		for k, v in template.items():
			ret[k] = _encodeTemplate(v)
		return ret

	if isinstance(template, tuple):
		return (template[0], _encodeTemplate(template[1]))

	try:
		return template.value()
	except Exception:
		pass
	return template


def _expandTemplate(template):
	"""
	Expands a template to its Testerman structure,
	evaluating inner functions and skipping encoding/decoding.
	"""
	if callable(template):
		template = template()

	if isinstance(template, CodecTemplate):
		return template.getTemplate()

	if isinstance(template, list):
		ret = []
		for e in template:
			ret.append(_expandTemplate(e))
		return ret

	if isinstance(template, dict):
		ret = {}
		for k, v in template.items():
			ret[k] = _expandTemplate(v)
		return ret

	if isinstance(template, tuple):
		return (template[0], _expandTemplate(template[1]))

	return template


class CodecTemplate:
	"""
	This is a proxy template class.
	"""
	def __init__(self, codec, template):
		self._codec = codec
		self._template = template

	def encode(self):
		if callable(self._codec):
			return self._codec(self._template)
		else:
			try:
				(encodedMessage, summary) = TestermanCD.encode(self._codec, _encodeTemplate(self._template))
			except Exception:
				raise TestermanException('Encoding error: could not encode message with codec %s:\n%s' % (self._codec, getBacktrace()))
			else:
				return encodedMessage

	def getTemplate(self):
		return _expandTemplate(self._template)

	def decode(self, encodedMessage):
		if callable(self._codec):
			return self._codec(encodedMessage)
		else:
			try:
				(decodedMessage, summary) = TestermanCD.decode(self._codec, encodedMessage)
			except TestermanCD.CodecNotFoundException:
				raise TestermanException('Decoding error: codec %s not found' % self._codec)
			except Exception:
				logInternal('Decoding error: could not decode message with codec %s:\n%s' % (self._codec, getBacktrace()))
				return encodedMessage
			if decodedMessage is None:
				logInternal('Decoding error: could not decode message with codec %s' % self._codec)
				return encodedMessage
			else:
				return decodedMessage


# The main alias - as defined in Testerman API 1.0
class with_(CodecTemplate):
	pass


################################################################################
# Template matching
################################################################################

def templateMatch(message, template, initialPath='template'):
	"""
	A simple wrapper over _templateMatch to catch possible internal exceptions.

	@rtype: (bool, object, string)
	@returns: (matched, decodedMessage, mismatchedPath)
	"""
	mismatchedPath = initialPath
	try:
		(ret, decodedMessage, mismatchedPath) = _templateMatch(message, template, initialPath)
	except Exception:
		logUser("Exception while trying to match a template:\n%s" % getBacktrace())
		return (False, message, mismatchedPath)
	return (ret, decodedMessage, mismatchedPath)


def match(message, template):
	"""
	TTCN-3 match function.
	"""
	ret, decodedMessage, mismatchedPath = templateMatch(message, template)
	if not ret:
		logTemplateMismatch(tc=getLocalContext().getTc(), port="", message=decodedMessage, template=_expandTemplate(template), encodedMessage=message, mismatchedPath=mismatchedPath)
	else:
		logTemplateMatch(tc=getLocalContext().getTc(), port="", message=decodedMessage, template=_expandTemplate(template), encodedMessage=message)
	return ret


def _templateMatch(message, template, path):
	"""
	Returns True if the message matches the template.
	Includes calls to decoders and comparators if present in template.

	@rtype: tuple (bool, object, string)
	@returns: (a, b, path) where a is the matching status (True/False),
	          b the decoded message,
	          path is the last attempted template path before a mismatch.
	"""
	# Support for dynamic templates
	if callable(template):
		template = template()

	# Match all
	if template is None:
		return (True, message, path)

	# CodecTemplate proxy template
	if isinstance(template, CodecTemplate):
		try:
			decodedMessage = template.decode(message)
		except Exception as e:
			logInternal("mismatch: unable to decode message part with codec %s: %s" % (template._codec, str(e) + getBacktrace()))
			return (False, message, path)
		logInternal("_templateMatch: message part %s decoded with codec %s: %s" % (path, template._codec, repr(decodedMessage)))
		return _templateMatch(decodedMessage, template._template, path)

	# Structured type: dict
	if isinstance(template, dict):
		if not isinstance(message, dict):
			logInternal("mismatch: %s: expected a dict << %s >>, got << %s >>" % (path, repr(template), repr(message)))
			return (False, message, path)
		decodedDict = {}
		result = True
		mismatchedPath = None
		for key, tmplt in template.items():
			if tmplt is None:
				continue
			if key in message:
				(ret, decodedField, p) = _templateMatch(message[key], tmplt, '%s.{%s}' % (path, str(key)))
				decodedDict[key] = decodedField
				if not ret:
					logInternal("mismatch: %s: mismatched dict entry %s" % (path, str(key)))
					result = False
					mismatchedPath = p
			elif isinstance(tmplt, (omit, any_or_none, ifpresent)) or (isinstance(tmplt, extract) and isinstance(tmplt._template, (omit, any_or_none, ifpresent))):
				logInternal("omit: %s: omitted value %s not found, or optional value not found. OK." % (path, repr(key)))
				continue
			else:
				logInternal("mismatch: %s: missing dict entry %s" % (path, repr(key)))
				result = False
				mismatchedPath = path
		for key, m in message.items():
			if key not in template:
				decodedDict[key] = m
		return (result, decodedDict, mismatchedPath)

	# Structured type: tuple (choice, value)
	if isinstance(template, tuple):
		if not isinstance(message, tuple):
			logInternal("mismatch: %s: expected a tuple << %s >>, got << %s >>" % (path, repr(template), repr(message)))
			return (False, message, path)
		if not message[0] == template[0]:
			logInternal("mismatch: %s: tuple choices differ (message: %s, template %s)" % (path, repr(message[0]), repr(template[0])))
			return (False, message, path)
		(ret, decoded, path) = _templateMatch(message[1], template[1], '%s.(%s)' % (path, str(message[0])))
		return (ret, (message[0], decoded), path)

	# Structured type: list
	if isinstance(template, list):
		if not isinstance(message, list):
			logInternal("mismatch: %s: expected a list" % path)
			return (False, message, path)
		(result, decodedList, path) = _templateMatch_list(message, template, path)
		return (result, decodedList, path)

	# conditions: proxied templates
	if isinstance(template, ConditionTemplate):
		return (template.match(message, path), message, path)

	# Simple types
	return (message == template, message, path)


def _is_any_or_none(template):
	"""
	Returns True if the template is a any_or_none behind a extract, codec template, etc.
	"""
	if isinstance(template, any_or_none):
		return True
	elif isinstance(template, extract):
		return _is_any_or_none(template._template)
	elif isinstance(template, CodecTemplate):
		return _is_any_or_none(template.getTemplate())
	else:
		return False


def _templateMatch_list(message, template, path):
	"""
	both message and template are lists.
	Semi-recursive implementation.
	"""
	logInternal("Trying to match %s with %s" % (repr(message), repr(template)))

	if not template:
		if not message:
			return (True, [], path)
		else:
			return (False, [], path)

	th, tt = (template[0], template[1:])

	if not message:
		if _is_any_or_none(th):
			logInternal("_templateMatch_list matched: [] against [*]")
			return (True, [], path)
		elif isinstance(th, ifpresent):
			ret, decoded, path = _templateMatch_list(message, tt, path)
			return (ret, decoded, path)
		else:
			return (False, [], path)

	mh, mt = (message[0], message[1:])

	if _is_any_or_none(th):
		if not tt:
			logInternal("_templateMatch_list matched: %s against %s ([*])" % (repr(message), repr(template)))
			return (True, message, path)
		matched = False
		decodedList = []
		trailingDecodedList = []
		i = 0
		mismatchedPath = path
		while not matched and message[i:]:
			(matched, trailingDecodedList, p) = _templateMatch_list(message[i:], tt, path)
			if not matched:
				mismatchedPath = p
				decodedList.append(message[i])
			i += 1
		logInternal("_templateMatch_list res %s: %s against %s ([*])" % (matched, repr(message), repr(template)))
		for e in trailingDecodedList:
			decodedList.append(e)
		return (matched, decodedList, mismatchedPath)
	else:
		decodedList = []
		result = True
		(ret, decodedAttemptedElement, mismatchedPath) = _templateMatch(mh, th, '%s.*' % path)

		if not ret and not isinstance(th, ifpresent):
			logInternal("_templateMatch_list mismatched on first element: %s against %s " % (repr(message), repr(template)))
			result = False
			decodedList.append(decodedAttemptedElement)
			decodedList += mt
		elif not ret:
			decodedList.append(decodedAttemptedElement)
			logInternal("_templateMatch_list mismatched on first optional element: %s against %s " % (repr(message), repr(template)))
			(ret, decoded, mismatchedPath) = _templateMatch_list(message, tt, path)
			result = ret
			decodedList += decoded
		else:
			decodedList.append(decodedAttemptedElement)
			logInternal("_templateMatch_list matched on first element: %s against %s " % (repr(message), repr(template)))
			(ret, decoded, mismatchedPath) = _templateMatch_list(mt, tt, path)
			result = ret
			decodedList += decoded

		return (result, decodedList, mismatchedPath)


################################################################################
# TRI interface - TE provided
################################################################################

def triEnqueueMsg(tsiPortId, sutAddress=None, componentId=None, message=None):
	"""
	TRI interface: TE provided.
	Enqueues a TRI-received message to the userland.

	@type  tsiPortId: string
	@param tsiPortId: the name of the test system interface port.
	@type  sutAddress: string
	@param sutAddress: the sutAddress the message comes from
	@type  componentId: string
	@param componentId: the name of the destination test component (not used)
	@type  message: any valid testerman message
	@param message: the received message to enqueue to userland
	"""
	tsiPort = None
	_TsiPortsLock.acquire()
	if tsiPortId in _TsiPorts:
		tsiPort = _TsiPorts[tsiPortId]
	_TsiPortsLock.release()

	if tsiPort:
		logInternal("triEnqueueMsg: received a message for tsiPort %s from %s. Enqueueing it." % (str(tsiPort), str(sutAddress)))
		tsiPort._enqueue(message, sutAddress)
	else:
		logInternal("triEnqueueMsg: received a message for unmapped tsiPortId %s. Not delivering to userland, discarding." % str(tsiPortId))


TestermanSA.registerTriEnqueueMsgFunction(triEnqueueMsg)


################################################################################
# ATS Cancellation management
################################################################################

_AtsCancelled = False

def _cancel():
	"""
	Called when receiving a SIGINT by the TE.
	Flags a global variable so that the test case stops once the current testcase
	is over.
	"""
	global _AtsCancelled
	_AtsCancelled = True

def _isAtsCancelled():
	"""
	Returns True if the ATS is cancelled.
	"""
	return _AtsCancelled


################################################################################
# action() management
################################################################################

def action(message, timeout=5.0):
	"""
	Prompts the user to perform an external action.

	@type  message: string
	@param message: a message describing the action.
	@type  timeout: float
	@param timeout: the timeout before assuming the action has been performed, in s.
	"""
	TestermanSA.triSUTactionInformal(message, timeout, tc=getLocalContext().getTc())

def _actionPerformedByUser():
	TestermanSA._actionPerformedByUser()


################################################################################
# default alternative
################################################################################

def activate(altstep):
	"""
	Activate an altstep (which is a list of alternatives).
	Returns a reference to the activated altstep so that it can be
	deactivated later.

	@type  altstep: a list of alternatives
	@param altstep: the default altstep to activate

	@rtype: object
	@returns: an internal representation of the altstep, suitable for use in deactivate()
	"""
	return getLocalContext().addDefaultAltstep(altstep)

def deactivate(id_):
	"""
	@type  id_: object
	@param id_: the internal representation of an activated altstep, as returned by activate()

	@rtype: bool
	@returns: True if deactivated, False otherwise (not activated before)
	"""
	return getLocalContext().removeDefaultAltstep(id_)


################################################################################
# all component / all timer / ...
################################################################################

class all_component:
	"""
	Defined as a static class.
	"""

	DONE = _BranchCondition(_getSystemQueue(), TestComponent._ALL_DONE_EVENT)
	KILLED = _BranchCondition(_getSystemQueue(), TestComponent._ALL_KILLED_EVENT)

	@staticmethod
	def stop():
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'all component.stop' can only be called from the MTC")
		for ptc in testcase._ptcs:
			ptc.stop()

	@staticmethod
	def kill():
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'all component.kill' can only be called from the MTC")
		for ptc in testcase._ptcs:
			ptc.kill()

	@classmethod
	def done(cls):
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'all component.done' can only be called from the MTC")
		alt([[cls.DONE]])

	@classmethod
	def killed(cls):
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'all component.killed' can only be called from the MTC")
		alt([[cls.KILLED]])

	@staticmethod
	def running():
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'all component.running' can only be called from the MTC")
		if not testcase._ptcs:
			return False
		for ptc in testcase._ptcs:
			if not ptc.running():
				return False
		return True

	@staticmethod
	def alive():
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'all component.alive' can only be called from the MTC")
		if not testcase._ptcs:
			return False
		for ptc in testcase._ptcs:
			if not ptc.alive():
				return False
		return True


################################################################################
# any component / ...
################################################################################

class any_component:
	"""
	Defined as a static class.
	"""

	DONE = _BranchCondition(_getSystemQueue(), TestComponent._ANY_DONE_EVENT)
	KILLED = _BranchCondition(_getSystemQueue(), TestComponent._ANY_KILLED_EVENT)

	@classmethod
	def done(cls):
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'any component.done' can only be called from the MTC")
		alt([[cls.DONE]])

	@classmethod
	def killed(cls):
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'any component.killed' can only be called from the MTC")
		alt([[cls.KILLED]])

	@staticmethod
	def running():
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'any component.running' can only be called from the MTC")
		for ptc in testcase._ptcs:
			if ptc.running():
				return True
		return False

	@staticmethod
	def alive():
		testcase = getLocalContext().getTestCase()
		if not testcase:
			raise TestermanTtcn3Exception("'any component.alive' can only be called from the MTC")
		for ptc in testcase._ptcs:
			if ptc.alive():
				return True
		return False


################################################################################
# Convenience functions: log level management
################################################################################

def enable_debug_logs():
	TestermanTCI.enableDebugLogs()

def disable_debug_logs():
	TestermanTCI.enableLogs()

def enable_log_levels(*levels):
	for level in levels:
		TestermanTCI.enableLogLevel(level)

def disable_log_levels(*levels):
	for level in levels:
		TestermanTCI.disableLogLevel(level)

def disable_logs():
	TestermanTCI.disableLogs()

def enable_logs():
	TestermanTCI.enableLogs()


################################################################################
# Convenience functions: TTCN-3 "extensions"
################################################################################

def wait(duration, name="wait"):
	timer = Timer(duration, name)
	timer.start()
	timer.timeout()


################################################################################
# Control part functions
################################################################################

def define_codec_alias(name, codec, **kwargs):
	TestermanCD.alias(name, codec, **kwargs)


################################################################################
# Additional init/finalization functions
################################################################################

def _finalize():
	if _CurrentTestAdapterConfiguration:
		_CurrentTestAdapterConfiguration._tac._uninstall()

def _initialize():
	random.seed()
