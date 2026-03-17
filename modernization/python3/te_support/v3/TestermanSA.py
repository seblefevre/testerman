# -*- coding: utf-8 -*-
##
# This file is part of Testerman, a test automation system.
# Copyright (c) 2008-2009 Sebastien Lefevre and other contributors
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
# Python 3 port of core/TestermanSA.py
# Testerman System Adapter implementation.
#
# Changes from original (Python 2):
# - TestermanAgentControllerClient (TACC) → inline _MockTACC class (safe no-ops)
# - TestermanMessages.Uri → inline Uri class (same regexp-based parser)
# - ProbeImplementationManager → inline stub (IProbeImplementationAdapter + empty registry)
# - has_key() → 'in' operator throughout
# - except X, e: → except X as e:
# - unicode() → str()
##

import TestermanTCI

import re
import threading
import uuid


################################################################################
# TRI constants
################################################################################

TR_Error = 0
TR_OK = 1


################################################################################
# Inline URI parser (replaces TestermanMessages.Uri)
################################################################################

_URI_REGEXP = re.compile(r'(?P<scheme>[a-z]+):((?P<user>[a-zA-Z0-9_\.\-]+)@)?(?P<domain>[a-zA-Z0-9_\./%-]+)')

class Uri:
	"""
	Testerman URI object.
	Encode/decode uris of the form: <scheme>:[<user>@]<domain>
	"""
	def __init__(self, uri):
		self.scheme = None
		self.user = None
		self.domain = None
		self._parse(uri)

	def _parse(self, uri):
		m = _URI_REGEXP.match(uri)
		if not m:
			raise Exception("Invalid URI format (%s)" % uri)
		self.scheme = m.group('scheme')
		self.domain = m.group('domain')
		self.user = m.group('user')  # may be None

	def getScheme(self):
		return self.scheme

	def getUser(self):
		return self.user

	def getDomain(self):
		return self.domain

	def setUser(self, user):
		self.user = user

	def __str__(self):
		if self.user:
			return '%s:%s@%s' % (self.scheme, self.user, self.domain)
		else:
			return '%s:%s' % (self.scheme, self.domain)


################################################################################
# Inline ProbeImplementationManager stub
################################################################################

class IProbeImplementationAdapter:
	"""
	Base adapter interface that a probe implementation must talk to.
	Provided here as a base class for ProbeAdapter.
	"""
	def getType(self): return None
	def getUri(self): return None
	def setProperty(self, name, value): pass
	def getProperty(self, name, defaultValue=None): return defaultValue
	def triEnqueueMsg(self, message, sutAddress=None): pass
	def getLogger(self): return None
	def logSentPayload(self, label, payload, sutAddress=None): pass
	def logReceivedPayload(self, label, payload, sutAddress=None): pass


class _ProbeImplementationManagerStub:
	"""
	Minimal stub for ProbeImplementationManager used by TestermanSA.
	The actual probe classes are registered here at runtime via registerProbeImplementationClass().
	"""
	def __init__(self):
		self._logger = None
		self._probeClasses = {}

	def setLogger(self, logger):
		self._logger = logger

	def getProbeImplementationClasses(self):
		return self._probeClasses

	def registerProbeImplementationClass(self, name, class_):
		self._probeClasses[name] = class_


ProbeImplementationManager = _ProbeImplementationManagerStub()


################################################################################
# Mock TACC (TestermanAgentControllerClient)
################################################################################

class _MockTACCInstance:
	"""
	Mock singleton for TACC operations.
	All methods are no-ops or return safe defaults.
	Remote probes are not supported in this TE-only mode.
	"""
	def lockProbe(self, uri):
		log("MockTACC: lockProbe(%s) - returning True (no real TACC)" % uri)
		return True

	def unlockProbe(self, uri):
		log("MockTACC: unlockProbe(%s)" % uri)

	def deployProbe(self, uri, type_):
		log("MockTACC: deployProbe(%s, %s) - returning False (no real TACC)" % (uri, type_))
		return False

	def undeployProbe(self, uri):
		log("MockTACC: undeployProbe(%s)" % uri)

	def getProbeInfo(self, uri):
		log("MockTACC: getProbeInfo(%s) - returning None (no real TACC)" % uri)
		return None

	def triExecuteTestCase(self, uri, properties):
		log("MockTACC: triExecuteTestCase(%s)" % uri)

	def triSAReset(self, uri):
		log("MockTACC: triSAReset(%s)" % uri)

	def triMap(self, uri):
		log("MockTACC: triMap(%s)" % uri)

	def triUnmap(self, uri):
		log("MockTACC: triUnmap(%s)" % uri)

	def triSend(self, uri, message, sutAddress):
		log("MockTACC: triSend(%s) - message dropped (no real TACC)" % uri)

	def setReceivedNotificationCallback(self, cb):
		pass

	def setLogNotificationCallback(self, cb):
		pass


