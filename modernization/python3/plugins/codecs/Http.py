# -*- coding: utf-8 -*-
"""HTTP/1.0 and HTTP/1.1 request/response codecs for Python 3."""

import re

try:
    from ._codec import CodecManager, as_bytes, as_text, text_value
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_bytes, as_text, text_value


HEADERLINE_REGEXP = re.compile(r"(?P<header>[a-zA-Z0-9_-]+)\s*:\s*(?P<value>.*)")
REQUESTLINE_REGEXP = re.compile(
    r"(?P<method>[a-zA-Z0-9_-]+)\s*(?P<url>[^\s]*)\s*(?P<version>[a-zA-Z0-9_/\.-]+)"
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


def _chunk(body):
    body = _body_bytes(body)
    return b"%x\r\n" % len(body) + body + b"\r\n0\r\n"


def _split_headers(data):
    """Return the start line, lowercase headers, and body offset."""
    octets = as_bytes(data)
    marker = octets.find(b"\r\n\r\n")
    if marker < 0:
        return None
    header_block = octets[:marker].decode("iso-8859-1")
    lines = header_block.split("\r\n")
    if not lines or not lines[0]:
        raise ValueError("Missing HTTP start line")
    headers = {}
    for line in lines[1:]:
        match = HEADERLINE_REGEXP.match(line.strip())
        if not match:
            raise ValueError("Invalid header in message (%s)" % line)
        headers[match.group("header").lower()] = match.group("value")
    return lines[0], headers, marker + 4


def _decode_chunked(octets, offset):
    body = bytearray()
    while True:
        line_end = octets.find(b"\r\n", offset)
        if line_end < 0:
            return None
        size_text = octets[offset:line_end].strip()
        if not size_text:
            return None
        try:
            size = int(size_text.split(b";", 1)[0], 16)
        except ValueError as exc:
            raise ValueError("Invalid HTTP chunk size") from exc
        offset = line_end + 2
        if size == 0:
            # The legacy encoder ends at ``0\r\n``; standard messages may add
            # an empty trailer section or explicit trailer fields.
            if offset == len(octets):
                return bytes(body), offset
            if octets[offset:offset + 2] == b"\r\n":
                return bytes(body), offset + 2
            trailer_end = octets.find(b"\r\n\r\n", offset)
            if trailer_end < 0:
                return None
            return bytes(body), trailer_end + 4
        if len(octets) < offset + size + 2:
            return None
        body.extend(octets[offset:offset + size])
        offset += size
        if octets[offset:offset + 2] != b"\r\n":
            raise ValueError("No chunk boundary at the end of the chunk")
        offset += 2


class _HttpCodec(CodecManager.IncrementalCodec):
    request = False

    def encode(self, template):
        body = _body_bytes(template.get("body", ""))
        headers = template.get("headers", {})
        chunked = self.getProperty("transfer_encoding") == "chunked"
        lines = []
        if self.request:
            lines.append(
                "%s %s %s"
                % (
                    text_value(template.get("method", "GET")),
                    text_value(template.get("url", "/")),
                    text_value(template.get("version", "HTTP/1.1")),
                )
            )
        else:
            lines.append(
                "%s %s %s"
                % (
                    text_value(template.get("version", "HTTP/1.1")),
                    template["status"],
                    text_value(template["reason"]),
                )
            )

        content_length_added = False
        transfer_encoding_added = False
        for key, value in headers.items():
            if value is None:
                continue
            lower_key = key.lower()
            if lower_key == "content-length":
                content_length_added = True
            if lower_key == "transfer-encoding":
                transfer_encoding_added = True
                chunked = text_value(value).lower() == "chunked"
            lines.append("%s: %s" % (key, text_value(value)))
        if not content_length_added and not chunked:
            lines.append("Content-Length: %d" % len(body))
        if chunked and not transfer_encoding_added:
            lines.append("Transfer-Encoding: chunked")

        header_encoding = self.getProperty("header_encoding", "iso-8859-1")
        output = bytearray("\r\n".join(lines).encode(header_encoding))
        output.extend(b"\r\n\r\n")
        if body:
            output.extend(_chunk(body) if chunked else body)
        return bytes(output), self.getSummary(template)

    def incrementalDecode(self, data, complete):
        octets = as_bytes(data)
        split = _split_headers(octets)
        if split is None:
            if complete:
                return self.decodingError()
            return self.needMoreData()
        start_line, headers, body_offset = split
        match = (REQUESTLINE_REGEXP if self.request else STATUSLINE_REGEXP).match(start_line)
        if not match:
            raise ValueError("Invalid HTTP %s line" % ("request" if self.request else "status"))
        decoded = {"headers": headers}
        if self.request:
            decoded.update(
                method=match.group("method"),
                url=match.group("url"),
                version=match.group("version"),
            )
        else:
            decoded.update(
                version=match.group("version"),
                status=int(match.group("status")),
                reason=match.group("reason"),
            )

        body = octets[body_offset:]
        if headers.get("transfer-encoding", "").lower() == "chunked":
            result = _decode_chunked(octets, body_offset)
            if result is None:
                if complete:
                    return self.decodingError()
                return self.needMoreData()
            body, consumed = result
        else:
            content_length = headers.get("content-length")
            if content_length is not None:
                length = int(content_length)
                if len(body) < length:
                    if complete:
                        return self.decodingError()
                    return self.needMoreData()
                body = body[:length]
                consumed = body_offset + length
            else:
                consumed = len(octets)
                if not complete and not self.request and not (
                    decoded["status"] in (204, 304) or decoded["status"] <= 199
                ):
                    return self.needMoreData()
        decoded["body"] = body
        return self.decoded(decoded, self.getSummary(decoded), consumed)

    def getSummary(self, template):
        if self.request:
            return "%s %s" % (template.get("method", "GET"), template["url"])
        return "%s %s" % (template["status"], template["reason"])


class HttpRequestCodec(_HttpCodec):
    request = True


class HttpResponseCodec(_HttpCodec):
    request = False


CodecManager.registerCodecClass("http.request", HttpRequestCodec)
CodecManager.registerCodecClass("http.response", HttpResponseCodec)
