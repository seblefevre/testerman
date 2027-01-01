# -*- coding: utf-8 -*-
"""Python 3 BER codec compatible with the legacy generated ASN.1 modules.

The original Yapasn1 runtime used Python 2 strings for both text and wire
buffers. This implementation keeps wire values as ``bytes`` and textual ASN.1
values (OIDs and string types) as ``str``.
"""

import copy
import io
import traceback


UNIVERSAL_FLAG = 0
APPLICATION_FLAG = 0x40
CONTEXT_FLAG = 0x80
PRIVATE_FLAG = 0xC0
CONS_FLAG = 0x20

ANY_TAG = -1
BOOL_TAG = 0x01
INT_TAG = 0x02
BITSTRING_TAG = 0x03
OCTSTRING_TAG = 0x04
NULL_TAG = 0x05
OID_TAG = 0x06
OBJECTDESCRIPTOR_TAG = 0x07
EXTERNAL_TAG = 0x08
REAL_TAG = 0x09
SEQUENCE_TAG = 0x10
UTF8STRING_TAG = 0x0C
NUMERICSTRING_TAG = 0x12
PRINTABLESTRING_TAG = 0x13
T61STRING_TAG = 0x14
VIDEOTEXSTRING_TAG = 0x15
IA5STRING_TAG = 0x16
GENERALIZEDTIME_TAG = 0x18
GRAPHICSTRING_TAG = 0x19
VISIBLESTRING_TAG = 0x1A
GENERALSTRING_TAG = 0x1B
UNIVERSALSTRING_TAG = 0x1C
BMPSTRING_TAG = 0x1E


class BerDecodingError(Exception):
    pass


class BerEncodingError(Exception):
    pass


def getBacktrace():
    output = io.StringIO()
    traceback.print_exc(None, output)
    value = output.getvalue()
    output.close()
    return value


def _bytes(value):
    if isinstance(value, bytes):
        return value
    if isinstance(value, (bytearray, memoryview)):
        return bytes(value)
    if isinstance(value, str):
        return value.encode("latin1")
    raise TypeError("expected a bytes-like value")


def is_construct(tag):
    flags, _ = tag
    return bool(flags & CONS_FLAG)


def match_tag(first, second):
    same_class = (first[0] & ~CONS_FLAG) == (second[0] & ~CONS_FLAG)
    if first[1] == ANY_TAG or second[1] == ANY_TAG:
        return same_class
    return first[1] == second[1] and same_class


def encode_base128(value):
    if value == 0:
        return b"\x00"
    result = []
    while value:
        value, remainder = divmod(value, 128)
        result.append(remainder | 0x80)
    if result:
        result[0] &= 0x7F
    result.reverse()
    return bytes(result)


def read_base128(buf):
    buf = _bytes(buf)
    value = 0
    offset = 0
    while True:
        if offset >= len(buf):
            raise BerDecodingError("Truncated base-128 value")
        current = buf[offset]
        offset += 1
        value = value * 128 + (current & 0x7F)
        if not current & 0x80:
            return value, offset


def encode_tag_ber(tag, orig_flags=None):
    flags, value = tag
    if orig_flags is not None:
        flags |= orig_flags & CONS_FLAG
    extra = 0
    if value >= 0x1F:
        extra = value
        value = 0x1F
    result = bytes([flags | value])
    if extra:
        result += encode_base128(extra)
    return result


def decode_tag_ber(buf):
    buf = _bytes(buf)
    if not buf:
        raise BerDecodingError("Missing BER tag")
    current = buf[0]
    flags = current & 0xE0
    value = current & 0x1F
    index = 1
    if value == 0x1F:
        value = 0
        while True:
            if index >= len(buf):
                raise BerDecodingError("Truncated high-tag-number form")
            current = buf[index]
            index += 1
            value = (value << 7) | (current & 0x7F)
            if not current & 0x80:
                break
    return (flags, value), index


