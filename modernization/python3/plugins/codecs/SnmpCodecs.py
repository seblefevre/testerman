# -*- coding: utf-8 -*-
"""SNMP v1 and v2c codecs backed by the Python 3 BER runtime."""

try:
    from ._codec import CodecManager
    from .ber import BerCodec, Snmpv1Asn, Snmpv2cAsn
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager
    from ber import BerCodec, Snmpv1Asn, Snmpv2cAsn


class Snmpv1Codec(BerCodec.BerCodec):
    PDU = Snmpv1Asn.Message

    def getSummary(self, message):
        try:
            return "SNMP v1 %s" % message["data"][0]
        except Exception:
            return super().getSummary(message)


class Snmpv2cCodec(BerCodec.BerCodec):
    PDU = Snmpv2cAsn.Message

    def getSummary(self, message):
        try:
            return "SNMP v2c %s" % message["data"][0]
        except Exception:
            return super().getSummary(message)


CodecManager.registerCodecClass("snmp.v1", Snmpv1Codec)
CodecManager.registerCodecClass("snmp.v2c", Snmpv2cCodec)
