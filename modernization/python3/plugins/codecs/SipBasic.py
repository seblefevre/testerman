# -*- coding: utf-8 -*-
"""Simplified SIP codec for Python 3."""

try:
    from ._codec import CodecManager, as_text, text_value
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_text, text_value


CompactHeaderNames = {
    "i": "call-id",
    "m": "contact",
    "e": "content-encoding",
    "l": "content-length",
    "c": "content-type",
    "f": "from",
    "s": "subject",
    "k": "supported",
    "t": "to",
    "v": "via",
}

MultiValuedHeaders = {
    "route",
    "via",
    "allow",
    "accept-encoding",
    "supported",
    "unsupported",
    "require",
    "content-coding",
    "call-info",
    "alert-info",
    "language",
    "accept",
}


def encode_RequestLine(parameters):
    return "%s %s SIP/2.0" % (parameters["__message"], parameters["__requesturi"])


def decode_RequestLine(value):
    message, uri, version = value.split(" ", 2)
    return {
        "__message": message.strip(),
        "__requesturi": uri.strip(),
        "__version": version.strip(),
    }


def encode_StatusLine(parameters):
    return "SIP/2.0 %s %s" % (parameters["__responsecode"], parameters["__reasonphrase"])


def decode_StatusLine(value):
    version, code, reason = value.split(" ", 2)
    return {
        "__version": version.strip(),
        "__responsecode": code.strip(),
        "__reasonphrase": reason.strip(),
    }


def fieldNameToName(name):
    name = name.lower()
    return CompactHeaderNames.get(name, name)


def encodeHeader(name, fieldName, value):
    lines = []
    for item in text_value(value).split("\n"):
        if item.strip():
            lines.append("%s: %s" % (fieldName, item))
    return "\r\n".join(lines)


def decodeMessage(data):
    lines = as_text(data).split("\r\n")
    first_line = lines[0]
    if first_line.startswith("SIP/"):
        decoded = {"__type": "response"}
        decoded.update(decode_StatusLine(first_line))
    else:
        decoded = {"__type": "request"}
        decoded.update(decode_RequestLine(first_line))

    headers = {}

    def addHeader(header_line):
        field_name, encoded_value = header_line.split(":", 1)
        field_name = field_name.strip()
        name = fieldNameToName(field_name)
        encoded_value = encoded_value.strip()
        if name in MultiValuedHeaders:
            values = [value.strip() for value in encoded_value.split(",") if value.strip()]
        else:
            values = [encoded_value]
        value = "\n".join(values)
        if name in headers:
            headers[name] += "\n" + value
        else:
            headers[name] = value

    index = 1
    previous = None
    while index < len(lines):
        line = lines[index]
        index += 1
        if not line.strip():
            if previous:
                addHeader(previous)
            break
        if line.startswith((" ", "\t")):
            if previous:
                previous += " " + line.strip()
            continue
        if ":" not in line:
            raise ValueError("Invalid header format: %s" % line)
        if previous:
            addHeader(previous)
        previous = line.strip()

    if lines[index:]:
        decoded["__body"] = "\r\n".join(lines[index:])
    decoded.update(headers)
    return decoded


def encodeMessage(parameters):
    if parameters["__type"] == "response":
        lines = [encode_StatusLine(parameters)]
    elif parameters["__type"] == "request":
        lines = [encode_RequestLine(parameters)]
    else:
        raise ValueError("Invalid message: not a response or request")

    content_length_written = False
    for name, value in parameters.items():
        if name.startswith("__"):
            continue
        if name.lower() == "content-length":
            content_length_written = True
        lines.append(encodeHeader(name, name, value))
    if not content_length_written:
        body = parameters.get("__body", "")
        body_length = len(body.encode("utf-8")) if isinstance(body, str) else len(body)
        lines.append(encodeHeader("content-length", "content-length", body_length))
    lines.append("")
    body = parameters.get("__body", "")
    if body:
        lines.append(text_value(body))
    else:
        lines.append("")
    return "\r\n".join(lines)


def getSummary(parameters):
    if parameters["__type"] == "response":
        return "%s %s" % (parameters["__responsecode"], parameters["__reasonphrase"])
    if parameters["__type"] == "request":
        return "%s %s" % (parameters["__message"], parameters["__requesturi"])
    return "Invalid SIP template"


class SipBasicCodec(CodecManager.Codec):
    def encode(self, template):
        return encodeMessage(template), getSummary(template)

    def decode(self, data):
        decoded = decodeMessage(data)
        return decoded, getSummary(decoded)


CodecManager.registerCodecClass("sip.basic", SipBasicCodec)
