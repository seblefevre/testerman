# -*- coding: utf-8 -*-
"""Telephony BCD, 7-bit packing, and GSM address codecs for Python 3."""

try:
    from ._codec import CodecManager, as_bytes, is_binary
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_bytes, is_binary


def _octets(value):
    if isinstance(value, str):
        return value.encode("latin1")
    return as_bytes(value)


def tbcd2string(tbcd):
    """Return the decimal digits represented by a TBCD buffer."""
    digits = []
    for value in _octets(tbcd):
        digit = value & 0x0F
        if digit > 9:
            break
        digits.append(str(digit))
        digit = (value & 0xF0) >> 4
        if digit > 9:
            break
        digits.append(str(digit))
    return "".join(digits)


def string2tbcd(digits, filler=0x0F):
    """Return the TBCD representation of a decimal digit string."""
    result = bytearray()
    length = len(digits)
    index = 0
    while index < length:
        value = (ord(digits[index]) - ord("0")) & 0x0F
        index += 1
        if index == length:
            value |= filler << 4
        else:
            value |= ((ord(digits[index]) - ord("0")) & 0x0F) << 4
        index += 1
        result.append(value)
    return bytes(result)


def encode_7bitpacked(value):
    """Pack 7-bit characters according to 3GPP TS 23.038."""
    if is_binary(value):
        characters = _octets(value)
    else:
        characters = [ord(char) for char in value]
    available = 0
    result = []
    for char in characters:
        char &= 0x7F
        if available:
            result[-1] |= (char << (8 - available)) & 0xFF
        if available < 7:
            result.append((char >> available) & 0x7F)
            available += 1
        else:
            available = 0
    return bytes(result)


def decode_7bitpacked(value):
    """Unpack a 7-bit packed buffer into a text string."""
    available = 0
    result = []
    octets = _octets(value)
    index = 0
    while index < len(octets):
        char = octets[index]
        previous = 0
        if available:
            previous = (octets[index - 1] >> (8 - available)) & 0x7F
        if available < 7:
            result.append(((char << available) | previous) & 0x7F)
            available += 1
            index += 1
        else:
            result.append(previous)
            available = 0
    return "".join(chr(char) for char in result)


class TbcdCodec(CodecManager.Codec):
    """Convert between decimal digits and TBCD octets."""

    def __init__(self):
        super().__init__()
        self.setDefaultProperty("filler", 0x0F)

    def encode(self, template):
        return string2tbcd(template, self["filler"]), template

    def decode(self, data):
        decoded = tbcd2string(data)
        return decoded, decoded


class Packed7bitCodec(CodecManager.Codec):
    """Pack and unpack 7-bit text."""

    def encode(self, template):
        return encode_7bitpacked(template), template

    def decode(self, data):
        decoded = decode_7bitpacked(data)
        return decoded, decoded


NatureOfAddresses = {
    "unknown": 0,
    "international": 1,
    "national": 2,
    "networkSpecific": 3,
    "subscriber": 4,
    "reserved": 5,
    "abbreviated": 6,
    "reservedForExtension": 7,
}

NumberingPlanIndicators = {
    "unknown": 0,
    "isdn": 1,
    "data": 3,
    "telex": 4,
    "lmnp": 6,
    "national": 8,
    "private": 9,
    "reserved": 15,
}


class AddressStringCodec(CodecManager.Codec):
    """Encode and decode a GSM address string."""

    def __init__(self):
        super().__init__()
        self.setDefaultProperty("filler", 0x0F)

    @staticmethod
    def _enum_value(value, names, maximum, label):
        if isinstance(value, str):
            result = names.get(value)
            if result is None:
                raise ValueError("Invalid %s enum" % label)
            return result
        if isinstance(value, int) and not isinstance(value, bool):
            if 0 <= value <= maximum:
                return value
            raise ValueError("Invalid %s enum value" % label)
        raise TypeError("Invalid %s" % label)

    def encode(self, template):
        noa = self._enum_value(
            template["natureOfAddress"], NatureOfAddresses, 7, "natureOfAddress"
        )
        npi = self._enum_value(
            template["numberingPlanIndicator"],
            NumberingPlanIndicators,
            15,
            "numberingPlanIndicator",
        )
        first = bytes([0x80 | ((noa & 0x07) << 4) | (npi & 0x0F)])
        return first + string2tbcd(template["digits"], self["filler"]), template["digits"]

    def decode(self, data):
        octets = _octets(data)
        if not octets:
            raise ValueError("Empty GSM address")
        first = octets[0]
        npi = first & 0x0F
        noa = (first >> 4) & 0x07
        noa = next((name for name, value in NatureOfAddresses.items() if value == noa), noa)
        npi = next((name for name, value in NumberingPlanIndicators.items() if value == npi), npi)
        decoded = {
            "natureOfAddress": noa,
            "numberingPlanIndicator": npi,
            "digits": tbcd2string(octets[1:]),
        }
        return decoded, decoded["digits"]


CodecManager.registerCodecClass("tbcd", TbcdCodec)
CodecManager.registerCodecClass("packed.7bit", Packed7bitCodec)
CodecManager.registerCodecClass("gsm.AddressString", AddressStringCodec)
