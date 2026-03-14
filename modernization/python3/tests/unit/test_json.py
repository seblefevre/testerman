# -*- coding: utf-8 -*-
"""
Unit tests for core.JSON module

Tests basic JSON encoding/decoding, custom serializers, edge cases,
and API compatibility with Python 2 simplejson.
"""

import pytest
import io
from decimal import Decimal
from typing import Any, Dict

from core import JSON


class TestJSONEncoder:
    """Test JSONEncoder functionality"""

    def test_encode_basic_types(self) -> None:
        """Test encoding of basic Python types"""
        assert JSON.dumps(None) == 'null'
        assert JSON.dumps(True) == 'true'
        assert JSON.dumps(False) == 'false'
        assert JSON.dumps(42) == '42'
        assert JSON.dumps(3.14) == '3.14'
        assert JSON.dumps('hello') == '"hello"'

    def test_encode_list(self) -> None:
        """Test encoding of lists"""
        assert JSON.dumps([]) == '[]'
        assert JSON.dumps([1, 2, 3]) == '[1, 2, 3]'
        assert JSON.dumps([1, 'two', 3.0, None, True]) == '[1, "two", 3.0, null, true]'

    def test_encode_dict(self) -> None:
        """Test encoding of dictionaries"""
        assert JSON.dumps({}) == '{}'
        result = JSON.dumps({'a': 1})
        assert '"a"' in result and '1' in result

    def test_encode_nested_structures(self) -> None:
        """Test encoding of nested structures"""
        nested = {'list': [1, 2, 3], 'dict': {'nested': True}}
        result = JSON.dumps(nested)
        assert 'list' in result
        assert 'nested' in result

    def test_encode_with_indent(self) -> None:
        """Test pretty-printing with indent"""
        result = JSON.dumps({'key': 'value'}, indent=2)
        assert '\n' in result
        assert '  ' in result

    def test_encode_with_separators_compact(self) -> None:
        """Test compact representation"""
        data = {'a': 1, 'b': [2, 3]}
        compact = JSON.dumps(data, separators=(',', ':'))
        assert ', ' not in compact
        assert ': ' not in compact

    def test_encode_sort_keys(self) -> None:
        """Test sorting keys in output"""
        data = {'z': 1, 'a': 2, 'm': 3}
        result = JSON.dumps(data, sort_keys=True)
        # Check that keys appear in sorted order in the string
        a_pos = result.find('"a"')
        m_pos = result.find('"m"')
        z_pos = result.find('"z"')
        assert a_pos < m_pos < z_pos

    def test_encode_skipkeys(self) -> None:
        """Test skipkeys parameter"""
        data = {1: 'one', 'two': 2, (3, 4): 'tuple_key'}
        # With skipkeys=False, should raise TypeError for non-string keys
        with pytest.raises(TypeError):
            JSON.dumps(data, skipkeys=False)
        # With skipkeys=True, should skip non-string keys
        result = JSON.dumps(data, skipkeys=True)
        assert 'two' in result
        assert result.count('"') % 2 == 0  # Valid JSON

    def test_encode_ensure_ascii(self) -> None:
        """Test ASCII encoding of non-ASCII characters"""
        data = {'greeting': 'Ḧello'}
        result_ascii = JSON.dumps(data, ensure_ascii=True)
        assert '\\u' in result_ascii or all(ord(c) < 128 for c in result_ascii)

    def test_encode_allow_nan(self) -> None:
        """Test NaN and Infinity handling"""
        # With allow_nan=True (default), should allow NaN/Infinity
        result = JSON.dumps({'nan': float('nan'), 'inf': float('inf')}, allow_nan=True)
        assert 'NaN' in result or 'nan' in result.lower()
        assert 'Infinity' in result or 'infinity' in result.lower()

    def test_encode_allow_nan_false(self) -> None:
        """Test NaN/Infinity rejection"""
        with pytest.raises(ValueError):
            JSON.dumps({'nan': float('nan')}, allow_nan=False)
        with pytest.raises(ValueError):
            JSON.dumps({'inf': float('inf')}, allow_nan=False)

    def test_encode_custom_encoder(self) -> None:
        """Test custom encoder class"""
        class CustomEncoder(JSON.JSONEncoder):
            def default(self, o: Any) -> Any:
                if isinstance(o, Decimal):
                    return float(o)
                return super().default(o)

        data = {'price': Decimal('19.99')}
        result = JSON.dumps(data, cls=CustomEncoder)
        assert '19.99' in result

    def test_encode_custom_default_function(self) -> None:
        """Test custom default handler function"""
        def decimal_default(o: Any) -> Any:
            if isinstance(o, Decimal):
                return float(o)
            raise TypeError(f'Object of type {type(o).__name__} is not JSON serializable')

        data = {'price': Decimal('9.99')}
        result = JSON.dumps(data, default=decimal_default)
        assert '9.99' in result

    def test_encode_circular_reference_detection(self) -> None:
        """Test circular reference detection"""
        data: Dict[str, Any] = {'key': 'value'}
        data['self'] = data  # Create circular reference

        with pytest.raises(ValueError):
            JSON.dumps(data, check_circular=True)


