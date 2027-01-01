"""Standalone conversion of legacy ATS sources to the Python 3 ATS profile.

The converter deliberately has no dependency on the job manager or REST API. It
handles one source file: XML metadata is replaced by JSON metadata and the
Python 2 constructs used by legacy ATS sources are translated to Python 3.
Imported modules and TTCN-3 API semantics are outside its scope.
"""

from __future__ import annotations

import ast
import io
import json
import re
import tokenize
import xml.etree.ElementTree as ET
from typing import Iterable, Optional


class AtsConversionError(ValueError):
    """Raised when an ATS cannot be converted to the Python 3 profile."""


_METADATA_BLOCK = re.compile(
    r"^[ \t]*#[ \t]*__METADATA__BEGIN__[ \t]*\r?\n"
    r"(.*?)"
    r"^[ \t]*#[ \t]*__METADATA__END__[ \t]*",
    re.MULTILINE | re.DOTALL,
)

# Python 2 spellings which have direct Python 3 equivalents.
_BUILTIN_NAMES = {
    "basestring": "str",
    "long": "int",
    "raw_input": "input",
    "unicode": "str",
    "xrange": "range",
}
_ITERATOR_METHODS = {
    "iteritems": "items",
    "iterkeys": "keys",
    "itervalues": "values",
    "viewitems": "items",
    "viewkeys": "keys",
    "viewvalues": "values",
}


def _line_offsets(source: str) -> list[int]:
    offsets = [0]
    for line in source.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    return offsets


def _source_slice(source: str, start: tuple[int, int], end: tuple[int, int]) -> str:
    offsets = _line_offsets(source)
    start_offset = offsets[start[0] - 1] + start[1]
    end_offset = offsets[end[0] - 1] + end[1]
    return source[start_offset:end_offset]


def _apply_edits(source: str, edits: Iterable[tuple[tuple[int, int], tuple[int, int], str]]) -> str:
    """Apply non-overlapping token-position edits to source."""
    offsets = _line_offsets(source)

    def absolute(position: tuple[int, int]) -> int:
        row, column = position
        return offsets[row - 1] + column

    positioned = [
        (absolute(start), absolute(end), replacement) for start, end, replacement in edits
    ]
    for start, end, replacement in sorted(
        positioned, key=lambda edit: (edit[0], edit[1]), reverse=True
    ):
        source = source[:start] + replacement + source[end:]
    return source


def _tokens(source: str) -> list[tokenize.TokenInfo]:
    return list(tokenize.generate_tokens(io.StringIO(source).readline))


def _next_code(tokens: list[tokenize.TokenInfo], index: int) -> int:
    ignored = {
        tokenize.COMMENT,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.NL,
    }
    while index < len(tokens) and tokens[index].type in ignored:
        index += 1
    return index


def _statement_start(tokens: list[tokenize.TokenInfo], index: int) -> bool:
    previous = index - 1
    while previous >= 0 and tokens[previous].type in {
        tokenize.COMMENT,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.NL,
    }:
        previous -= 1
    if previous < 0:
        return True
    token = tokens[previous]
    return token.type == tokenize.NEWLINE or token.string in {";", ":"}


def _statement_end(tokens: list[tokenize.TokenInfo], index: int) -> int:
    """Find the newline, comment, semicolon, or EOF ending a statement."""
    depth = 0
    for current in range(index + 1, len(tokens)):
        token = tokens[current]
        if token.string in {"(", "[", "{"}:
            depth += 1
        elif token.string in {")", "]", "}"}:
            depth = max(0, depth - 1)
        if depth == 0 and (
            token.type in {tokenize.NEWLINE, tokenize.NL, tokenize.ENDMARKER}
            or token.type == tokenize.COMMENT
            or token.string == ";"
        ):
            return current
    return len(tokens) - 1


def _top_level_indices(
    tokens: list[tokenize.TokenInfo], start: int, end: int, value: str
) -> list[int]:
    result = []
    depth = 0
    for current in range(start, end):
        token = tokens[current]
        if token.string in {"(", "[", "{"}:
            depth += 1
        elif token.string in {")", "]", "}"}:
            depth = max(0, depth - 1)
        elif depth == 0 and token.string == value:
            result.append(current)
    return result


def _last_code_index(tokens: list[tokenize.TokenInfo], start: int, end: int) -> int:
    for current in range(end - 1, start - 1, -1):
        if tokens[current].type not in {
            tokenize.COMMENT,
            tokenize.NL,
            tokenize.NEWLINE,
            tokenize.INDENT,
            tokenize.DEDENT,
        }:
            return current
    return start