class _MockTACC:
	_instance = None

	@classmethod
	def initialize(cls, name, serverAddress):
		log("MockTACC: initialize(%s, %s)" % (name, serverAddress))
		cls._instance = _MockTACCInstance()

	@classmethod
	def instance(cls):
		if cls._instance is None:
			cls._instance = _MockTACCInstance()
		return cls._instance

	@classmethod
	def finalize(cls):
		log("MockTACC: finalize()")
		cls._instance = None


TACC = _MockTACC


################################################################################
# The usual shortcuts
################################################################################

def log(msg):
	TestermanTCI.logInternal("SA: %s" % msg)

class TliLogger:
	def warning(self, txt): TestermanTCI.logInternal("SA: %s" % txt)
	def error(self, txt): TestermanTCI.logInternal("SA: %s" % txt)
	def debug(self, txt): TestermanTCI.logInternal("SA: %s" % txt)
	def critical(self, txt): TestermanTCI.logInternal("SA: %s" % txt)
	def info(self, txt): TestermanTCI.logInternal("SA: %s" % txt)


################################################################################
# The TRI interface - TE Provided
################################################################################

TE_triEnqueueMsg = None

def registerTriEnqueueMsgFunction(func):
	"""
	func must accept: triEnqueueMsg(tsiPortId, sutAddress=None, componentId=None, message=None)
	"""
	global TE_triEnqueueMsg
	TE_triEnqueueMsg = func


################################################################################
# Exceptions
################################################################################

class TestermanSAException(Exception): pass


################################################################################
# The TRI interface - SA Provided
################################################################################

# Probe instance, indexed by tsiPortId
ProbeBindings = {}

def triSAReset():
	"""
	Disconnects all existing connections to the SUT.
	Resets all probes in use (implicitly by the current testcase).
	"""
	for probe in ProbeBindings.values():
		try:
			probe.onTriSAReset()
		except Exception as e:
			log("triSAReset: error on probe %s during onTriSAReset(): %s" % (probe.getUri(), str(e)))
		if probe.isRemote():
			TACC.instance().unlockProbe(probe.getUri())
			unregisterWatchedProbe(probe)
	return TR_OK

def triExecuteTestCase(testCaseId, tsiPortList):
	"""
	Prepares all static connections to the SUT.
	"""
	for tsiPortId in tsiPortList:
		if tsiPortId in ProbeBindings:
			probe = ProbeBindings[tsiPortId]
			if probe.isRemote():
				locked = TACC.instance().lockProbe(probe.getUri())
				if not locked:
					raise TestermanSAException("Unable to reserve all probes for this test: %s is already in use" % (probe.getUri()))
				registerWatchedProbe(probe)
			try:
				probe.onTriExecuteTestCase()
			except Exception as e:
				log("triExecuteTestCase: error on probe %s onTriExecuteTestCase(): %s" % (probe.getUri(), str(e)))
		else:
			raise TestermanSAException("Missing binding for test system port '%s'. Please check your current Test Adapter Configuration." % tsiPortId)

	return TR_OK

def triSend(componentId, tsiPortId, sutAddress, message):
	"""
	Sends a message through the bound test adapter.
	"""
	if tsiPortId not in ProbeBindings:
		raise TestermanSAException("Internal error: trying to send a message through unbound test system port %s" % tsiPortId)

	probe = ProbeBindings[tsiPortId]
	try:
		probe.onTriSend(message, sutAddress)
	except Exception:
		raise TestermanSAException("Unable to send message through TSI port '%s': %s" % (tsiPortId, TestermanTCI.getBacktrace()))

	return TR_OK

TsiPortMappings = {}

