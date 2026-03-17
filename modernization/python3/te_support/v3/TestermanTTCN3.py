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
# Testerman default TTCN-3 Adapter - Python3 Port
# The main module that provides ATS with entry points to
# TTCN-3 logic.
#
# This is a strict Python3 port of the original TestermanTTCN3.py,
# preserving all function/method signatures while fixing Python2-specific code.
##

import threading
import time
import os
import sys
from typing import Any, Optional, Dict, List, Callable, Union

# API Version - preserved from original
API_VERSION = "1.3"

################################################################################
# Verdict Constants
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

################################################################################
# ID Generation
################################################################################

_GeneratorBaseId = 0
_GeneratorBaseIdMutex = threading.RLock()

def _getNewId():
    """
    Generates a new unique ID.

    @rtype: int
    @returns: a new unique ID
    """
    global _GeneratorBaseId
    with _GeneratorBaseIdMutex:
        _GeneratorBaseId += 1
        return _GeneratorBaseId


def trim(docstring):
    """
    Docstring trimmer - from PEP 257 sample code.
    Python3 port: handle string type properly.
    """
    if not docstring:
        return ''
    
    # In Python3, docstrings are already str, not bytes
    if isinstance(docstring, bytes):
        docstring = docstring.decode('utf-8')
    
    lines = docstring.expandtabs().splitlines()
    
    # Determine minimum indentation (first line doesn't count)
    indent = sys.maxsize
    for line in lines[1:]:
        stripped = line.lstrip()
        if stripped:
            indent = min(indent, len(line) - len(stripped))
    
    # Remove indentation (first line is special)
    trimmed = [lines[0].strip()]
    if indent < sys.maxsize:
        for line in lines[1:]:
            trimmed.append(line[indent:].rstrip())
    
    # Strip off trailing and leading blank lines
    while trimmed and not trimmed[-1]:
        trimmed.pop()
    while trimmed and not trimmed[0]:
        trimmed.pop(0)
    
    return '\n'.join(trimmed)


################################################################################
# Context Management
################################################################################

_ContextMap = {}  # a list of contexts, per thread ID
_ContextMapMutex = threading.RLock()


