# -*- coding: utf-8 -*-
"""CodecManager adapter for Python 3 BER/ASN.1 syntax nodes."""

try:
    from .._codec import CodecManager, as_bytes
    from . import Yapasn1 as asn1
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_bytes
    import Yapasn1 as asn1


class BerCodec(CodecManager.Codec):
    """Encode and decode a generated ASN.1 PDU through CodecManager."""

    PDU = None

    def encode(self, template):
        return asn1.encode(self.PDU, template), self.getSummary(template)

    def decode(self, data):
        decoded = asn1.decode(self.PDU, as_bytes(data))
        return decoded, self.getSummary(decoded)

    def getSummary(self, message):
        return str(self.PDU.__class__)