def triMap(compPortId, tsiPortId):
	"""
	Associates a test component port to a test system interface port.
	"""
	currentMappingCount = TsiPortMappings.get(tsiPortId, 0)

	if not currentMappingCount:
		if tsiPortId not in ProbeBindings:
			raise TestermanSAException("triMap: test system interface port %s is not bound to any implementation." % tsiPortId)
		probe = ProbeBindings[tsiPortId]
		probe.onTriMap()

	TsiPortMappings[tsiPortId] = currentMappingCount + 1
	log("triMap: %s mapping OK, existing binding" % tsiPortId)
	return TR_OK

def triUnmap(compPortId, tsiPortId):
	"""
	Removes an association between a test component port and a tsi port.
	"""
	if tsiPortId not in TsiPortMappings:
		return TR_Error

	currentMappingCount = TsiPortMappings[tsiPortId] - 1

	if currentMappingCount == 0:
		del TsiPortMappings[tsiPortId]
		probe = ProbeBindings.get(tsiPortId)
		if probe:
			try:
				probe.onTriUnmap()
			except Exception:
				pass
		log("triUnmap: %s unmapping OK, no more other mapping" % tsiPortId)
	else:
		TsiPortMappings[tsiPortId] = currentMappingCount
		log("triUnmap: %s unmapping OK, remaining mapping: %d" % (tsiPortId, currentMappingCount))

	return TR_OK


################################################################################
# General functions
################################################################################

def initialize(tacsAddress):
	"""
	Initializes the AgentController proxy (client).
	"""
	ProbeImplementationManager.setLogger(TliLogger())
	TACC.initialize("TE", tacsAddress)
	TACC.instance().setReceivedNotificationCallback(onTriEnqueueMsgNotification)
	TACC.instance().setLogNotificationCallback(onLogNotification)

def finalize():
	log("finalizing...")
	TACC.finalize()
	log("Finalized.")


################################################################################
# Main Agent/Controller callback
################################################################################

WatchedProbes = {}

def registerWatchedProbe(probe):
	WatchedProbes[probe.getUri()] = probe

def unregisterWatchedProbe(probe):
	if probe.getUri() in WatchedProbes:
		del WatchedProbes[probe.getUri()]

def onLogNotification(probeUri, logClass, logInfo):
	probeUri = str(probeUri)
	try:
		if probeUri not in WatchedProbes:
			return

		if logClass == "system-sent":
			label = logInfo["label"]
			payload = logInfo["payload"]
			sutAddress = logInfo.get('sut-address', None)
			TestermanTCI.logSystemSent(tsiPort=probeUri, label=label, payload=payload, sutAddress=sutAddress)

		elif logClass == "system-received":
			label = logInfo["label"]
			payload = logInfo["payload"]
			sutAddress = logInfo.get('sut-address', None)
			TestermanTCI.logSystemReceived(tsiPort=probeUri, label=label, payload=payload, sutAddress=sutAddress)

	except Exception as e:
		log("Exception in onLogNotification: %s" % str(e))

def onTriEnqueueMsgNotification(probeUri, message, sutAddress):
	"""
	Called when receiving a TRI-ENQUEUE-MSG event from a probe.
	"""
	probeUri = str(probeUri)
	try:
		if probeUri in WatchedProbes:
			probeAdapter = WatchedProbes[probeUri]
			probeAdapter.triEnqueueMsg(message, sutAddress)

	except Exception as e:
		log("Exception in onTriEnqueueMsgNotification: %s" % str(e))


################################################################################
# Test Adapters configuration management (bindings)
################################################################################

