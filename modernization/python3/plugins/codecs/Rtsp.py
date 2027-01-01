# -*- coding: utf-8 -*-
"""RTSP request and response codecs for Python 3."""

import re

try:
    from ._codec import CodecManager, as_text, text_value
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_text, text_value


HEADERLINE_REGEXP = re.compile(r"(?P<header>[a-zA-Z0-9_-]+)\s*:\s*(?P<value>.*)")
REQUESTLINE_REGEXP = re.compile(
    r"(?P<method>[a-zA-Z0-9_-]+)\s*(?P<uri>[^\s]*)\s*(?P<version>[a-zA-Z0-9_/\.-]+)"
)
STATUSLINE_REGEXP = re.compile(
    r"(?P<version>[a-zA-Z0-9_/\.-]+)\s*(?P<status>[0-9]+)\s*(?P<reason>.*)"
)


def _body_bytes(body):
    if body is None:
        return b""
    if isinstance(body, str):
        return body.encode("utf-8")
    if isinstance(body, (bytes, bytearray, memoryview)):
        return bytes(body)
    return str(body).encode("utf-8")


def _decode_message(data, request, lower_case=False):
    text = as_text(data)
    lines = text.split("\r\n")
    if not lines:
        raise ValueError("Empty RTSP message")
    match = (REQUESTLINE_REGEXP if request else STATUSLINE_REGEXP).match(lines[0])
    if not match:
        raise ValueError("Invalid RTSP %s line" % ("request" if request else "status"))
    decoded = {"headers": {}}
    if request:
        decoded.update(
            method=match.group("method"),
            uri=match.group("uri"),
            version=match.group("version"),
        )
    else:
        decoded.update(
            version=match.group("version"),
            status=int(match.group("status")),
            reason=match.group("reason"),
        )

    index = 1
    for header in lines[index:]:
        index += 1
        if not header:
            break
        match = HEADERLINE_REGEXP.match(header.strip())
        if not match:
            raise ValueError("Invalid header in message (%s)" % header.strip())
        name = match.group("header")
        if lower_case:
            name = name.lower()
        decoded["headers"][name] = match.group("value")
    decoded["body"] = "\r\n".join(lines[index:])
    return decoded


class _RtspCodec(CodecManager.Codec):
    request = False

    def __init__(self):
        super().__init__()
        self.setDefaultProperty("lower_case", False)
        self.setDefaultProperty("version", "RTSP/1.0")

    def encode(self, template):
        body = template.get("body", "")
        body_bytes = _body_bytes(body)
        headers = template.get("headers", {})
        lines = []
        if self.request:
            lines.append(
                "%s %s %s"
                % (
                    text_value(template["method"]),
                    text_value(template["uri"]),
                    text_value(template.get("version", self["version"])),
                )
            )
        else:
            lines.append(
                "%s %s %s"
                % (
                    text_value(template.get("version", self["version"])),
                    template["status"],
                    text_value(template["reason"]),
                )
            )
        content_length_added = False
        for key, value in headers.items():
            if value is None:
                continue
            if key.lower() == "content-length":
                content_length_added = True
            lines.append("%s: %s" % (key, text_value(value)))
        if not content_length_added and (self.request or body_bytes):
            lines.append("Content-Length: %d" % len(body_bytes))
        lines.append("")
        if body_bytes:
            lines.append(body_bytes.decode("utf-8"))
        lines.append("")
        return "\r\n".join(lines), self.getSummary(template)

    def decode(self, data):
        decoded = _decode_message(data, self.request, self["lower_case"])
        if not self.request:
            content_length = next(
                (value for key, value in decoded["headers"].items() if key.lower() == "content-length"),
                None,
            )
            if content_length is not None:
                length = int(content_length)
                body = decoded["body"].encode("utf-8")
                if len(body) < length:
                    raise ValueError(
                        "Missing bytes in body (content-length: %d, body length: %d)"
                        % (length, len(body))
                    )
                decoded["body"] = body[:length].decode("utf-8")
        return decoded, self.getSummary(decoded)

    def getSummary(self, template):
        if self.request:
            return template["method"]
        return "%s %s" % (template["status"], template["reason"])


class RtspRequestCodec(_RtspCodec):
    request = True


class RtspResponseCodec(_RtspCodec):
    request = False


CodecManager.registerCodecClass("rtsp.request", RtspRequestCodec)
CodecManager.registerCodecClass("rtsp.response", RtspResponseCodec)