class TestJSONDecoder:
    """Test JSONDecoder functionality"""

    def test_decode_basic_types(self) -> None:
        """Test decoding of basic JSON types"""
        assert JSON.loads('null') is None
        assert JSON.loads('true') is True
        assert JSON.loads('false') is False
        assert JSON.loads('42') == 42
        assert JSON.loads('3.14') == 3.14
        assert JSON.loads('"hello"') == 'hello'

    def test_decode_list(self) -> None:
        """Test decoding of lists"""
        assert JSON.loads('[]') == []
        assert JSON.loads('[1, 2, 3]') == [1, 2, 3]
        assert JSON.loads('[1, "two", 3.0, null, true]') == [1, 'two', 3.0, None, True]

    def test_decode_dict(self) -> None:
        """Test decoding of dictionaries"""
        assert JSON.loads('{}') == {}
        result = JSON.loads('{"a": 1}')
        assert result == {'a': 1}

    def test_decode_nested_structures(self) -> None:
        """Test decoding of nested structures"""
        json_str = '{"list": [1, 2, 3], "dict": {"nested": true}}'
        result = JSON.loads(json_str)
        assert result['list'] == [1, 2, 3]
        assert result['dict']['nested'] is True

    def test_decode_unicode(self) -> None:
        """Test decoding of unicode characters"""
        result = JSON.loads('"\\u0048ello"')
        assert result == 'Hello'

    def test_decode_object_hook(self) -> None:
        """Test object_hook parameter"""
        def as_upper(obj: Dict[str, Any]) -> Dict[str, Any]:
            return {k.upper(): v for k, v in obj.items()}

        result = JSON.loads('{"hello": "world"}', object_hook=as_upper)
        assert 'HELLO' in result
        assert result['HELLO'] == 'world'

    def test_decode_parse_float(self) -> None:
        """Test parse_float parameter"""
        result = JSON.loads('3.14', parse_float=Decimal)
        assert isinstance(result, Decimal)
        assert result == Decimal('3.14')

    def test_decode_parse_int(self) -> None:
        """Test parse_int parameter"""
        result = JSON.loads('42', parse_int=str)
        assert result == '42'

    def test_decode_parse_constant(self) -> None:
        """Test parse_constant parameter"""
        def handle_constant(s: str) -> Any:
            if s == 'NaN':
                return 'NaN_VALUE'
            if s == 'Infinity':
                return 'INF_VALUE'
            if s == '-Infinity':
                return 'NEG_INF_VALUE'
            raise ValueError(f'Unknown constant: {s}')

        result = JSON.loads('[NaN, Infinity, -Infinity]', parse_constant=handle_constant)
        assert result == ['NaN_VALUE', 'INF_VALUE', 'NEG_INF_VALUE']

    def test_decode_invalid_json(self) -> None:
        """Test error handling for invalid JSON"""
        with pytest.raises(Exception):  # Could be ValueError or JSONDecodeError
            JSON.loads('{invalid}')

    def test_decode_extra_data(self) -> None:
        """Test error on extra data"""
        with pytest.raises(Exception):
            JSON.loads('123 456')  # Extra data after valid JSON

    def test_raw_decode(self) -> None:
        """Test raw_decode for partial JSON"""
        json_str = '{"key": "value"} extra text'
        result, idx = JSON.JSONDecoder().raw_decode(json_str, idx=0)
        assert result == {'key': 'value'}
        assert idx < len(json_str)


class TestJSONModuleInterface:
    """Test module-level functions"""

    def test_dumps_and_loads_round_trip(self) -> None:
        """Test that dumps/loads are inverse operations"""
        original = {
            'string': 'hello',
            'number': 42,
            'float': 3.14,
            'boolean': True,
            'none': None,
            'list': [1, 2, 3],
            'nested': {'key': 'value'}
        }
        serialized = JSON.dumps(original)
        deserialized = JSON.loads(serialized)
        assert deserialized == original

    def test_dump_to_file(self) -> None:
        """Test dump function with file object"""
        data = {'key': 'value', 'number': 42}
        fp = io.StringIO()
        JSON.dump(data, fp)
        fp.seek(0)
        result = JSON.load(fp)
        assert result == data

    def test_load_from_file(self) -> None:
        """Test load function with file object"""
        json_str = '{"key": "value", "items": [1, 2, 3]}'
        fp = io.StringIO(json_str)
        result = JSON.load(fp)
        assert result == {'key': 'value', 'items': [1, 2, 3]}

    def test_encoder_instance_reuse(self) -> None:
        """Test creating encoder instances with different settings"""
        data = {'z': 1, 'a': 2}
        
        # Unsorted (default order may vary)
        unsorted = JSON.dumps(data)
        
        # Sorted
        sorted_result = JSON.dumps(data, sort_keys=True)
        a_pos = sorted_result.find('"a"')
        z_pos = sorted_result.find('"z"')
        assert a_pos < z_pos

    def test_decoder_instance_reuse(self) -> None:
        """Test creating decoder instances"""
        decoder = JSON.JSONDecoder()
        result1 = decoder.decode('{"a": 1}')
        result2 = decoder.decode('{"b": 2}')
        assert result1 == {'a': 1}
        assert result2 == {'b': 2}


