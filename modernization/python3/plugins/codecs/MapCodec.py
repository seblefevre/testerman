# -*- coding: utf-8 -*-
"""MAP codecs backed by the Python 3 BER runtime."""

try:
    from ._codec import CodecManager
    from .ber import BerCodec, MapAsn
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager
    from ber import BerCodec, MapAsn


class _MapCodec(BerCodec.BerCodec):
    summary = "MAP"

    def getSummary(self, message):
        return self.summary


class RoutingInfoForSM_ArgCodec(_MapCodec):
    PDU = MapAsn.RoutingInfoForSM_Arg
    summary = "RoutingInfoForSM-Arg"


class RoutingInfoForSM_ResCodec(_MapCodec):
    PDU = MapAsn.RoutingInfoForSM_Res
    summary = "RoutingInfoForSM-Res"


class MT_ForwardSM_ArgCodec(_MapCodec):
    PDU = MapAsn.MT_ForwardSM_Arg
    summary = "MT-ForwardSM-Arg"


class MT_ForwardSM_ResCodec(_MapCodec):
    PDU = MapAsn.MT_ForwardSM_Res
    summary = "MT-ForwardSM-Res"


class MO_ForwardSM_ArgCodec(_MapCodec):
    PDU = MapAsn.MO_ForwardSM_Arg
    summary = "MO-ForwardSM-Arg"


class MO_ForwardSM_ResCodec(_MapCodec):
    PDU = MapAsn.MO_ForwardSM_Res
    summary = "MO-ForwardSM-Res"


class MAP_DialoguePDUCodec(_MapCodec):
    PDU = MapAsn.MAP_DialoguePDU
    summary = "MAP-DialoguePDU"


CodecManager.registerCodecClass("map.RoutingInfoForSM-Arg", RoutingInfoForSM_ArgCodec)
CodecManager.registerCodecClass("map.RoutingInfoForSM-Res", RoutingInfoForSM_ResCodec)
CodecManager.registerCodecClass("map.MT-ForwardSM-Arg", MT_ForwardSM_ArgCodec)
CodecManager.registerCodecClass("map.MT-ForwardSM-Res", MT_ForwardSM_ResCodec)
CodecManager.registerCodecClass("map.MO-ForwardSM-Arg", MO_ForwardSM_ArgCodec)
CodecManager.registerCodecClass("map.MO-ForwardSM-Res", MO_ForwardSM_ResCodec)
CodecManager.registerCodecClass("map.MAP-DialoguePDU", MAP_DialoguePDUCodec)