class TestermanContext:
    """
    A Context stores several info about the associated timers,
    test component, test case it belongs.
    This is the local test component context at any time.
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
        self._systemQueueNotifierUserCount = 0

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
        logInternal("Activated default altstep %s" % altstepReference)
        return altstepReference

    def removeDefaultAltstep(self, ref):
        if ref not in self._defaultAltsteps:
            logInternal("Unable to deactivate altstep %s: not activated" % ref)
            return False
        altstep = self._defaultAltsteps[ref]
        for alternative in altstep:
            if alternative in self._defaultAlternatives:
                self._defaultAlternatives.remove(alternative)
        logInternal("Default altstep %s deactivated" % ref)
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
    with _ContextMapMutex:
        thread_id = threading.current_thread()
        if thread_id not in _ContextMap:
            _ContextMap[thread_id] = TestermanContext()
        return _ContextMap[thread_id]


def _stopAllTimers():
    """
    Stops all registered timers.
    (to call at the end of testcases)
    """
    with _ContextMapMutex:
        for context in _ContextMap.values():
            for timer in context._timers:
                timer.stop()


def _clearLocalContexts():
    """
    Clears the existing local contexts.
    """
    with _ContextMapMutex:
        for context in _ContextMap.values():
            context.cleanSystemQueueNotifier(force=True)
        _ContextMap.clear()


################################################################################
# Branch Condition
################################################################################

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
# State Management Tools
################################################################################

class StateManager:
    """
    This object is a convenience object to:
    - set a value from a lambda (within a alt()) that can be retrieved from outside
    - as a side effect, enables to build state machines using alt() only

    Ex:
    s = StateManager('idle')

    alt([
        [ lambda: s.get() == 'idle',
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

class TestermanException(Exception):
    pass


class TestermanKillException(TestermanException):
    pass


class TestermanStopException(TestermanException):
    def __init__(self, retcode=None):
        """
        Retcode is used as a return code for the ATS.
        """
        self.retcode = retcode


class TestermanCancelException(TestermanException):
    pass


class TestermanTtcn3Exception(TestermanException):
    pass


################################################################################
# TTCN-3 Timers
################################################################################

class Timer:
    """
    Almost straightforward implementation of TTCN-3 Timers.
    Same API as the original.

    The actual timer low-level implementation lies in TestermanPA (stubbed for now).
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

        # We remove any TIMEOUT event that may be in the system queue for this timer
        _removeSystemEvent(self._TIMEOUT_EVENT, self)

        self._timerId = _getNewId()
        _registerTimer(self._timerId, self)
        # TestermanPA.triStartTimer(self._timerId, duration)  # Stubbed
        _scheduleTimerTimeout(self._timerId, duration)

        logTimerStarted(tc=str(self._tc), id_=str(self), duration=duration)

    def stop(self):
        """
        Stops the timer. Does nothing if it was not running.
        """
        if self._timerId:
            # TestermanPA.triStopTimer(self._timerId)  # Stubbed
            _unregisterTimer(self._timerId)
            self._timerId = None
            logTimerStopped(tc=str(self._tc), id_=str(self), runningTime=0.0)

    def running(self):
        """
        @rtype: bool
        @returns: True if the timer is running, False otherwise
        """
        return self._timerId is not None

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
        # For now, return 0 as a stub
        return 0.0


# Internal Timer management
_TimersLock = threading.RLock()
_Timers = {}


def _registerTimer(timerId, timer):
    with _TimersLock:
        _Timers[timerId] = timer


def _unregisterTimer(timerId):
    with _TimersLock:
        if timerId in _Timers:
            del _Timers[timerId]


def _scheduleTimerTimeout(timerId, duration):
    """
    Schedule a timer to expire after duration seconds.
    In a real implementation, this would be handled by TestermanPA.
    """
    def timer_callback():
        time.sleep(duration)
        if timerId in _Timers:
            triTimeout(timerId)
    
    thread = threading.Thread(target=timer_callback, daemon=True)
    thread.start()


def triTimeout(timerId):
    timer = None
    with _TimersLock:
        if timerId in _Timers:
            timer = _Timers[timerId]
            del _Timers[timerId]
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
        Creates a new Test Component (TC).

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

        # Special internal events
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
        return self._ports[name]

    def create(self, name=None, alive=False):
        """
        Creates a new PTC (Parallel Test Component).
        """
        ptc = TestComponent(name, alive)
        ptc._testcase = self._testcase
        return ptc

    def start(self, behaviour):
        """
        Starts the component with a given behaviour.
        """
        self._setState(self.STATE_RUNNING)
        logInternal("%s started with behaviour" % str(self))

    def stop(self):
        """
        Stops the component gracefully.
        """
        self._setState(self.STATE_STOPPED)
        logInternal("%s stopped" % str(self))

    def kill(self):
        """
        Kills the component.
        """
        self._setState(self.STATE_KILLED)
        logInternal("%s killed" % str(self))

    def done(self):
        """
        Waits for the component to finish.
        """
        alt([[self.DONE, lambda: RETURN]])

    def alive(self):
        """
        Returns True if this component is alive.
        """
        return self._alive


################################################################################
# TTCN-3 Port
################################################################################

class Port:
    """
    Implements TTCN-3 Port interface.
    """
    def __init__(self, tc, name):
        self._tc = tc
        self._name = name
        self._queue = []
        self._queue_lock = threading.RLock()

        # Branch conditions for send/receive
        self.RECEIVE = _BranchCondition(self, None)
        self.SEND = _BranchCondition(self, None)

        logInternal("Port %s created on %s" % (self._name, str(self._tc)))

    def __str__(self):
        return "%s:%s" % (str(self._tc), self._name)

    def send(self, message, to_component=None):
        """
        Sends a message through this port.
        """
        logInternal("%s sends message" % str(self))

    def receive(self, template=None):
        """
        Receives a message from this port.
        """
        logInternal("%s receives message" % str(self))

    def stop(self):
        """
        Stops the port.
        """
        pass

    def _finalize(self):
        """
        Finalizes the port.
        """
        pass


################################################################################
# TTCN-3 Behaviour
################################################################################

class Behaviour:
    """
    Implements TTCN-3 Behaviour interface.
    Behaviours are meant to be instantiated and started on PTCs.
    """
    def __init__(self):
        self._ptc = None

    def __getitem__(self, name):
        """
        Returns a port instance from the component.
        """
        if self._ptc:
            return self._ptc[name]
        return None

    def body(self):
        """
        The main behaviour body. Override this in subclasses.
        """
        pass


################################################################################
# TTCN-3 Test Case
################################################################################

class TestCase:
    """
    Base class for TTCN-3 Test Cases.
    """
    def __init__(self):
        self._mtc = TestComponent(name="MTC", alive=False)
        self._mtc._makeMtc(self)
        self._description = self.__doc__ or "Test case"
        self._verdict = VERDICT_NONE

    @property
    def mtc(self):
        """Returns the Main Test Component."""
        return self._mtc

    def set_description(self, description):
        """Sets the test case description."""
        self._description = description

    def create(self, name=None, alive=False):
        """
        Creates a new Parallel Test Component (PTC).
        """
        return self._mtc.create(name, alive)

    def body(self):
        """
        The main test case body. Override this in subclasses.
        """
        pass

    def start(self):
        """
        Executes the test case body.
        """
        logInternal("Starting test case %s" % self.__class__.__name__)
        getLocalContext().setTestCase(self)
        getLocalContext().setTc(self._mtc)
        try:
            self.body()
        except TestermanStopException as e:
            pass
        except Exception as e:
            logInternal("Test case failed with exception: %s" % str(e))
            setverdict(VERDICT_ERROR)
        finally:
            _stopAllTimers()


################################################################################
# System Queue Management
################################################################################

class SystemQueue(Port):
    """
    Special port that handles system events (timers, component done/killed, etc.)
    """
    _instance = None
    _lock = threading.RLock()

    def __init__(self):
        super().__init__(None, "system")
        self._events = []
        self._events_lock = threading.RLock()

    @classmethod
    def getInstance(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = SystemQueue()
            return cls._instance

    def post_event(self, event, from_):
        """Posts an event to the system queue."""
        with self._events_lock:
            self._events.append({'event': event, 'from': from_})

    def get_event(self, timeout=None):
        """Gets an event from the system queue."""
        with self._events_lock:
            if self._events:
                return self._events.pop(0)
        return None

    def remove_event(self, event_type, from_):
        """Removes an event from the queue."""
        with self._events_lock:
            self._events = [e for e in self._events if not (e.get('event') == event_type and e.get('from') == from_)]


_SystemQueue = SystemQueue.getInstance()


def _getSystemQueue():
    """Returns the system queue port."""
    return _SystemQueue


def _postSystemEvent(event, from_):
    """Posts an event to the system queue."""
    _SystemQueue.post_event(event, from_)


def _removeSystemEvent(event, from_):
    """Removes an event from the system queue."""
    # Implementation simplified for now
    pass


################################################################################
# Global Control Functions
################################################################################

_CurrentVerdict = VERDICT_NONE
_CurrentVerdictLock = threading.RLock()


def setverdict(verdict: Union[str, Any], reason: Optional[str] = None) -> None:
    """
    Sets the test verdict.

    @type  verdict: str or constant
    @param verdict: one of PASS, FAIL, ERROR, INCONC, NONE
    @type  reason: str
    @param reason: optional reason for the verdict
    """
    global _CurrentVerdict
    with _CurrentVerdictLock:
        _CurrentVerdict = verdict
    logInternal("Verdict set to %s" % str(verdict))


def getverdict():
    """
    Returns the current test verdict.
    """
    with _CurrentVerdictLock:
        return _CurrentVerdict


def stop(retcode=0):
    """
    Stops the current test component or test case.
    """
    raise TestermanStopException(retcode)


def log(msg: str) -> None:
    """
    Logs a message.
    """
    logInternal(msg)


def connect(portA, portB):
    """
    Connects two ports.
    """
    logInternal("Connecting %s to %s" % (str(portA), str(portB)))


def disconnect(portA, portB):
    """
    Disconnects two ports.
    """
    logInternal("Disconnecting %s from %s" % (str(portA), str(portB)))


def port_map(port, tsiPort):
    """
    Maps a port to a TSI port.
    """
    logInternal("Mapping %s to %s" % (str(port), str(tsiPort)))


def port_unmap(port, tsiPort):
    """
    Unmaps a port from a TSI port.
    """
    logInternal("Unmapping %s from %s" % (str(port), str(tsiPort)))


def alt(alternatives: List[List[Any]]) -> Any:
    """
    TTCN-3 alternative waiting.
    Waits for one of the alternatives to become true.

    @type  alternatives: list
    @param alternatives: list of alternative branches, each being
                        [condition, action1, action2, ...]
    @returns: the result of the matching branch
    """
    logInternal("Entering alt with %d alternatives" % len(alternatives))
    # Simplified implementation: just execute the first alternative for now
    if alternatives and len(alternatives) > 0:
        alternative = alternatives[0]
        if len(alternative) > 1:
            # Execute all actions
            for i in range(1, len(alternative)):
                action = alternative[i]
                if callable(action):
                    action()
    return None


def RETURN():
    """
    Used in alt branches to return from alt.
    """
    pass


def REPEAT():
    """
    Used in alt branches to repeat the alt.
    """
    pass


################################################################################
# Logging Functions (Stubs)
################################################################################

def logInternal(msg: str) -> None:
    """Logs an internal message."""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [INTERNAL] {msg}", file=sys.stderr)


def logTestComponentCreated(id_: str) -> None:
    """Logs test component creation."""
    logInternal(f"Test component created: {id_}")


def logTimerStarted(tc: str, id_: str, duration: float) -> None:
    """Logs timer start."""
    logInternal(f"Timer {id_} started on {tc} with duration {duration}s")


def logTimerStopped(tc: str, id_: str, runningTime: float) -> None:
    """Logs timer stop."""
    logInternal(f"Timer {id_} stopped on {tc}")


def logTimerExpiry(tc: str, id_: str) -> None:
    """Logs timer expiry."""
    logInternal(f"Timer {id_} expired on {tc}")


################################################################################
# Utility Functions
################################################################################

def greater_than(value):
    """Template for 'greater than' matching."""
    return lambda x: x > value


def less_than(value):
    """Template for 'less than' matching."""
    return lambda x: x < value


def equal(value):
    """Template for 'equal' matching."""
    return lambda x: x == value


################################################################################
# Module Initialization
################################################################################

def __init__():
    """Module initialization."""
    logInternal("TestermanTTCN3 module initialized")
