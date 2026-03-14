# -*- coding: utf-8 -*-
##
# JSON module - Python 3 port.
#
# This module provides a backwards-compatible JSON encoder/decoder interface
# for Testerman. In Python 3, we leverage the standard library json module
# which is faster and better maintained.
#
# Original simplejson port by Bob Ippolito (see original JSON.py for credits)
#

"""
A simple, fast, extensible JSON encoder and decoder

JSON (JavaScript Object Notation) <http://json.org> is a subset of
JavaScript syntax (ECMA-262 3rd edition) used as a lightweight data
interchange format.

This module exposes an API familiar to uses of the standard library
json module.

Encoding basic Python object hierarchies::
    
    >>> import core.JSON as JSON
    >>> JSON.dumps(['foo', {'bar': ('baz', None, 1.0, 2)}])
    '["foo", {"bar": ["baz", null, 1.0, 2]}]'

Compact encoding::

    >>> compact = JSON.dumps([1,2,3,{'4': 5, '6': 7}], separators=(',',':'))
    >>> ',' in compact and ':' in compact
    True

Pretty printing::

    >>> result = JSON.dumps({'4': 5, '6': 7}, sort_keys=True, indent=4)
    >>> '"4"' in result and '"6"' in result
    True

Decoding JSON::
    
    >>> JSON.loads('["foo", {"bar":["baz", null, 1.0, 2]}]')
    ['foo', {'bar': ['baz', None, 1.0, 2]}]
"""

import json as stdlib_json
from typing import (
    Any, Callable, Dict, List, Optional, Type, TypeVar, Union, IO
)

__version__ = '3.0.0'
__all__ = [
    'dump', 'dumps', 'load', 'loads',
    'JSONDecoder', 'JSONEncoder',
]

# Type aliases
T = TypeVar('T')
JSONSerializable = Union[Dict[str, Any], List[Any], str, int, float, bool, None]


class JSONEncoder(stdlib_json.JSONEncoder):
    """
    Extensible JSON encoder for Python data structures.

    Supports the following objects and types by default:
    
    +-------------------+---------------+
    | Python            | JSON          |
    +===================+===============+
    | dict              | object        |
    +-------------------+---------------+
    | list, tuple       | array         |
    +-------------------+---------------+
    | str               | string        |
    +-------------------+---------------+
    | int, float        | number        |
    +-------------------+---------------+
    | True              | true          |
    +-------------------+---------------+
    | False             | false         |
    +-------------------+---------------+
    | None              | null          |
    +-------------------+---------------+

    To extend this to recognize other objects, subclass and implement a
    ``.default()`` method with another method that returns a serializable
    object for ``o`` if possible, otherwise it should call the superclass
    implementation (to raise ``TypeError``).
    """

    def __init__(
        self,
        skipkeys: bool = False,
        ensure_ascii: bool = True,
        check_circular: bool = True,
        allow_nan: bool = True,
        sort_keys: bool = False,
        indent: Optional[int] = None,
        separators: Optional[tuple] = None,
        encoding: str = 'utf-8',  # Kept for API compat (Python 3 uses universal str)
        default: Optional[Callable[[Any], Any]] = None,
        **kwargs: Any
    ) -> None:
        """
        Constructor for JSONEncoder, with sensible defaults.

        If skipkeys is False, then it is a TypeError to attempt
        encoding of keys that are not str, int, float or None. If
        skipkeys is True, such items are simply skipped.

        If ensure_ascii is True, the output is guaranteed to be str
        with all incoming non-ASCII characters escaped. If ensure_ascii
        is false, the output will contain non-ASCII characters directly.

        If check_circular is True, then lists, dicts, and custom encoded
        objects will be checked for circular references during encoding to
        prevent an infinite recursion (which would cause an OverflowError).
        Otherwise, no such check takes place.

        If allow_nan is True, then NaN, Infinity, and -Infinity will be
        encoded as such. This behavior is not JSON specification compliant,
        but is consistent with most JavaScript based encoders and decoders.
        Otherwise, it will be a ValueError to encode such floats.

        If sort_keys is True, then the output of dictionaries will be
        sorted by key; this is useful for regression tests to ensure
        that JSON serializations can be compared on a day-to-day basis.

        If indent is a non-negative integer, then JSON array
        elements and object members will be pretty-printed with that
        indent level. An indent level of 0 will only insert newlines.
        None is the most compact representation.

        If specified, separators should be a (item_separator, key_separator)
        tuple. The default is (', ', ': '). To get the most compact JSON
        representation you should specify (',', ':') to eliminate whitespace.

        If specified, default is a function that gets called for objects
        that can't otherwise be serialized. It should return a JSON encodable
        version of the object or raise a TypeError.

        The encoding parameter is kept for API compatibility but is ignored
        in Python 3 (all strings are unicode).
        """
        super().__init__(
            skipkeys=skipkeys,
            ensure_ascii=ensure_ascii,
            check_circular=check_circular,
            allow_nan=allow_nan,
            sort_keys=sort_keys,
            indent=indent,
            separators=separators,
            default=default,
            **kwargs
        )

    def default(self, o: Any) -> JSONSerializable:
        """
        Implement this method in a subclass such that it returns
        a serializable object for ``o``, or calls the base implementation
        (to raise a TypeError).

        For example, to support arbitrary iterators, you could
        implement default like this::
            
            def default(self, o):
                try:
                    iterable = iter(o)
                except TypeError:
                    pass
                else:
                    return list(iterable)
                return JSONEncoder.default(self, o)
        """
        return super().default(o)