def _convert_backticks(source: str) -> str:
    tokens = _tokens(source)
    edits = []
    openings = []
    for index, token in enumerate(tokens):
        if token.type == tokenize.OP and token.string == "`":
            if openings:
                opening = openings.pop()
                edits.append((tokens[opening].start, tokens[opening].end, "repr("))
                edits.append((token.start, token.end, ")"))
            else:
                openings.append(index)
    return _apply_edits(source, edits)


def _print_replacement(
    source: str,
    tokens: list[tokenize.TokenInfo],
    start: int,
    end: int,
) -> Optional[str]:
    next_index = start + 1
    while next_index <= end and tokens[next_index].type in {
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.NL,
    }:
        next_index += 1
    if next_index <= end and tokens[next_index].type == tokenize.COMMENT:
        return "print()"
    next_index = _next_code(tokens, start + 1)
    if next_index >= end:
        return None
    if tokens[next_index].string == "(":
        depth = 0
        closing = None
        for current in range(next_index, end):
            if tokens[current].string == "(":
                depth += 1
            elif tokens[current].string == ")":
                depth -= 1
                if depth == 0:
                    closing = current
                    break
        if closing is None:
            return None
        inner_commas = _top_level_indices(tokens, next_index + 1, closing, ",")
        inner_text = _source_slice(source, tokens[next_index].end, tokens[closing].start).strip()
        if inner_text and not inner_commas:
            return None
    if (
        tokens[next_index].type
        in {
            tokenize.NEWLINE,
            tokenize.NL,
            tokenize.COMMENT,
            tokenize.ENDMARKER,
        }
        or tokens[next_index].string == ";"
    ):
        return "print()"

    redirects = _top_level_indices(tokens, start + 1, end, ">>")
    commas = _top_level_indices(tokens, start + 1, end, ",")
    trailing_comma = False
    last = _last_code_index(tokens, start + 1, end)
    if last >= start + 1 and tokens[last].string == ",":
        trailing_comma = True
        commas = [index for index in commas if index != last]

    parts = []
    if redirects:
        redirect = redirects[0]
        stream_comma = next((index for index in commas if index > redirect), None)
        stream_end = stream_comma if stream_comma is not None else end
        stream = _source_slice(source, tokens[redirect].end, tokens[stream_end].start).strip()
        if stream_comma is not None:
            args_start = stream_comma + 1
            args = _source_slice(source, tokens[args_start].start, tokens[end].start).strip()
            if trailing_comma and args.endswith(","):
                args = args[:-1].rstrip()
            if args:
                parts.append(args)
        if stream:
            parts.append(f"file={stream}")
    else:
        args = _source_slice(source, tokens[next_index].start, tokens[end].start).strip()
        if trailing_comma:
            args = args[:-1].rstrip() if args.endswith(",") else args
        if args:
            parts.append(args)

    if trailing_comma:
        parts.append("end=' '")
    return "print(" + ", ".join(parts) + ")"


def _raise_replacement(
    source: str,
    tokens: list[tokenize.TokenInfo],
    start: int,
    end: int,
) -> Optional[str]:
    commas = _top_level_indices(tokens, start + 1, end, ",")
    if not commas:
        return None
    first = commas[0]
    exception = _source_slice(source, tokens[start + 1].start, tokens[first].start).strip()
    if len(commas) == 1:
        value = _source_slice(source, tokens[first].end, tokens[end].start).strip()
        return f"raise {exception}({value})"
    second = commas[1]
    value = _source_slice(source, tokens[first].end, tokens[second].start).strip()
    traceback = _source_slice(source, tokens[second].end, tokens[end].start).strip()
    return f"raise {exception}({value}).with_traceback({traceback})"


def _exec_replacement(
    source: str,
    tokens: list[tokenize.TokenInfo],
    start: int,
    end: int,
) -> Optional[str]:
    next_index = _next_code(tokens, start + 1)
    if next_index >= end or tokens[next_index].string == "(":
        return None
    in_indices = [
        index
        for index in range(next_index, end)
        if tokens[index].type == tokenize.NAME and tokens[index].string == "in"
    ]
    if in_indices:
        in_index = in_indices[0]
        code = _source_slice(source, tokens[next_index].start, tokens[in_index].start).strip()
        namespaces = _source_slice(source, tokens[in_index].end, tokens[end].start).strip()
        return f"exec({code}, {namespaces})"
    code = _source_slice(source, tokens[next_index].start, tokens[end].start).strip()
    return f"exec({code})"


