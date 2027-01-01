# -*- coding: utf-8 -*-
"""GSM 03.40 SMS-DELIVER TPDU codec for Python 3."""

try:
    from ._codec import CodecManager, as_bytes
    from .Telephony import string2tbcd, tbcd2string
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_bytes
    from Telephony import string2tbcd, tbcd2string


TypeOfNumber = {
    "unknown": 0,
    "international": 1,
    "national": 2,
    "networkSpecific": 3,
    "subscriber": 4,
    "alphanumeric": 5,
    "abbreviated": 6,
    "reservedForExtension": 7,
}

NumberingPlanIndication = {
    "unknown": 0,
    "isdn": 1,
    "data": 3,
    "telex": 4,
    "serviceCentreSpecific5": 5,
    "serviceCentreSpecific6": 6,
    "national": 8,
    "private": 9,
    "ermes": 10,
    "reserved": 15,
}


def getMessageTypeIndicator(byte):
    return byte & 0x03


def setMessageTypeIndicator(byte, indicator):
    return (byte & ~0x03) | (indicator & 0x03)


def getMoreMessagesToSend(byte):
    return bool(byte & 0x04)


def setMoreMessagesToSend(byte, value):
    return byte | 0x04 if value else byte & ~0x04


def getStatusReportIndication(byte):
    return bool(byte & 0x20)


def setStatusReportIndication(byte, value):
    return byte | 0x20 if value else byte & ~0x20


def getUserDataHeaderIndicator(byte):
    return bool(byte & 0x40)


def setUserDataHeaderIndicator(byte, value):
    return byte | 0x40 if value else byte & ~0x40


def getReplyPath(byte):
    return bool(byte & 0x80)


def setReplyPath(byte, value):
    return byte | 0x80 if value else byte & ~0x80


def _enum_value(value, names, maximum, label):
    if isinstance(value, str):
        result = names.get(value)
        if result is None:
            raise ValueError("Invalid %s enum" % label)
        return result
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= maximum:
        return value
    raise ValueError("Invalid %s" % label)


def decodeAddress(data):
    octets = as_bytes(data)
    if len(octets) < 2:
        raise ValueError("Invalid SMS address: too short")
    digit_count = octets[0]
    first = octets[1]
    npi = first & 0x0F
    ton = (first >> 4) & 0x07
    ton = next((name for name, value in TypeOfNumber.items() if value == ton), ton)
    npi = next((name for name, value in NumberingPlanIndication.items() if value == npi), npi)
    return {
        "typeOfNumber": ton,
        "numberingPlanIndication": npi,
        "digits": tbcd2string(octets[2:])[:digit_count],
    }


def encodeAddress(template):
    ton = _enum_value(template["typeOfNumber"], TypeOfNumber, 7, "typeOfNumber")
    npi = _enum_value(
        template["numberingPlanIndication"], NumberingPlanIndication, 15,
        "numberingPlanIndication",
    )
    first = bytes([0x80 | ((ton & 0x07) << 4) | (npi & 0x0F)])
    digits = string2tbcd(template["digits"], 0x0F)
    return bytes([len(template["digits"])]) + first + digits


def tbcd2int(byte):
    value = ((byte & 0x70) >> 4) + 10 * (byte & 0x0F)
    return -value if byte & 0x80 else value


def tbcd2uint(byte):
    return ((byte & 0xF0) >> 4) + 10 * (byte & 0x0F)


def uint2tbcd(value):
    tens, units = divmod(value, 10)
    return (tens & 0x0F) | ((units & 0x0F) << 4)


def int2tbcd(value):
    tens, units = divmod(abs(value), 10)
    result = (tens & 0x07) | ((units & 0x0F) << 4)
    return result | 0x80 if value < 0 else result


def decodeTimestamp(data):
    octets = as_bytes(data)
    if len(octets) < 7:
        raise ValueError("Invalid SMS timestamp: too short")
    return {
        "year": tbcd2uint(octets[0]),
        "month": tbcd2uint(octets[1]),
        "day": tbcd2uint(octets[2]),
        "hour": tbcd2uint(octets[3]),
        "minute": tbcd2uint(octets[4]),
        "second": tbcd2uint(octets[5]),
        "timezone": tbcd2int(octets[6]),
    }


def encodeTimestamp(timestamp):
    return bytes(
        [
            uint2tbcd(timestamp["year"]),
            uint2tbcd(timestamp["month"]),
            uint2tbcd(timestamp["day"]),
            uint2tbcd(timestamp["hour"]),
            uint2tbcd(timestamp["minute"]),
            uint2tbcd(timestamp["second"]),
            int2tbcd(timestamp["timezone"]),
        ]
    )


def decodeSmsDeliver(data):
    octets = as_bytes(data)
    try:
        if getMessageTypeIndicator(octets[0]) != 0:
            raise ValueError("Invalid TP-Message-Type-Indicator: expected SMS-DELIVER")
        digit_count = octets[1]
        address_length = (digit_count + 1) // 2 + 2
        offset = 1 + address_length
        decoded = {
            "TP-More-Messages-to-Send": getMoreMessagesToSend(octets[0]),
            "TP-Reply-Path": getReplyPath(octets[0]),
            "TP-User-Data-Header-Indicator": getUserDataHeaderIndicator(octets[0]),
            "TP-Status-Report-Indication": getStatusReportIndication(octets[0]),
            "TP-Originating-Address": decodeAddress(octets[1:1 + address_length]),
            "TP-Protocol-Identifier": octets[offset],
            "TP-Data-Coding-Scheme": octets[offset + 1],
            "TP-Service-Centre-Time-Stamp": decodeTimestamp(octets[offset + 2:offset + 9]),
            "TP-User-Data-Length": octets[offset + 9],
            "TP-User-Data": octets[offset + 10:],
        }
        return decoded
    except IndexError as exc:
        raise ValueError("Invalid SMS-DELIVER message: too short") from exc


def encodeSmsDeliver(template):
    first = 0
    first = setMessageTypeIndicator(first, 0)
    first = setMoreMessagesToSend(first, template.get("TP-More-Messages-to-Send", False))
    first = setReplyPath(first, template.get("TP-Reply-Path", False))
    first = setUserDataHeaderIndicator(
        first, template.get("TP-User-Data-Header-Indicator", False)
    )
    first = setStatusReportIndication(
        first, template.get("TP-Status-Report-Indication", False)
    )
    user_data = template.get("TP-User-Data", b"")
    user_data = as_bytes(user_data)
    length = template.get("TP-User-Data-Length", len(user_data))
    return b"".join(
        [
            bytes([first]),
            encodeAddress(template["TP-Originating-Address"]),
            bytes([template["TP-Protocol-Identifier"]]),
            bytes([template["TP-Data-Coding-Scheme"]]),
            encodeTimestamp(template["TP-Service-Centre-Time-Stamp"]),
            bytes([length]),
            user_data,
        ]
    )


class SmsTpduSmsDeliverCodec(CodecManager.Codec):
    def encode(self, template):
        return encodeSmsDeliver(template), "SMS-DELIVER"

    def decode(self, data):
        return decodeSmsDeliver(data), "SMS-DELIVER"


CodecManager.registerCodecClass("sms.tpdu.SMS-DELIVER", SmsTpduSmsDeliverCodec)