class JSONDecoder(stdlib_json.JSONDecoder):
    """
    Simple JSON decoder

    Performs the following translations in decoding by default:
    
    +---------------+-------------------+
    | JSON          | Python            |
    +===============+===================+
    | object        | dict              |
    +---------------+-------------------+
    | array         | list              |
    +---------------+-------------------+
    | string        | str               |
    +---------------+-------------------+
    | number (int)  | int               |
    +---------------+-------------------+
    | number (real) | float             |
    +---------------+-------------------+
    | true          | True              |
    +---------------+-------------------+
    | false         | False             |
    +---------------+-------------------+
    | null          | None              |
    +---------------+-------------------+

    It also understands ``NaN``, ``Infinity``, and ``-Infinity`` as
    their corresponding float values, which is outside the JSON spec.
    """

    def __init__(
        self,
        encoding: Optional[str] = None,
        object_hook: Optional[Callable[[Dict[str, Any]], Any]] = None,
        parse_float: Optional[Callable[[str], Any]] = None,
        parse_int: Optional[Callable[[str], Any]] = None,
        parse_constant: Optional[Callable[[str], Any]] = None,
        strict: bool = True,
        **kwargs: Any
    ) -> None:
        """
        Constructor for JSONDecoder.

        ``encoding`` determines the encoding used to interpret any ``str``
        objects decoded by this instance (kept for API compat, ignored in Python 3).

        ``object_hook``, if specified, will be called with the result
        of every JSON object decoded and its return value will be used in
        place of the given dict. This can be used to provide custom
        deserializations (e.g. to support JSON-RPC class hinting).

        ``parse_float``, if specified, will be called with the string
        of every JSON float to be decoded. By default this is float(num_str).
        This can be used to use another datatype or parser for JSON floats
        (e.g. decimal.Decimal).

        ``parse_int``, if specified, will be called with the string
        of every JSON int to be decoded. By default this is int(num_str).
        This can be used to use another datatype or parser for JSON integers.

        ``parse_constant``, if specified, will be called with one of the
        following strings: -Infinity, Infinity, NaN.
        This can be used to raise an exception if invalid JSON numbers
        are encountered.

        ``strict``, if False, allows control characters inside strings.
        """
        # Note: Python 3's json.JSONDecoder doesn't have a 'strict' parameter in __init__
        # but handles it in decode. We ignore it since Python 3 is stricter by default.
        super().__init__(
            object_hook=object_hook,
            parse_float=parse_float,
            parse_int=parse_int,
            parse_constant=parse_constant,
            **kwargs
        )

    def decode(self, s: str) -> Any:
        """
        Return the Python representation of ``s`` (a ``str`` containing a JSON document)
        """
        return super().decode(s)

    def raw_decode(self, s: str, idx: int = 0) -> tuple:
        """
        Decode a JSON document from ``s`` (a ``str`` beginning with a JSON document)
        and return a 2-tuple of the Python representation and the index in ``s``
        where the document ended.

        This can be used to decode a JSON document from a string that may
        have extraneous data at the end.
        """
        return super().raw_decode(s, idx)


