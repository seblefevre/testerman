# -*- coding: utf-8 -*-
"""Structured SIP message codec for Python 3."""

import re

try:
    from ._codec import CodecManager, as_text, text_value
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_text, text_value


HeaderBodyCodecs = {}
KnownHeaderNames = {}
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
    "Route", "Via", "Allow", "AcceptEncoding", "Supported", "Unsupported",
    "Require", "ContentCoding", "CallInfo", "AlertInfo", "Language", "Accept",
}


def encode_GenericParam(parameters):
    if parameters.get("value") is not None:
        return "%s=%s" % (parameters["id"], parameters["value"])
    return parameters["id"]


def encode_SemicolonParam_List(parameters):
    return ";".join(encode_GenericParam(item) for item in parameters)


def encode_AmpersandParam_List(parameters):
    return "&".join(encode_GenericParam(item) for item in parameters)


def encode_CommaParam_List(parameters):
    return ",".join(encode_GenericParam(item) for item in parameters)


def decode_GenericParam(value):
    if "=" in value:
        identifier, parameter_value = value.split("=", 1)
        return {"id": identifier, "value": parameter_value}
    return {"id": value}


def decode_SemicolonParam_List(value):
    return [decode_GenericParam(item) for item in value.split(";")]


def decode_AmpersandParam_List(value):
    return [decode_GenericParam(item) for item in value.split("&")]


def decode_CommaParam_List(value):
    return [decode_GenericParam(item) for item in value.split(",")]


def encode_HostPort(parameters):
    if parameters.get("port") is not None:
        return "%s:%s" % (parameters["host"], parameters["port"])
    return parameters["host"]


def decode_HostPort(value):
    parts = value.split(":")
    if len(parts) == 2:
        return {"host": parts[0], "port": int(parts[1])}
    return {"host": value}


def encode_UserInfo(parameters):
    if parameters.get("user") is not None:
        result = parameters["user"]
        if parameters.get("password") is not None:
            result += ":%s" % parameters["password"]
        return result
    return ""


def decode_UserInfo(value):
    parts = value.split(":", 1)
    if len(parts) == 2:
        return {"user": parts[0], "password": parts[1]}
    return {"user": value}


def encode_SipUrl(parameters):
    result = parameters["scheme"]
    if "userInfo" in parameters:
        user_info = encode_UserInfo(parameters["userInfo"])
        if user_info:
            result += "%s@" % user_info
    result += encode_HostPort(parameters["hostPort"])
    if parameters.get("urlParameters"):
        result += ";" + encode_SemicolonParam_List(parameters["urlParameters"])
    return result


def decode_SipUrl(value):
    scheme, remainder = value.split(":", 1)
    parameters = {"scheme": "%s:" % scheme}
    address_and_params = remainder.split(";", 1)
    address = address_and_params[0].split("@")
    if len(address) == 1:
        parameters["hostPort"] = decode_HostPort(address[0])
    else:
        parameters["userInfo"] = decode_UserInfo(address[0])
        parameters["hostPort"] = decode_HostPort(address[1])
    if len(address_and_params) > 1:
        parameters["urlParameters"] = decode_SemicolonParam_List(address_and_params[1])
    return parameters


def encode_NameAddr(parameters):
    if "displayName" in parameters:
        return '"%s" <%s>' % (parameters["displayName"], encode_SipUrl(parameters["sipUrl"]))
    return encode_SipUrl(parameters["sipUrl"])


def decode_NameAddr(value):
    match = re.match(r"(?P<display>.*)\<(?P<url>.*)\>", value)
    if match:
        display = match.group("display").strip()
        if display:
            if display.startswith('"'):
                display = display[1:-1]
            return {"displayName": display, "sipUrl": decode_SipUrl(match.group("url"))}
        return {"sipUrl": decode_SipUrl(match.group("url"))}
    return {"sipUrl": decode_SipUrl(value)}


def encode_FromTo(parameters):
    result = encode_NameAddr(parameters)
    if "parameters" in parameters:
        encoded = encode_SemicolonParam_List(parameters["parameters"])
        if "displayName" in parameters:
            result += ";%s" % encoded
        else:
            result = "<%s>;%s" % (result, encoded)
    return result


