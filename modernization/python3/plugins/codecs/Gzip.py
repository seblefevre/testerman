# -*- coding: utf-8 -*-
"""ZLIB/GZIP codec ported to Python 3."""

import zlib

try:
    from ._codec import CodecManager, as_bytes
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_bytes


class GZipCodec(CodecManager.Codec):
    """Compress and decompress binary payloads with zlib."""

    def encode(self, template):
        return zlib.compress(as_bytes(template)), "GZIP data"

    def decode(self, data):
        return zlib.decompress(as_bytes(data)), None


CodecManager.registerCodecClass("gzip", GZipCodec)