# Module-level default encoder and decoder instances
_default_encoder = JSONEncoder(
    skipkeys=False,
    ensure_ascii=True,
    check_circular=True,
    allow_nan=True,
    indent=None,
    separators=None,
    encoding='utf-8',
    default=None,
)

_default_decoder = JSONDecoder(
    encoding=None,
    object_hook=None,
)


def dump(
    obj: JSONSerializable,
    fp: IO,
    skipkeys: bool = False,
    ensure_ascii: bool = True,
    check_circular: bool = True,
    allow_nan: bool = True,
    cls: Optional[Type[JSONEncoder]] = None,
    indent: Optional[int] = None,
    separators: Optional[tuple] = None,
    encoding: str = 'utf-8',
    default: Optional[Callable[[Any], Any]] = None,
    **kw: Any
) -> None:
    """
    Serialize ``obj`` as a JSON formatted stream to ``fp`` (a
    ``.write()``-supporting file-like object).

    If ``skipkeys`` is ``True`` then ``dict`` keys that are not basic types
    (``str``, ``int``, ``float``, ``bool``, ``None``) will be skipped
    instead of raising a TypeError.

    If ``ensure_ascii`` is ``False``, then some chunks written to ``fp``
    may be non-ASCII unicode characters.

    If ``check_circular`` is ``False``, then the circular reference check
    for container types will be skipped and a circular reference will
    result in an OverflowError (or worse).

    If ``allow_nan`` is ``False``, then it will be a ValueError to
    serialize out of range float values (nan, inf, -inf) in strict compliance
    of the JSON specification, instead of using the JavaScript equivalents
    (NaN, Infinity, -Infinity).

    If ``indent`` is a non-negative integer, then JSON array elements and object
    members will be pretty-printed with that indent level. An indent level
    of 0 will only insert newlines. None is the most compact representation.

    If ``separators`` is an (item_separator, dict_separator) tuple
    then it will be used instead of the default (', ', ': ') separators.
    (',', ':') is the most compact JSON representation.

    ``encoding`` is kept for API compatibility (ignored in Python 3).

    ``default(obj)`` is a function that should return a serializable version
    of obj or raise TypeError. The default simply raises TypeError.

    To use a custom JSONEncoder subclass (e.g. one that overrides the
    ``.default()`` method to serialize additional types), specify it with
    the ``cls`` kwarg.
    """
    stdlib_json.dump(
        obj, fp,
        skipkeys=skipkeys,
        ensure_ascii=ensure_ascii,
        check_circular=check_circular,
        allow_nan=allow_nan,
        cls=cls or JSONEncoder,
        indent=indent,
        separators=separators,
        default=default,
        **kw
    )


def dumps(
    obj: JSONSerializable,
    skipkeys: bool = False,
    ensure_ascii: bool = True,
    check_circular: bool = True,
    allow_nan: bool = True,
    cls: Optional[Type[JSONEncoder]] = None,
    indent: Optional[int] = None,
    separators: Optional[tuple] = None,
    encoding: str = 'utf-8',
    default: Optional[Callable[[Any], Any]] = None,
    **kw: Any
) -> str:
    """
    Serialize ``obj`` to a JSON formatted str.

    If ``skipkeys`` is ``True`` then ``dict`` keys that are not basic types
    (``str``, ``int``, ``float``, ``bool``, ``None``) will be skipped
    instead of raising a TypeError.

    If ``ensure_ascii`` is ``False``, then the return value will be a
    str that may contain non-ASCII characters.

    If ``check_circular`` is ``False``, then the circular reference check
    for container types will be skipped and a circular reference will
    result in an OverflowError (or worse).

    If ``allow_nan`` is ``False``, then it will be a ValueError to
    serialize out of range float values (nan, inf, -inf) in strict compliance
    of the JSON specification, instead of using the JavaScript equivalents
    (NaN, Infinity, -Infinity).

    If ``indent`` is a non-negative integer, then JSON array elements and
    object members will be pretty-printed with that indent level. An indent
    level of 0 will only insert newlines. None is the most compact
    representation.

    If ``separators`` is an (item_separator, dict_separator) tuple
    then it will be used instead of the default (', ', ': ') separators.
    (',', ':') is the most compact JSON representation.

    ``encoding`` is kept for API compatibility (ignored in Python 3).

    ``default(obj)`` is a function that should return a serializable version
    of obj or raise TypeError. The default simply raises TypeError.

    To use a custom JSONEncoder subclass (e.g. one that overrides the
    ``.default()`` method to serialize additional types), specify it with
    the ``cls`` kwarg.
    """
    return stdlib_json.dumps(
        obj,
        skipkeys=skipkeys,
        ensure_ascii=ensure_ascii,
        check_circular=check_circular,
        allow_nan=allow_nan,
        cls=cls or JSONEncoder,
        indent=indent,
        separators=separators,
        default=default,
        **kw
    )


