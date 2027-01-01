# -*- coding: utf-8 -*-
"""TCAP and dialogue PDU codecs backed by the Python 3 BER runtime."""

try:
    from ._codec import CodecManager
    from .ber import BerCodec, TcapAsn, TcapDialoguePdusAsn
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager
    from ber import BerCodec, TcapAsn, TcapDialoguePdusAsn


class TcapCodec(BerCodec.BerCodec):
    PDU = TcapAsn.TCMessage

    def getSummary(self, message):
        try:
            return "TCAP %s" % message[0]
        except Exception:
            return super().getSummary(message)


class DialoguePDUCodec(BerCodec.BerCodec):
    PDU = TcapDialoguePdusAsn.DialoguePDU

    def getSummary(self, message):
        return "DialoguePDU"


CodecManager.registerCodecClass("tcap", TcapCodec)
CodecManager.registerCodecClass("tcap.DialoguePDU", DialoguePDUCodec)