def tag_str(tag, verbose=True):
    flags, value = tag
    suffix = ""
    if verbose:
        suffix = " (C)" if flags & CONS_FLAG else " (P)"
    labels = {
        UNIVERSAL_FLAG: "UNIVERSAL",
        APPLICATION_FLAG: "APPLICATION",
        CONTEXT_FLAG: "CONTEXT",
        PRIVATE_FLAG: "PRIVATE",
    }
    return "[%s %s%s]" % (labels.get(flags & ~CONS_FLAG, "INVALID"), value, suffix)


def encode_len_ber(length):
    if length < 0:
        raise BerEncodingError("Negative BER length")
    if length < 128:
        return bytes([length])
    result = []
    while length:
        length, remainder = divmod(length, 256)
        result.append(remainder)
    if len(result) >= 0x80:
        raise BerEncodingError("BER length is too large")
    result.append(len(result) | 0x80)
    result.reverse()
    return bytes(result)


def decode_len_ber(buf):
    buf = _bytes(buf)
    if not buf:
        raise BerDecodingError("Missing BER length")
    current = buf[0]
    if current & 0x80:
        count = current & 0x7F
        if count == 0:
            return None, 1
        if len(buf) < 1 + count:
            raise BerDecodingError("Truncated BER length")
        value = 0
        for current in buf[1:1 + count]:
            value = value * 256 + current
        return value, 1 + count
    return current, 1


def extract_bits(value, lo_bit, hi_bit):
    return (value >> lo_bit) & ((1 << (hi_bit - lo_bit + 1)) - 1)


def set_bit(value, bit):
    return value | (1 << bit)


def get_bit(value, bit):
    return value & (1 << bit)


def sgn(value):
    return (value > 0) - (value < 0)


def fulfill_promises(promises):
    """Resolve forward references after generated assignments are complete."""
    seen = set()

    def visit(node):
        if id(node) in seen:
            return
        seen.add(id(node))
        if isinstance(node, Promise):
            node._promise_target = promises[node._promise_name]
            visit(node._promise_target)
            return
        if isinstance(node, SequenceSyntaxNode):
            children = [field[1] for field in node._fields]
        elif isinstance(node, SequenceOfSyntaxNode):
            children = [node._syntaxNode]
        elif isinstance(node, ChoiceSyntaxNode):
            children = [choice[1] for choice in node._choices]
        else:
            children = []
        for child in children:
            visit(child)

    for node in promises.values():
        visit(node)


class Promise:
    """Lazy forward reference used by generated recursive declarations."""

    def __init__(self, name):
        self._promise_name = name
        self._promise_target = None
        self._implicit_tag = None
        self._explicit_tag = None

    def _resolve(self):
        if self._promise_target is None:
            raise BerEncodingError("Unresolved ASN.1 forward reference %s" % self._promise_name)
        return self._promise_target

    def set_implicit_tag(self, tag):
        self._implicit_tag = tag

    def set_explicit_tag(self, tag):
        self._explicit_tag = tag

    def fulfill_promises(self, promises):
        fulfill_promises(promises)

    def __str__(self):
        if self._promise_target is None:
            return "Promise(%s)" % self._promise_name
        return str(self._promise_target)

    def match_tag(self, tag):
        if self._explicit_tag is not None:
            return match_tag(self._explicit_tag, tag)
        if self._implicit_tag is not None:
            return match_tag(self._implicit_tag, tag)
        return self._resolve().match_tag(tag)

    def _tagged_target(self):
        target = copy.copy(self._resolve())
        if self._implicit_tag is not None:
            target.set_implicit_tag(self._implicit_tag)
        if self._explicit_tag is not None:
            target.set_explicit_tag(self._explicit_tag)
        return target

    def encode_ber(self, content, context):
        return self._tagged_target().encode_ber(content, context)

    def decode_ber(self, tag, buf, context):
        return self._tagged_target().decode_ber(tag, buf, context)

    def extract_element(self, buf):
        return self._resolve().extract_element(buf)

    def value_from_str(self, value):
        return self._resolve().value_from_str(value)


