# -*- coding: utf-8 -*-
"""GSM 03.38 default alphabet conversion for Python 3."""

try:
    from ._codec import as_bytes
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import as_bytes


mapping = [
    (0x00, "\u0040"), (0x00, "\u0000"), (0x01, "\u00A3"), (0x02, "\u0024"),
    (0x03, "\u00A5"), (0x04, "\u00E8"), (0x05, "\u00E9"), (0x06, "\u00F9"),
    (0x07, "\u00EC"), (0x08, "\u00F2"), (0x09, "\u00E7"), (0x09, "\u00C7"),
    (0x0A, "\u000A"), (0x0B, "\u00D8"), (0x0C, "\u00F8"), (0x0D, "\u000D"),
    (0x0E, "\u00C5"), (0x0F, "\u00E5"), (0x10, "\u0394"), (0x11, "\u005F"),
    (0x12, "\u03A6"), (0x13, "\u0393"), (0x14, "\u039B"), (0x15, "\u03A9"),
    (0x16, "\u03A0"), (0x17, "\u03A8"), (0x18, "\u03A3"), (0x19, "\u0398"),
    (0x1A, "\u039E"), (0x1C, "\u00C6"), (0x1D, "\u00E6"), (0x1E, "\u00DF"),
    (0x1F, "\u00C9"), (0x20, "\u0020"), (0x21, "\u0021"), (0x22, "\u0022"),
    (0x23, "\u0023"), (0x24, "\u00A4"), (0x25, "\u0025"), (0x26, "\u0026"),
    (0x27, "\u0027"), (0x28, "\u0028"), (0x29, "\u0029"), (0x2A, "\u002A"),
    (0x2B, "\u002B"), (0x2C, "\u002C"), (0x2D, "\u002D"), (0x2E, "\u002E"),
    (0x2F, "\u002F"), (0x30, "\u0030"), (0x31, "\u0031"), (0x32, "\u0032"),
    (0x33, "\u0033"), (0x34, "\u0034"), (0x35, "\u0035"), (0x36, "\u0036"),
    (0x37, "\u0037"), (0x38, "\u0038"), (0x39, "\u0039"), (0x3A, "\u003A"),
    (0x3B, "\u003B"), (0x3C, "\u003C"), (0x3D, "\u003D"), (0x3E, "\u003E"),
    (0x3F, "\u003F"), (0x40, "\u00A1"), (0x41, "\u0041"), (0x41, "\u0391"),
    (0x42, "\u0042"), (0x42, "\u0392"), (0x43, "\u0043"), (0x44, "\u0044"),
    (0x45, "\u0045"), (0x45, "\u0395"), (0x46, "\u0046"), (0x47, "\u0047"),
    (0x48, "\u0048"), (0x48, "\u0397"), (0x49, "\u0049"), (0x49, "\u0399"),
    (0x4A, "\u004A"), (0x4B, "\u004B"), (0x4B, "\u039A"), (0x4C, "\u004C"),
    (0x4D, "\u004D"), (0x4D, "\u039C"), (0x4E, "\u004E"), (0x4E, "\u039D"),
    (0x4F, "\u004F"), (0x4F, "\u039F"), (0x50, "\u0050"), (0x50, "\u03A1"),
    (0x51, "\u0051"), (0x52, "\u0052"), (0x53, "\u0053"), (0x54, "\u0054"),
    (0x54, "\u03A4"), (0x55, "\u0055"), (0x55, "\u03A5"), (0x56, "\u0056"),
    (0x57, "\u0057"), (0x58, "\u0058"), (0x58, "\u03A7"), (0x59, "\u0059"),
    (0x5A, "\u005A"), (0x5A, "\u0396"), (0x5B, "\u00C4"), (0x5C, "\u00D6"),
    (0x5D, "\u00D1"), (0x5E, "\u00DC"), (0x5F, "\u00A7"), (0x60, "\u00BF"),
    (0x61, "\u0061"), (0x62, "\u0062"), (0x63, "\u0063"), (0x64, "\u0064"),
    (0x65, "\u0065"), (0x66, "\u0066"), (0x67, "\u0067"), (0x68, "\u0068"),
    (0x69, "\u0069"), (0x6A, "\u006A"), (0x6B, "\u006B"), (0x6C, "\u006C"),
    (0x6D, "\u006D"), (0x6E, "\u006E"), (0x6F, "\u006F"), (0x70, "\u0070"),
    (0x71, "\u0071"), (0x72, "\u0072"), (0x73, "\u0073"), (0x74, "\u0074"),
    (0x75, "\u0075"), (0x76, "\u0076"), (0x77, "\u0077"), (0x78, "\u0078"),
    (0x79, "\u0079"), (0x7A, "\u007A"), (0x7B, "\u00E4"), (0x7C, "\u00F6"),
    (0x7D, "\u00F1"), (0x7E, "\u00FC"), (0x7F, "\u00E0"),
]

escaped_mapping = [
    (0x0A, "\u000C"), (0x14, "\u005E"), (0x28, "\u007B"), (0x29, "\u007D"),
    (0x2F, "\u005C"), (0x3C, "\u005B"), (0x3D, "\u007E"), (0x3E, "\u005D"),
    (0x40, "\u007C"), (0x65, "\u20AC"),
]

regular_encode_dict = {unicode_value: byte for byte, unicode_value in mapping}
escape_encode_dict = {unicode_value: byte for byte, unicode_value in escaped_mapping}
regular_decode_dict = {}
for byte, unicode_value in mapping:
    regular_decode_dict.setdefault(byte, unicode_value)
escape_decode_dict = {byte: unicode_value for byte, unicode_value in escaped_mapping}


def encode(input_, errors="strict"):
    """Encode a Unicode string to GSM 03.38 octets."""
    result = bytearray()
    for char in input_:
        if char in regular_encode_dict:
            result.append(regular_encode_dict[char])
        elif char in escape_encode_dict:
            result.extend((0x1B, escape_encode_dict[char]))
        elif errors == "strict":
            raise UnicodeError("Invalid SMS character")
        elif errors == "replace":
            result.append(0x3F)
        elif errors != "ignore":
            raise UnicodeError("Unknown error handling")
    return bytes(result)


def decode(input_, errors="strict"):
    """Decode GSM 03.38 octets to a Unicode string."""
    octets = as_bytes(input_, "latin1")
    result = []
    index = 0
    while index < len(octets):
        value = octets[index]
        index += 1
        if value == 0x1B:
            if index < len(octets):
                value = octets[index]
                index += 1
                result.append(escape_decode_dict.get(value, "\u00A0"))
            else:
                result.append("\u00A0")
        elif value in regular_decode_dict:
            result.append(regular_decode_dict[value])
        elif errors == "strict":
            raise UnicodeError("Unrecognized SMS character")
        elif errors == "replace":
            result.append("?")
        elif errors != "ignore":
            raise UnicodeError("Unknown error handling")
    return "".join(result)