def load(
    fp: IO,
    encoding: Optional[str] = None,
    cls: Optional[Type[JSONDecoder]] = None,
    object_hook: Optional[Callable[[Dict[str, Any]], Any]] = None,
    parse_float: Optional[Callable[[str], Any]] = None,
    parse_int: Optional[Callable[[str], Any]] = None,
    parse_constant: Optional[Callable[[str], Any]] = None,
    **kw: Any
) -> Any:
    """
    Deserialize ``fp`` (a ``.read()``-supporting file-like object containing
    a JSON document) to a Python object.

    If the contents of ``fp`` is encoded with an ASCII based encoding other
    than utf-8 (e.g. latin-1), then an appropriate encoding name must
    be specified. Encodings that are not ASCII based (such as UCS-2) are
    not allowed.

    ``object_hook`` is an optional function that will be called with the
    result of any object literal decode (a dict). The return value of
    ``object_hook`` will be used instead of the dict. This feature
    can be used to implement custom decoders (e.g. JSON-RPC class hinting).
    
    To use a custom JSONDecoder subclass, specify it with the ``cls`` kwarg.
    """
    return stdlib_json.load(
        fp,
        cls=cls or JSONDecoder,
        object_hook=object_hook,
        parse_float=parse_float,
        parse_int=parse_int,
        parse_constant=parse_constant,
        **kw
    )


def loads(
    s: str,
    encoding: Optional[str] = None,
    cls: Optional[Type[JSONDecoder]] = None,
    object_hook: Optional[Callable[[Dict[str, Any]], Any]] = None,
    parse_float: Optional[Callable[[str], Any]] = None,
    parse_int: Optional[Callable[[str], Any]] = None,
    parse_constant: Optional[Callable[[str], Any]] = None,
    **kw: Any
) -> Any:
    """
    Deserialize ``s`` (a str containing a JSON document) to a Python object.

    If ``s`` is a str instance encoded with an ASCII based encoding
    other than utf-8 (e.g. latin-1), then an appropriate encoding name
    must be specified. Encodings that are not ASCII based (such as UCS-2)
    are not allowed.

    ``object_hook`` is an optional function that will be called with the
    result of any object literal decode (a dict). The return value of
    ``object_hook`` will be used instead of the dict. This feature
    can be used to implement custom decoders (e.g. JSON-RPC class hinting).

    ``parse_float``, if specified, will be called with the string
    of every JSON float to be decoded. By default this is float(num_str).
    This can be used to use another datatype or parser for JSON floats
    (e.g. decimal.Decimal).

    ``parse_int``, if specified, will be called with the string
    of every JSON int to be decoded. By default this is int(num_str).
    This can be used to use another datatype or parser for JSON integers.

    ``parse_constant``, if specified, will be called with one of the
    following strings: -Infinity, Infinity, NaN.
    This can be used to raise an exception if invalid JSON numbers
    are encountered.

    To use a custom JSONDecoder subclass, specify it with the ``cls`` kwarg.
    """
    return stdlib_json.loads(
        s,
        cls=cls or JSONDecoder,
        object_hook=object_hook,
        parse_float=parse_float,
        parse_int=parse_int,
        parse_constant=parse_constant,
        **kw
    )