class TestAdapterConfiguration(object):
	def __init__(self, name=None):
		self._name = name
		self._declaredBindings = {}

	def getTsiPortList(self):
		return list(self._declaredBindings.keys())

	def bindByUri(self, tsiPort, uri, type_, **kwargs):
		"""
		Simply *declares* a binding.
		The actual binding setup is deferred to _install().
		"""
		self._declareBinding(tsiPort, uri, type_, **kwargs)

	def bindByType(self, tsiPort, type_, **kwargs):
		"""
		Any location, "anonymous binding" - autodeploy? or select existing probe based on type_?
		"""
		pass

	def _declareBinding(self, tsiPort, uri, type_, **kwargs):
		if tsiPort in self._declaredBindings:
			raise TestermanSAException("Test system interface port %s is already bound to a Test Adapter." % tsiPort)
		log("Declaring binding: test adapter %s for tsiPort %s..." % (uri, tsiPort))
		transient = False
		u = Uri(uri)
		if u.getUser() and u.getUser() == '_':  # Wildcard for automatic, transient probe naming
			u.setUser("%s-%s" % (type_, str(uuid.uuid1())))
			transient = True
			uri = str(u)
		self._declaredBindings[tsiPort] = {'uri': uri, 'properties': kwargs, 'type': type_, 'transient': transient}

	def _install(self):
		"""
		Installs bindings for current testcase(s).
		Checks that probes are deployed but does not lock them (locked on triMap).
		"""
		for tsiPort, binding in self._declaredBindings.items():
			log("Installing binding: test adapter %s for tsiPort %s..." % (binding['uri'], tsiPort))
			probe = createProbe(binding['uri'], binding['type'], binding['transient'])

			for name, value in binding['properties'].items():
				log("Setting property %s to %s for test adapter %s..." % (name, str(value), probe.getUri()))
				probe.setProperty(name, value)
			# Declare the binding in the current TTCN-3 world
			bind(tsiPort, probe)

	def _uninstall(self):
		for tsiPort, binding in self._declaredBindings.items():
			log("Uninstalling binding: test adapter %s for tsiPort %s..." % (binding['uri'], tsiPort))
			unbind(tsiPort)


def bind(tsiPortId, probe):
	"""
	Associates a tsiPort to a test adapter implementation.
	"""
	if tsiPortId in ProbeBindings:
		raise TestermanSAException("This system port (%s) is already bound to another probe. Please check your binding declarations." % tsiPortId)
	ProbeBindings[tsiPortId] = probe
	probe.bind(tsiPortId)

def unbind(tsiPortId):
	if tsiPortId in ProbeBindings:
		probe = ProbeBindings[tsiPortId]
		probe.unbind()
		del ProbeBindings[tsiPortId]


################################################################################
# Probes (ie Test Adapters) management
################################################################################

class ProbeAdapter(IProbeImplementationAdapter):
	"""
	A Probe is a Test Adapter implementation that must be bound to a tsiPort
	prior to being accessed.
	"""
	def __init__(self):
		self._type = None
		self._remote = False
		self._uri = None
		self._tsiPortId = None
		self._properties = {}
		self._transient = False

	def bind(self, tsiPortId):
		self._tsiPortId = tsiPortId

	def setTransient(self, transient):
		self._transient = transient

	def unbind(self):
		pass

	def isRemote(self):
		return self._remote

	def attachToUri(self, uri, type_):
		self._type = type_
		self._uri = uri

	def getType(self):
		return self._type

	def getUri(self):
		return self._uri

	def setProperty(self, name, value):
		self._properties[name] = value

	def getProperty(self, name, defaultValue=None):
		return self._properties.get(name, defaultValue)

	def triEnqueueMsg(self, message, sutAddress=None):
		if TE_triEnqueueMsg:
			TE_triEnqueueMsg(tsiPortId=self._tsiPortId, sutAddress=sutAddress, componentId=None, message=message)

	def getLogger(self):
		return TliLogger()

	# To reimplement
	def onTriSend(self, message, sutAddress): pass
	def onTriMap(self): pass
	def onTriUnmap(self): pass
	def onTriExecuteTestCase(self): pass
	def onTriSAReset(self): pass


class LocalProbeAdapter(ProbeAdapter):
	"""
	Local Probe adapters: simply forward IProbe interface calls to the
	local implementation via binary interface.
	"""
	def __init__(self, probeImplementation):
		ProbeAdapter.__init__(self)
		self.__probeImplementation = probeImplementation
		self.__probeImplementation._setAdapter(self)

	def onTriSend(self, message, sutAddress):
		self.__probeImplementation.onTriSend(message, sutAddress)

	def onTriMap(self):
		self.__probeImplementation.onTriMap()

	def onTriUnmap(self):
		self.__probeImplementation.onTriUnmap()

	def onTriExecuteTestCase(self):
		self.__probeImplementation.onTriExecuteTestCase()

	def onTriSAReset(self):
		self.__probeImplementation.onTriSAReset()

	def logSentPayload(self, label, payload, sutAddress=None):
		TestermanTCI.logSystemSent(tsiPort=self.getUri(), label=label, payload=payload, sutAddress=sutAddress)

	def logReceivedPayload(self, label, payload, sutAddress=None):
		TestermanTCI.logSystemReceived(tsiPort=self.getUri(), label=label, payload=payload, sutAddress=sutAddress)