class SyntaxNode:
    def __init__(self, base_tag, name=None):
        self._base_tag = base_tag
        self._implicit_tag = None
        self._explicit_tag = None
        self._name = name

    def __str__(self):
        name = self._name or self.__class__.__name__
        if self._name:
            name = "%s (%s)" % (name, self.__class__.__name__)
        if self._implicit_tag:
            return "%s [%s IMPLICIT]" % (name, tag_str(self._implicit_tag))
        if self._explicit_tag:
            return "%s [%s EXPLICIT]" % (name, tag_str(self._explicit_tag))
        return "%s %s" % (name, tag_str(self._base_tag))

    def set_implicit_tag(self, tag):
        flags, value = tag
        if self._base_tag[0] & CONS_FLAG:
            flags |= CONS_FLAG
        self._implicit_tag = (flags, value)
        self._explicit_tag = None

    def set_explicit_tag(self, tag):
        flags, value = tag
        self._explicit_tag = (flags | CONS_FLAG, value)
        self._implicit_tag = None

    def encode_ber(self, content, context):
        encoded = self.encode_content_ber(content, context)
        encoded = _bytes(encoded)
        tag = self._implicit_tag or self._base_tag
        result = encode_tag_ber(tag) + encode_len_ber(len(encoded)) + encoded
        if self._explicit_tag:
            result = encode_tag_ber(self._explicit_tag) + encode_len_ber(len(result)) + result
        return result

    def match_tag(self, tag):
        if self._explicit_tag:
            return match_tag(self._explicit_tag, tag)
        if self._implicit_tag:
            return match_tag(self._implicit_tag, tag)
        return match_tag(self._base_tag, tag)

    def extract_element(self, buf):
        buf = _bytes(buf)
        tag, tag_bytes = decode_tag_ber(buf)
        buf = buf[tag_bytes:]
        length, length_bytes = decode_len_ber(buf)
        content = buf[length_bytes:]
        if length is None:
            end = content.find(b"\x00\x00")
            if end < 0:
                raise BerDecodingError("No End-Of-Content in indefinite-length value")
            content = content[:end]
            length_bytes += 2
        elif length > len(content):
            raise BerDecodingError(
                "Missing bytes when decoding tag %s: expected %s, available %s"
                % (tag_str(tag), length, len(content))
            )
        else:
            content = content[:length]
        return tag, content, tag_bytes + length_bytes + len(content)

    def decode_ber(self, tag, buf, context):
        buf = _bytes(buf)
        if self._explicit_tag:
            tag, content, _ = self.extract_element(buf)
            if not match_tag(tag, self._base_tag):
                raise BerDecodingError(
                    "%s: expected base tag %s, got %s"
                    % (self, tag_str(self._base_tag), tag_str(tag))
                )
        else:
            content = buf
        return self.decode_content_ber(tag, content, context)

    def encode_content_ber(self, content, context):
        raise BerEncodingError("%s: Content encoding not implemented" % self)

    def decode_content_ber(self, tag, buf, context):
        raise BerDecodingError("%s: Content decoding not implemented" % self)

    def value_from_str(self, value):
        return None

    def fulfill_promises(self, promises):
        """Compatibility with the legacy generated fulfillment call."""
        fulfill_promises(promises)


class BooleanSyntaxNode(SyntaxNode):
    def __init__(self):
        super().__init__((UNIVERSAL_FLAG, BOOL_TAG))

    def decode_content_ber(self, tag, buf, context):
        if len(buf) != 1:
            raise BerDecodingError("Invalid boolean encoding")
        return bool(buf[0])

    def encode_content_ber(self, content, context):
        return b"\xff" if content else b"\x00"

    def value_from_str(self, value):
        return value.lower() != "false"