def decode_FromTo(value):
    result = {}
    match = re.match(r"(?P<display>.*)\<(?P<url>.*)\>(?P<params>.*)", value)
    if match:
        result["sipUrl"] = decode_SipUrl(match.group("url"))
        params = match.group("params").strip()
        if params.startswith(";"):
            decoded_params = decode_SemicolonParam_List(params[1:])
            if decoded_params:
                result["parameters"] = decoded_params
        display = match.group("display").strip()
        if display:
            if display.startswith('"'):
                display = display[1:-1]
            result["displayName"] = display
    else:
        parts = value.split(";", 1)
        result["sipUrl"] = decode_SipUrl(parts[0])
        if len(parts) > 1 and parts[1]:
            result["parameters"] = decode_SemicolonParam_List(parts[1])
    return result


HeaderBodyCodecs["From"] = (encode_FromTo, decode_FromTo)
HeaderBodyCodecs["To"] = (encode_FromTo, decode_FromTo)


def encode_ContactAddress(parameters):
    result = "<%s>" % encode_NameAddr(parameters["addressField"])
    if parameters.get("parameters"):
        result += ";%s" % encode_SemicolonParam_List(parameters["parameters"])
    return result


def decode_ContactAddress(value):
    match = re.match(r"\<(?P<address>.+)\>(?P<params>.*)", value)
    if not match:
        raise ValueError("Invalid Contact Address format: %s" % value)
    result = {"addressField": decode_NameAddr(match.group("address"))}
    params = match.group("params")
    if len(params) > 1 and params[0] == ";":
        result["parameters"] = decode_SemicolonParam_List(params[1:])
    return result


HeaderBodyCodecs["Contact"] = (encode_ContactAddress, decode_ContactAddress)


def encode_RouteBody(parameters):
    result = "<%s>" % encode_NameAddr(parameters["addressField"])
    if parameters.get("parameters"):
        result += ";%s" % encode_SemicolonParam_List(parameters["parameters"])
    return result


def decode_RouteBody(value):
    match = re.match(r"\<(?P<address>.+)\>(?P<params>.*)", value)
    if not match:
        raise ValueError("Invalid Route format: %s" % value)
    result = {"nameAddr": decode_NameAddr(match.group("address"))}
    params = match.group("params")
    if len(params) > 1 and params[0] == ";":
        result["parameters"] = decode_SemicolonParam_List(params[1:])
    return result


HeaderBodyCodecs["Route"] = (encode_RouteBody, decode_RouteBody)


def encode_SentProtocol(parameters):
    return "%s/%s/%s" % (
        parameters["protocolName"], parameters["protocolVersion"], parameters["transport"]
    )


def decode_SentProtocol(value):
    protocol_name, protocol_version, transport = value.split("/")
    return {
        "protocolName": protocol_name,
        "protocolVersion": protocol_version,
        "transport": transport,
    }


def encode_ViaBody(parameters):
    result = "%s %s" % (
        encode_SentProtocol(parameters["sentProtocol"]),
        encode_HostPort(parameters["sentBy"]),
    )
    if parameters.get("parameters"):
        result += ";%s" % encode_SemicolonParam_List(parameters["parameters"])
    return result


def decode_ViaBody(value):
    protocol, remainder = value.split(" ", 1)
    result = {"sentProtocol": decode_SentProtocol(protocol)}
    parts = remainder.split(";", 1)
    result["sentBy"] = decode_HostPort(parts[0])
    if len(parts) > 1:
        result["parameters"] = decode_SemicolonParam_List(parts[1])
    return result


HeaderBodyCodecs["Via"] = (encode_ViaBody, decode_ViaBody)


def decode_CSeq(value):
    number, method = value.split(" ")
    return {"seqNumber": int(number.strip()), "method": method.strip()}


def encode_CSeq(parameters):
    return "%s %s" % (parameters["seqNumber"], parameters["method"])


HeaderBodyCodecs["Cseq"] = (encode_CSeq, decode_CSeq)


def generic_header_body_coder(value):
    return text_value(value)


def generic_header_body_decoder(value):
    return value


def integer_header_body_coder(value):
    return str(value)


def integer_header_body_decoder(value):
    return int(value)


HeaderBodyCodecs["MaxForwards"] = (integer_header_body_coder, integer_header_body_decoder)
HeaderBodyCodecs["ContentLength"] = (integer_header_body_coder, integer_header_body_decoder)