class RemoteStubAdapter(LocalProbeAdapter):
	"""
	To use for remote stub/interceptors.
	Binary interfacing towards the IProbe,
	but flagged as being remote (requiring locking/unlocking).
	"""
	def __init__(self, probeImplementation):
		LocalProbeAdapter.__init__(self, probeImplementation)
		self._remote = True

	def attachToUri(self, uri, type_):
		info = TACC.instance().getProbeInfo(uri)
		if info:
			if type_ and info['type'] != type_:
				raise TestermanSAException("Unable to use probe %s as %s: deployed type is %s" % (uri, type_, info['type']))
			self._uri = uri
			self._type = type_
		elif type_:
			ret = TACC.instance().deployProbe(uri, type_)
			if not ret:
				raise TestermanSAException("Unable to autodeploy %s as %s." % (uri, self._type))
			self._uri = uri
			self._type = type_
		else:
			raise TestermanSAException("Unable to use probe %s: not deployed, no type given." % uri)

	def unbind(self):
		if self._transient:
			TACC.instance().undeployProbe(self._uri)


class RemoteProbeAdapter(ProbeAdapter):
	"""
	Remote Probe Adapter, forwards IProbe interface calls to
	the remote implementation via the TACS.
	"""
	def __init__(self):
		ProbeAdapter.__init__(self)
		self._remote = True

	def attachToUri(self, uri, type_):
		info = TACC.instance().getProbeInfo(uri)
		if info:
			if type_ and info['type'] != type_:
				raise TestermanSAException("Unable to use probe %s as %s: deployed type is %s" % (uri, type_, info['type']))
			self._uri = uri
			self._type = type_
		elif type_:
			ret = TACC.instance().deployProbe(uri, type_)
			if not ret:
				raise TestermanSAException("Unable to autodeploy %s as %s." % (uri, self._type))
			self._uri = uri
			self._type = type_
		else:
			raise TestermanSAException("Unable to use probe %s: not deployed, no type given." % uri)

	def unbind(self):
		if self._transient:
			TACC.instance().undeployProbe(self._uri)

	def onTriExecuteTestCase(self):
		TACC.instance().triExecuteTestCase(self.getUri(), self._properties)

	def onTriSAReset(self):
		TACC.instance().triSAReset(self.getUri())

	def onTriMap(self):
		TACC.instance().triMap(self.getUri())

	def onTriUnmap(self):
		TACC.instance().triUnmap(self.getUri())

	def onTriSend(self, message, sutAddress):
		TACC.instance().triSend(self.getUri(), message, sutAddress)


################################################################################
# Probe as plugins management
################################################################################

def createProbe(uri, type_, transient=False):
	"""
	Instantiates a new Test Adapter (i.e. a Probe instance) from type_, uri.

	If the uri has a user part (name@agent), we look for a remote probe.
	Otherwise, we look for a local implementation.

	@type  uri: string
	@param uri: a valid probe uri (probe:name or probe:name@agent)
	@type  type_: string
	@param type_: the test adapter implementation type.
	@type  transient: bool
	@param transient: if True, auto-undeploy on unbind.

	@rtype: ProbeAdapter
	@returns: a new probe adapter instance.
	"""
	u = Uri(uri)
	adapter = None
	if u.getUser():
		# The probe is remote.
		adapter = RemoteProbeAdapter()
	else:
		# We're looking for a local probe only.
		probeClasses = ProbeImplementationManager.getProbeImplementationClasses()
		if type_ in probeClasses:
			probeImplementation = probeClasses[type_]()
			adapter = LocalProbeAdapter(probeImplementation)

	if adapter:
		adapter.attachToUri(uri, type_)
		adapter.setTransient(transient)
		return adapter
	else:
		raise TestermanSAException("No registered factory for test adapter/probe type %s" % type_)


################################################################################
# action() management
################################################################################

_ActionLock = threading.RLock()
_ActionEvent = threading.Event()

def triSUTactionInformal(message, timeout, tc):
	_ActionLock.acquire()
	_ActionEvent.clear()
	TestermanTCI.logActionRequested(message, timeout, tc)
	_ActionEvent.wait(timeout)
	TestermanTCI.logActionCleared(reason="n/a", tc=tc)
	_ActionLock.release()

def _actionPerformedByUser():
	_ActionEvent.set()