class IntegerSyntaxNode(SyntaxNode):
    def __init__(self, range_constraint=None):
        super().__init__((UNIVERSAL_FLAG, INT_TAG))
        self._range_constraint = range_constraint

    def _match_constraint(self, value):
        if not self._range_constraint:
            return True
        minimum, maximum = self._range_constraint
        return ((minimum is None or value >= minimum) and
                (maximum is None or value <= maximum))

    def decode_content_ber(self, tag, buf, context):
        if not buf:
            raise BerDecodingError("Empty BER integer")
        value = int.from_bytes(buf, "big", signed=True)
        if not self._match_constraint(value):
            minimum, maximum = self._range_constraint
            raise BerDecodingError(
                "%s: integer %s violates constraint [%s..%s]"
                % (self, value, minimum, maximum)
            )
        return value

    def encode_content_ber(self, content, context):
        if not isinstance(content, int) or isinstance(content, bool):
            raise BerEncodingError("%s: Expected an integer" % self)
        if not self._match_constraint(content):
            minimum, maximum = self._range_constraint
            raise BerEncodingError(
                "%s: integer %s violates constraint [%s..%s]"
                % (self, content, minimum, maximum)
            )
        length = max(1, (content.bit_length() + 8) // 8)
        while True:
            try:
                encoded = content.to_bytes(length, "big", signed=True)
            except OverflowError:
                length += 1
                continue
            if length > 1:
                redundant_positive = encoded[0] == 0x00 and not encoded[1] & 0x80
                redundant_negative = encoded[0] == 0xFF and encoded[1] & 0x80
                if redundant_positive or redundant_negative:
                    length -= 1
                    continue
            return encoded

    def value_from_str(self, value):
        return int(value)


class EnumeratedSyntaxNode(IntegerSyntaxNode):
    def __init__(self):
        super().__init__()
        self._values = {}

    def addValue(self, name, value):
        self._values[name] = value

    def decode_content_ber(self, tag, buf, context):
        value = super().decode_content_ber(tag, buf, context)
        return next((name for name, number in self._values.items() if number == value), value)

    def encode_content_ber(self, content, context):
        if isinstance(content, str):
            if content not in self._values:
                raise BerEncodingError("%s: Invalid enum %s" % (self, content))
            content = self._values[content]
        elif not isinstance(content, int) or isinstance(content, bool):
            raise BerEncodingError("%s: Invalid enum value" % self)
        return super().encode_content_ber(content, context)


class RealSyntaxNode(SyntaxNode):
    def __init__(self):
        super().__init__((UNIVERSAL_FLAG, REAL_TAG))

    def decode_content_ber(self, tag, buf, context):
        return buf

    def encode_content_ber(self, content, context):
        return content

    def value_from_str(self, value):
        return float(value)


class BitstringSyntaxNode(SyntaxNode):
    def __init__(self):
        super().__init__((UNIVERSAL_FLAG, BITSTRING_TAG))
        self._bitmap_by_bit = {}
        self._bitmap_by_name = {}

    def addBitmap(self, name, bit):
        self._bitmap_by_bit[bit] = name
        self._bitmap_by_name[name] = bit

    def decode_content_ber(self, tag, buf, context):
        if is_construct(tag):
            raise BerDecodingError("Constructed BIT STRING decoding is not implemented")
        if not buf:
            raise BerDecodingError("Empty BIT STRING")
        trailing_bits = buf[0] & 0x7F
        if trailing_bits > 7 or trailing_bits > (len(buf) - 1) * 8:
            raise BerDecodingError("Invalid BIT STRING padding")
        bit_count = (len(buf) - 1) * 8 - trailing_bits
        result = {}
        current_bit = 0
        for byte in buf[1:]:
            for bit in range(8):
                if current_bit >= bit_count:
                    break
                name = self._bitmap_by_bit.get(current_bit)
                current_bit += 1
                if name is not None:
                    result[name] = bool(byte & (0x80 >> bit))
            if current_bit >= bit_count:
                break
        return result

    def encode_content_ber(self, content, context):
        if not self._bitmap_by_bit:
            return b"\x00"
        bit_count = max(self._bitmap_by_bit) + 1
        byte_count = (bit_count + 7) // 8
        unused_bits = byte_count * 8 - bit_count
        result = bytearray([unused_bits])
        result.extend(b"\x00" * byte_count)
        for name, value in content.items():
            if name not in self._bitmap_by_name:
                raise BerEncodingError("%s: Invalid bit string name '%s'" % (self, name))
            if value:
                bit = self._bitmap_by_name[name]
                byte, offset = divmod(bit, 8)
                result[1 + byte] |= 0x80 >> offset
        return bytes(result)

    def value_from_str(self, value):
        return {name.strip(): True for name in value.split(",")}


class OctetstringSyntaxNode(SyntaxNode):
    def __init__(self, base_tag=(UNIVERSAL_FLAG, OCTSTRING_TAG), length_constraint=None):
        super().__init__(base_tag)
        self._length_constraint = length_constraint

    def decode_content_ber(self, tag, buf, context):
        if is_construct(tag):
            result = []
            while buf:
                child_tag, element, length = self.extract_element(buf)
                buf = buf[length:]
                result.append(self.decode_content_ber(child_tag, element, context))
            return b"".join(result)
        return self.from_buf(buf)

    def encode_content_ber(self, content, context):
        if isinstance(content, str):
            content = content.encode("latin1")
        if not isinstance(content, (bytes, bytearray, memoryview)):
            raise BerEncodingError("%s: invalid value to encode, expected bytes" % self)
        return self.to_buf(bytes(content))

    def from_buf(self, buf):
        return buf

    def to_buf(self, content):
        return content

    def value_from_str(self, value):
        return value


class IA5StringSyntaxNode(OctetstringSyntaxNode):
    def __init__(self, length_constraint=None):
        super().__init__((UNIVERSAL_FLAG, IA5STRING_TAG), length_constraint)

    def from_buf(self, buf):
        return buf.decode("ascii")

    def to_buf(self, content):
        return content.encode("ascii") if isinstance(content, str) else content


class VisibleStringSyntaxNode(OctetstringSyntaxNode):
    def __init__(self, length_constraint=None):
        super().__init__((UNIVERSAL_FLAG, VISIBLESTRING_TAG), length_constraint)

    def from_buf(self, buf):
        return buf.decode("ascii")

    def to_buf(self, content):
        return content.encode("ascii") if isinstance(content, str) else content


class NullSyntaxNode(SyntaxNode):
    def __init__(self):
        super().__init__((UNIVERSAL_FLAG, NULL_TAG))

    def decode_content_ber(self, tag, buf, context):
        if buf:
            raise BerDecodingError("%s: non-empty content for NULL value" % self)
        return None

    def encode_content_ber(self, content, context):
        return b""


class SequenceSyntaxNode(SyntaxNode):
    def __init__(self, name):
        super().__init__((UNIVERSAL_FLAG | CONS_FLAG, SEQUENCE_TAG), name=name)
        self._fields = []

    def addField(self, name, syntaxNode, optional=False, default=None):
        default_value = None
        if default is not None:
            default_value = syntaxNode.value_from_str(default)
        self._fields.append((name, syntaxNode, optional, default_value))

    def decode_content_ber(self, tag, buf, context):
        result = {}
        last_field_index = 0
        while buf:
            child_tag, content, consumed = self.extract_element(buf)
            buf = buf[consumed:]
            found = False
            for index, (name, syntax, _, _) in enumerate(self._fields[last_field_index:]):
                if syntax.match_tag(child_tag):
                    result[name] = syntax.decode_ber(child_tag, content, context)
                    last_field_index += index + 1
                    found = True
                    break
            if not found:
                # Unknown fields are ignored, matching the legacy runtime.
                continue
        for name, _, optional, default in self._fields:
            if name not in result:
                if not optional:
                    raise BerDecodingError("%s: Missing mandatory field '%s'" % (self, name))
                if default is not None:
                    result[name] = default
        return result

    def encode_content_ber(self, content, context):
        if not isinstance(content, dict):
            raise BerEncodingError("%s: invalid content, expected a dict" % self)
        result = []
        for name, syntax, optional, _ in self._fields:
            if name in content:
                try:
                    result.append(syntax.encode_ber(content[name], context))
                except Exception as exc:
                    raise BerEncodingError(
                        "%s: unable to encode field '%s': %s" % (self, name, exc)
                    ) from exc
            elif not optional:
                raise BerEncodingError("%s: missing mandatory field '%s'" % (self, name))
        return b"".join(result)


class SequenceOfSyntaxNode(SyntaxNode):
    def __init__(self, syntaxNode):
        super().__init__((UNIVERSAL_FLAG | CONS_FLAG, SEQUENCE_TAG))
        self._syntaxNode = syntaxNode

    def decode_content_ber(self, tag, buf, context):
        result = []
        while buf:
            child_tag, content, consumed = self.extract_element(buf)
            buf = buf[consumed:]
            if not self._syntaxNode.match_tag(child_tag):
                raise BerDecodingError("%s: invalid element in SEQUENCE OF" % self)
            result.append(self._syntaxNode.decode_ber(child_tag, content, context))
        return result

    def encode_content_ber(self, content, context):
        if not isinstance(content, list):
            raise BerEncodingError("%s: invalid content, expected a list" % self)
        return b"".join(self._syntaxNode.encode_ber(item, context) for item in content)


class ChoiceSyntaxNode(SyntaxNode):
    def __init__(self, name=None):
        super().__init__((0, ANY_TAG), name=name)
        self._choices = []

    def addChoice(self, name, syntaxNode):
        self._choices.append((name, syntaxNode))

    def match_tag(self, tag):
        if self._explicit_tag:
            return match_tag(self._explicit_tag, tag)
        return any(syntax.match_tag(tag) for _, syntax in self._choices)

    def set_implicit_tag(self, tag):
        return self.set_explicit_tag(tag)

    def decode_content_ber(self, tag, buf, context):
        for name, syntax in self._choices:
            if syntax.match_tag(tag):
                return name, syntax.decode_ber(tag, buf, context)
        raise BerDecodingError("%s: Unsupported tag %s in choice" % (self, tag_str(tag)))

    def encode_ber(self, content, context):
        if not isinstance(content, tuple) or len(content) != 2:
            raise BerEncodingError("%s: Invalid value, expecting a choice tuple" % self)
        name, value = content
        for choice_name, syntax in self._choices:
            if name == choice_name:
                encoded = syntax.encode_ber(value, context)
                if self._explicit_tag:
                    return encode_tag_ber(self._explicit_tag) + encode_len_ber(len(encoded)) + encoded
                return encoded
        raise BerEncodingError("%s: Invalid choice %s" % (self, name))


class ObjectIdentifierSyntaxNode(SyntaxNode):
    def __init__(self):
        super().__init__((UNIVERSAL_FLAG, OID_TAG))

    def encode_content_ber(self, content, context):
        if not isinstance(content, str):
            raise BerEncodingError("%s: Invalid OID format, expecting a string" % self)
        try:
            identifiers = [int(part) for part in content.split(".")]
        except ValueError as exc:
            raise BerEncodingError("%s: Invalid OID format" % self) from exc
        if len(identifiers) < 2 or not 0 <= identifiers[0] <= 2:
            raise BerEncodingError("%s: Invalid OID format" % self)
        first = 40 * identifiers[0] + identifiers[1]
        result = bytearray()
        if first < 128:
            result.append(first)
        else:
            result.extend(encode_base128(first))
        for value in identifiers[2:]:
            result.extend(encode_base128(value))
        return bytes(result)

    def decode_content_ber(self, tag, buf, context):
        if not buf:
            raise BerDecodingError("Empty object identifier")
        first, consumed = read_base128(buf)
        if first < 40:
            identifiers = [0, first]
        elif first < 80:
            identifiers = [1, first - 40]
        else:
            identifiers = [2, first - 80]
        offset = consumed
        while offset < len(buf):
            value, consumed = read_base128(buf[offset:])
            identifiers.append(value)
            offset += consumed
        return ".".join(str(value) for value in identifiers)


class ObjectDescriptorSyntaxNode(SyntaxNode):
    def __init__(self):
        super().__init__((UNIVERSAL_FLAG, OBJECTDESCRIPTOR_TAG))


class AnySyntaxNode(SyntaxNode):
    def __init__(self):
        super().__init__((UNIVERSAL_FLAG, ANY_TAG))

    def decode_ber(self, tag, buf, context):
        buf = _bytes(buf)
        if not self._explicit_tag:
            return encode_tag_ber(tag) + encode_len_ber(len(buf)) + buf
        return buf

    def encode_ber(self, content, context):
        content = _bytes(content)
        if self._explicit_tag:
            return encode_tag_ber(self._explicit_tag) + encode_len_ber(len(content)) + content
        return content


class ExternalSyntaxNode(SequenceSyntaxNode):
    def __init__(self):
        super().__init__(name="EXTERNAL")
        self._base_tag = (UNIVERSAL_FLAG | CONS_FLAG, EXTERNAL_TAG)
        self.addField("direct-reference", ObjectIdentifierSyntaxNode(), True)
        self.addField("indirect-reference", IntegerSyntaxNode(), True)
        encoding = ChoiceSyntaxNode(name="Encoding")
        any_node = AnySyntaxNode()
        any_node.set_explicit_tag((CONTEXT_FLAG, 0))
        encoding.addChoice("single-ASN1-type", any_node)
        octets = OctetstringSyntaxNode()
        octets.set_explicit_tag((CONTEXT_FLAG, 1))
        encoding.addChoice("octet-aligned", octets)
        bits = BitstringSyntaxNode()
        bits.set_explicit_tag((CONTEXT_FLAG, 2))
        encoding.addChoice("arbitraty", bits)
        self.addField("encoding", encoding, True)


def encode(syntax, content):
    return syntax.encode_ber(content, None)


def decode(syntax, buf):
    tag, content, _ = syntax.extract_element(buf)
    if not syntax.match_tag(tag):
        raise BerDecodingError("The root PDU is incorrect, mismatching tags")
    return syntax.decode_ber(tag, content, None)


def EXPLICIT(value, cls=CONTEXT_FLAG):
    return True, cls, value


def IMPLICIT(value, cls=CONTEXT_FLAG):
    return False, cls, value


def TYPE(tag, syntaxNode):
    if isinstance(syntaxNode, Promise):
        # A resolved promise can point back into its own syntax graph.  Copy
        # only the proxy so tagging never recursively deep-copies that graph.
        result = copy.copy(syntaxNode)
    else:
        result = copy.deepcopy(syntaxNode)
    explicit, flags, value = tag
    if explicit:
        result.set_explicit_tag((flags, value))
    else:
        result.set_implicit_tag((flags, value))
    return result


def SEQUENCE(seq, seq_name):
    result = SequenceSyntaxNode(name=seq_name)
    for name, _, syntaxNode, optional, default in seq:
        result.addField(name, syntaxNode, optional, default)
    return result


def INTEGER_class(unknown, range_min, range_max):
    return IntegerSyntaxNode(range_constraint=(range_min, range_max))


def SEQUENCE_OF(syntaxNode):
    return SequenceOfSyntaxNode(syntaxNode)


def SET(seq, seq_name):
    return SEQUENCE(seq, seq_name)


def SET_OF(syntaxNode):
    return SEQUENCE_OF(syntaxNode)


def CHOICE(choices):
    result = ChoiceSyntaxNode()
    for name, tag, syntaxNode in choices:
        result.addChoice(name, TYPE(tag, syntaxNode) if tag is not None else syntaxNode)
    return result


def ENUM(values):
    result = EnumeratedSyntaxNode()
    for name, value in values.items():
        result.addValue(name, value)
    return result


def BITSTRING_class(bits, a, b):
    result = BitstringSyntaxNode()
    for name, bit in bits:
        result.addBitmap(name, bit)
    return result


OBJECT_IDENTIFIER = ObjectIdentifierSyntaxNode()
INTEGER = IntegerSyntaxNode()
OCTSTRING = OctetstringSyntaxNode()
NULL = NullSyntaxNode()
BOOLEAN = BooleanSyntaxNode()
BITSTRING = BitstringSyntaxNode()
ANY = AnySyntaxNode()
EXTERNAL = ExternalSyntaxNode()
VisibleString = VisibleStringSyntaxNode()
NumericString = VisibleStringSyntaxNode()
ObjectDescriptor = ObjectDescriptorSyntaxNode()