class TestEdgeCases:
    """Test edge cases and special scenarios"""

    def test_empty_structures(self) -> None:
        """Test encoding/decoding empty structures"""
        assert JSON.dumps([]) == '[]'
        assert JSON.dumps({}) == '{}'
        assert JSON.loads('[]') == []
        assert JSON.loads('{}') == {}

    def test_deeply_nested_data(self) -> None:
        """Test handling of deeply nested data"""
        data = {'level1': {'level2': {'level3': {'level4': 'deep'}}}}
        serialized = JSON.dumps(data)
        deserialized = JSON.loads(serialized)
        assert deserialized == data

    def test_large_numbers(self) -> None:
        """Test handling of large numbers"""
        large_int = 10 ** 20
        large_float = 1.23e100
        data = {'int': large_int, 'float': large_float}
        serialized = JSON.dumps(data)
        deserialized = JSON.loads(serialized)
        assert deserialized['int'] == large_int
        assert deserialized['float'] == large_float

    def test_special_characters_in_strings(self) -> None:
        """Test encoding/decoding strings with special characters"""
        data = {
            'newline': 'line1\nline2',
            'tab': 'col1\tcol2',
            'quote': 'He said "Hi"',
            'backslash': 'path\\to\\file'
        }
        serialized = JSON.dumps(data)
        deserialized = JSON.loads(serialized)
        assert deserialized == data

    def test_unicode_in_keys_and_values(self) -> None:
        """Test unicode in both keys and values"""
        data = {'日本語': '中文', '한글': 'العربية'}
        serialized = JSON.dumps(data, ensure_ascii=False)
        deserialized = JSON.loads(serialized)
        assert deserialized == data

    def test_multiple_encoder_instances(self) -> None:
        """Test multiple encoder instances don't interfere"""
        encoder1 = JSON.JSONEncoder(sort_keys=True)
        encoder2 = JSON.JSONEncoder(sort_keys=False)
        
        data = {'z': 1, 'a': 2}
        result1 = encoder1.encode(data)
        result2 = encoder2.encode(data)
        
        # Both should be valid JSON
        JSON.loads(result1)
        JSON.loads(result2)

    def test_boolean_encoding(self) -> None:
        """Test that booleans are encoded correctly"""
        assert JSON.dumps(True) == 'true'
        assert JSON.dumps(False) == 'false'
        assert JSON.loads('true') is True
        assert JSON.loads('false') is False

    def test_null_handling(self) -> None:
        """Test null/None handling"""
        assert JSON.dumps(None) == 'null'
        assert JSON.loads('null') is None
        data = {'value': None, 'list': [1, None, 3]}
        serialized = JSON.dumps(data)
        deserialized = JSON.loads(serialized)
        assert deserialized == data


class TestBackwardsCompatibility:
    """Test backwards compatibility with Python 2 simplejson API"""

    def test_encoder_default_method_override(self) -> None:
        """Test that subclasses can override default method"""
        class MyEncoder(JSON.JSONEncoder):
            def default(self, o: Any) -> Any:
                if isinstance(o, set):
                    return list(o)
                return super().default(o)

        data = {'items': {1, 2, 3}}
        result = JSON.dumps(data, cls=MyEncoder)
        deserialized = JSON.loads(result)
        assert set(deserialized['items']) == {1, 2, 3}

    def test_encoding_parameter_compatibility(self) -> None:
        """Test that encoding parameter is accepted (even if ignored)"""
        # Should not raise even though encoding is ignored in Python 3
        result = JSON.dumps({'key': 'value'}, encoding='utf-8')
        assert 'key' in result

    def test_decoder_initialization_parameters(self) -> None:
        """Test that all documented decoder parameters work"""
        decoder = JSON.JSONDecoder(
            encoding='utf-8',
            object_hook=None,
            parse_float=None,
            parse_int=None,
            parse_constant=None,
            strict=True
        )
        result = decoder.decode('{"a": 1}')
        assert result == {'a': 1}