def _convert_statements(source: str) -> str:
    tokens = _tokens(source)
    edits = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if not (
            token.type == tokenize.NAME
            and token.string in {"print", "except", "raise", "exec"}
            and _statement_start(tokens, index)
        ):
            index += 1
            continue

        if token.string == "except":
            end = _statement_end(tokens, index)
            colon_indices = _top_level_indices(tokens, index + 1, end, ":")
            header_end = colon_indices[0] if colon_indices else end
            commas = _top_level_indices(tokens, index + 1, header_end, ",")
            if commas:
                comma = tokens[commas[0]]
                edits.append((comma.start, comma.end, " as"))
            index += 1
            continue

        end = _statement_end(tokens, index)
        if token.string == "print":
            replacement = _print_replacement(source, tokens, index, end)
        elif token.string == "raise":
            replacement = _raise_replacement(source, tokens, index, end)
        else:
            replacement = _exec_replacement(source, tokens, index, end)
        if replacement is not None:
            replacement_end = tokens[end].start
            if tokens[end].type == tokenize.COMMENT:
                previous = end - 1
                while previous > index and tokens[previous].type in {
                    tokenize.COMMENT,
                    tokenize.NL,
                    tokenize.NEWLINE,
                }:
                    previous -= 1
                replacement_end = tokens[previous].end
            edits.append((token.start, replacement_end, replacement))
            index = end
        else:
            index += 1
    return _apply_edits(source, edits)


def _normalize_number(value: str) -> str:
    if re.fullmatch(r"0[0-7]+", value):
        return "0o" + value[1:]
    return value


def _has_binary_escape(value: str) -> bool:
    for match in re.finditer(r"\\+", value):
        slashes = match.group(0)
        if len(slashes) % 2 == 0:
            continue
        following = value[match.end() :]
        if re.match(r"x[0-9a-fA-F]{2}", following) or re.match(r"[0-7]", following):
            return True
    return False


def _convert_tokens(source: str) -> str:
    tokens = _tokens(source)
    edits = []
    long_numbers = {
        index - 1
        for index, token in enumerate(tokens)
        if token.type == tokenize.NAME
        and token.string in {"l", "L"}
        and index > 0
        and tokens[index - 1].type == tokenize.NUMBER
        and tokens[index - 1].end == token.start
    }
    for index, token in enumerate(tokens):
        if token.type == tokenize.OP and token.string == "<>":
            edits.append((token.start, token.end, "!="))
        elif token.type == tokenize.NAME and token.string in {"l", "L"}:
            previous = tokens[index - 1] if index else None
            if (
                previous is not None
                and previous.type == tokenize.NUMBER
                and previous.end == token.start
            ):
                long_numbers.add(index - 1)
                edits.append((previous.start, token.end, _normalize_number(previous.string)))
        elif token.type == tokenize.NUMBER and index not in long_numbers:
            normalized = _normalize_number(token.string)
            if normalized != token.string:
                edits.append((token.start, token.end, normalized))
        elif token.type == tokenize.NAME:
            previous = tokens[index - 1] if index else None
            is_attribute = previous is not None and previous.string == "."
            if is_attribute and token.string in _ITERATOR_METHODS:
                edits.append((token.start, token.end, _ITERATOR_METHODS[token.string]))
            elif not is_attribute and token.string in _BUILTIN_NAMES:
                edits.append((token.start, token.end, _BUILTIN_NAMES[token.string]))
        elif token.type == tokenize.STRING:
            prefix = re.match(r"(?i)^([a-z]*)", token.string)
            prefix_text = prefix.group(1).lower() if prefix else ""
            if (
                "b" not in prefix_text
                and "u" not in prefix_text
                and "f" not in prefix_text
                and _has_binary_escape(token.string)
            ):
                edits.append((token.start, token.start, "b"))
    return _apply_edits(source, edits)


def _expand_indentation(source: str) -> str:
    """Expand code indentation without changing multiline string contents."""
    if "\t" not in source:
        return source
    try:
        tokens = _tokens(source)
    except (tokenize.TokenError, IndentationError):
        return source
    multiline_string_lines = set()
    for token in tokens:
        if token.type == tokenize.STRING and token.end[0] > token.start[0]:
            multiline_string_lines.update(range(token.start[0] + 1, token.end[0] + 1))
    lines = source.splitlines(keepends=True)
    for index, line in enumerate(lines, start=1):
        if index in multiline_string_lines:
            continue
        match = re.match(r"[ \t]*", line)
        whitespace = match.group(0)
        lines[index - 1] = whitespace.expandtabs(4) + line[len(whitespace) :]
    return "".join(lines)