def encode_RequestLine(parameters):
    return "%s %s %s" % (
        parameters["method"], encode_SipUrl(parameters["requestUri"]), parameters["sipVersion"]
    )


def decode_RequestLine(value):
    method, uri, version = value.split(" ", 2)
    return {
        "method": method.strip(),
        "requestUri": decode_SipUrl(uri.strip()),
        "sipVersion": version.strip(),
    }


def encode_StatusLine(parameters):
    return "%s %s %s" % (
        parameters["sipVersion"], parameters["statusCode"], parameters["reasonPhrase"]
    )


def decode_StatusLine(value):
    version, code, reason = value.split(" ", 2)
    return {
        "sipVersion": version.strip(),
        "statusCode": int(code.strip()),
        "reasonPhrase": reason.strip(),
    }


def fieldNameToName(name):
    name = name.lower()
    name = CompactHeaderNames.get(name, name)
    return KnownHeaderNames.get(name, name.replace("-", " ").title().replace(" ", ""))


def getHeaderBodyCodecs(name):
    return HeaderBodyCodecs.get(name, (generic_header_body_coder, generic_header_body_decoder))


def encodeHeader(name, fieldName, value):
    coder, _ = getHeaderBodyCodecs(name)
    values = value if isinstance(value, list) else [value]
    return "\r\n".join("%s: %s" % (fieldName, coder(item)) for item in values)


def decodeHeaderBody(value, name):
    _, decoder = getHeaderBodyCodecs(name)
    return decoder(value)


def decodeMessage(data):
    lines = as_text(data).split("\r\n")
    first_line = lines[0]
    if first_line.startswith("SIP/"):
        decoded = {"statusLine": decode_StatusLine(first_line)}
    else:
        decoded = {"requestLine": decode_RequestLine(first_line)}

    headers = {}

    def addHeader(header_line):
        field_name, encoded_value = header_line.split(":", 1)
        field_name = field_name.strip()
        encoded_value = encoded_value.strip()
        name = fieldNameToName(field_name)
        if name in MultiValuedHeaders:
            encoded_values = [item.strip() for item in encoded_value.split(",") if item.strip()]
        else:
            encoded_values = [encoded_value]
        decoded_values = [decodeHeaderBody(item, name) for item in encoded_values]
        value = decoded_values[0] if len(decoded_values) == 1 else decoded_values

        if name in headers:
            current = headers[name]["fieldValue"]
            if not isinstance(current, list):
                current = [current]
                headers[name]["fieldValue"] = current
            if isinstance(value, list):
                current.extend(value)
            else:
                current.append(value)
            headers[name]["rawValues"].extend(encoded_values)
        else:
            if name in MultiValuedHeaders:
                field_value = value if isinstance(value, list) else [value]
            else:
                field_value = value
            headers[name] = {
                "fieldName": field_name,
                "fieldValue": field_value,
                "rawValues": encoded_values,
            }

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
        decoded["messageBody"] = "\r\n".join(lines[index:])
    decoded["messageHeaders"] = headers
    return decoded


def encodeMessage(parameters):
    if "statusLine" in parameters:
        lines = [encode_StatusLine(parameters["statusLine"])]
    elif "requestLine" in parameters:
        lines = [encode_RequestLine(parameters["requestLine"])]
    else:
        raise ValueError("Invalid message: not a response or request")

    content_length_written = False
    for name, header in parameters["messageHeaders"].items():
        if name == "ContentLength":
            content_length_written = True
        lines.append(encodeHeader(name, header["fieldName"], header["fieldValue"]))
    if not content_length_written:
        body = parameters.get("messageBody", "")
        body_length = len(body.encode("utf-8")) if isinstance(body, str) else len(body)
        lines.append(encodeHeader("ContentLength", "Content-Length", body_length))
    lines.append("")
    if parameters.get("messageBody"):
        lines.append(text_value(parameters["messageBody"]))
    return "\r\n".join(lines)


class SipCodec(CodecManager.Codec):
    def encode(self, template):
        return encodeMessage(template), "SIP message"

    def decode(self, data):
        return decodeMessage(data), "SIP message"


CodecManager.registerCodecClass("sip", SipCodec)
