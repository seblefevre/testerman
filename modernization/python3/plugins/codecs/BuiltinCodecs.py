# -*- coding: utf-8 -*-
"""Built-in sample codecs bundled with every Python 3 Test Executable.

The legacy ``plugins/codecs/Samples.py`` module registered these codecs when
it was imported. The Python 3 TE bundles this module in ``plugins/codecs`` so
the same ATS templates work without requiring a repository-level plugin path.
"""

import base64
import json
import pickle

try:
    # Generated TEs provide CodecManager beside the entry point.
    import CodecManager
except ModuleNotFoundError as exc:
    if exc.name != "CodecManager":
        raise
    # Installed agents can reuse the same plugin package.
    from te_profiles.python3 import CodecManager


class PickleCodec(CodecManager.Codec):
    """Serialize Testerman values using Python's pickle format."""

    def encode(self, template):
        return pickle.dumps(template), "pickle data"

    def decode(self, data):
        return pickle.loads(data), None


class Base64Codec(CodecManager.Codec):
    """Encode text as UTF-8 and preserve arbitrary binary payloads.

    Python 2 used one ``str`` type for both text and bytes.  Keep the input
    type on encoding so decoding can restore text templates as ``str`` while
    binary messages remain ``bytes``.
    """

    def encode(self, template):
        if isinstance(template, str):
            encoded = base64.b64encode(template.encode("utf-8")).decode("ascii")
        elif isinstance(template, (bytes, bytearray, memoryview)):
            encoded = base64.b64encode(bytes(template))
        else:
            raise TypeError("base64 codec expects str or bytes")
        return encoded, "base64 data"

    def decode(self, data):
        if isinstance(data, str):
            decoded = base64.b64decode(data.encode("ascii"))
            try:
                return decoded.decode("utf-8"), None
            except UnicodeDecodeError:
                # A text base64 value can still represent arbitrary bytes.
                return decoded, None
        if isinstance(data, (bytes, bytearray, memoryview)):
            return base64.b64decode(bytes(data)), None
        raise TypeError("base64 codec expects str or bytes")


class JsonCodec(CodecManager.Codec):
    """Serialize JSON-compatible Testerman values."""

    def encode(self, template):
        return json.dumps(template, ensure_ascii=False), "json data"

    def decode(self, data):
        if isinstance(data, bytes):
            data = data.decode("utf-8")
        return json.loads(data), None


CodecManager.registerCodecClass("pickle", PickleCodec)
CodecManager.registerCodecClass("base64", Base64Codec)
CodecManager.registerCodecClass("json", JsonCodec)