def _convert_python2(source: str) -> str:
    # Python 3's tokenizer rejects ur'...' before it can be rewritten. This is
    # the only legacy prefix which needs a pre-tokenization pass.
    try:
        _tokens(source)
    except tokenize.TokenError:
        source = re.sub(r"(?i)(?<!\w)ur(?=['\"])", "r", source)
    source = _convert_backticks(source)
    source = _convert_statements(source)
    source = _convert_tokens(source)
    return _expand_indentation(source)


def _xml_text(element: Optional[ET.Element]) -> str:
    if element is None:
        return ""
    return "".join(element.itertext())


def _typed_default(value: str, parameter_type: str):
    if parameter_type == "boolean":
        return value.strip().lower() in {"true", "1", "yes", "on"}
    if parameter_type == "integer":
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0
    if parameter_type == "float":
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0
    return value


def _prerequisites(element: Optional[ET.Element]) -> list[str]:
    if element is None:
        return []
    children = list(element)
    if children:
        return [
            value
            for value in (child.get("name") or _xml_text(child) for child in children)
            if value
        ]
    text = _xml_text(element)
    return [text] if text else []


def _parse_legacy_metadata(xml_source: str) -> dict:
    try:
        root = ET.fromstring(xml_source)
    except (ET.ParseError, ValueError) as error:
        raise AtsConversionError(
            f"Input ATS is not a legacy ATS (invalid XML metadata): {error}"
        ) from error
    if root.tag != "metadata" or root.get("version") != "1.0":
        raise AtsConversionError(
            "Input ATS is not a legacy ATS (expected XML metadata version 1.0)."
        )

    parameters = {}
    for parameter in root.findall("./parameters/parameter"):
        name = parameter.get("name")
        if not name:
            continue
        parameter_type = parameter.get("type", "string")
        if parameter_type not in {"boolean", "integer", "string", "float"}:
            parameter_type = "string"
        parameters[name] = {
            "default": _typed_default(parameter.get("default", ""), parameter_type),
            "type": parameter_type,
            "description": _xml_text(parameter),
        }

    groups = [group.get("name") for group in root.findall("./groups/group") if group.get("name")]
    return {
        "description": _xml_text(root.find("description")),
        "ats_profile": "python3",
        "prerequisites": _prerequisites(root.find("prerequisites")),
        "parameters": parameters,
        "groups": groups,
    }


def _metadata_block(metadata: dict) -> str:
    json_source = json.dumps(metadata, indent=2, ensure_ascii=False)
    commented_json = "\n".join("# " + line for line in json_source.splitlines())
    return "# __METADATA__BEGIN__\n" + commented_json + "\n# __METADATA__END__"


class AtsConverter:
    """Convert one legacy ATS source file to a Python 3 profile ATS."""

    def convert(self, ats_source: str) -> str:
        if not isinstance(ats_source, str) or not ats_source.strip():
            raise AtsConversionError("Input ATS is empty or is not a legacy ATS.")
        match = _METADATA_BLOCK.search(ats_source)
        if match is None:
            raise AtsConversionError("Input ATS is not a legacy ATS (missing XML metadata block).")

        xml_lines = []
        for line in match.group(1).splitlines():
            stripped = line.lstrip()
            if not stripped.startswith("#"):
                continue
            content = stripped[1:]
            if content.startswith(" "):
                content = content[1:]
            xml_lines.append(content)
        metadata = _parse_legacy_metadata("\n".join(xml_lines))

        prefix = ats_source[: match.start()]
        suffix = ats_source[match.end() :]
        try:
            converted = (
                _convert_python2(prefix) + _metadata_block(metadata) + _convert_python2(suffix)
            )
            ast.parse(converted)
        except (SyntaxError, tokenize.TokenError, IndentationError) as error:
            raise AtsConversionError(
                f"Could not convert legacy ATS to Python 3: {error}"
            ) from error
        return converted

    def convert_legacy_to_python3(self, ats_source: str) -> str:
        """Named alias for callers that prefer an explicit conversion method."""
        return self.convert(ats_source)


def convert_legacy_to_python3(ats_source: str) -> str:
    """Convert a single legacy ATS source string."""
    return AtsConverter().convert(ats_source)
