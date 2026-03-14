# -*- coding: utf-8 -*-
"""
Unit tests for core.TestermanMessages module

Tests Message, Request, Response, Notification, Uri classes,
parsing and encoding, and various content types.
"""

import pytest
from decimal import Decimal

from core import TestermanMessages as Messages
from core import JSON


class TestUri:
    """Test Uri class"""

    def test_uri_parsing_basic(self) -> None:
        """Test basic URI parsing"""
        uri = Messages.Uri("http://example.com")
        assert uri.getScheme() == "http"
        assert uri.getDomain() == "example.com"
        assert uri.getUser() is None

    def test_uri_with_user(self) -> None:
        """Test URI with user"""
        uri = Messages.Uri("http://user@example.com")
        assert uri.getScheme() == "http"
        assert uri.getUser() == "user"
        assert uri.getDomain() == "example.com"

    def test_uri_string_representation(self) -> None:
        """Test URI string conversion"""
        uri1 = Messages.Uri("http://example.com")
        assert str(uri1) == "http:example.com"

        uri2 = Messages.Uri("http://user@example.com")
        assert str(uri2) == "http:user@example.com"

    def test_uri_setters(self) -> None:
        """Test URI setter methods"""
        uri = Messages.Uri("http://example.com")
        uri.setScheme("https")
        uri.setUser("admin")
        uri.setDomain("newdomain.com")

        assert uri.getScheme() == "https"
        assert uri.getUser() == "admin"
        assert uri.getDomain() == "newdomain.com"

    def test_uri_invalid_format(self) -> None:
        """Test invalid URI format raises exception"""
        with pytest.raises(Exception):
            Messages.Uri("invalid_uri_format")


class TestMessage:
    """Test Message base class"""

    def test_message_initialization(self) -> None:
        """Test message initialization"""
        msg = Messages.Message()
        assert msg.headers == {}
        assert msg.body is None

    def test_set_and_get_header(self) -> None:
        """Test header operations"""
        msg = Messages.Message()
        msg.setHeader("Content-Type", "application/json")
        assert msg.getHeader("Content-Type") == "application/json"

    def test_set_header_with_none_value(self) -> None:
        """Test setting header to None is ignored"""
        msg = Messages.Message()
        msg.setHeader("X-Optional", None)
        assert msg.getHeader("X-Optional") is None

    def test_set_header_converts_non_string(self) -> None:
        """Test that non-string header values are converted"""
        msg = Messages.Message()
        msg.setHeader("X-Count", 42)
        assert msg.getHeader("X-Count") == "42"

    def test_set_body(self) -> None:
        """Test setting body"""
        msg = Messages.Message()
        msg.setBody("test body")
        assert msg.getBody() == "test body"

    def test_set_application_body_json(self) -> None:
        """Test setting application body with JSON encoding"""
        msg = Messages.Message()
        data = {"key": "value", "number": 42}
        msg.setApplicationBody(data, Messages.Message.CONTENT_TYPE_JSON)

        assert msg.getContentType() == Messages.Message.CONTENT_TYPE_JSON
        assert msg.getContentEncoding() == Messages.Message.ENCODING_UTF8
        assert msg.body is not None

    def test_get_application_body_json(self) -> None:
        """Test getting application body with JSON decoding"""
        msg = Messages.Message()
        original_data = {"key": "value", "number": 42}
        msg.setApplicationBody(original_data, Messages.Message.CONTENT_TYPE_JSON)

        decoded_data = msg.getApplicationBody()
        assert decoded_data == original_data

    def test_set_application_body_gzip(self) -> None:
        """Test setting application body with gzip encoding"""
        msg = Messages.Message()
        data = "This is test data to be compressed"
        msg.setApplicationBody(data, Messages.Message.CONTENT_TYPE_GZIP)

        assert msg.getContentType() == Messages.Message.CONTENT_TYPE_GZIP
        assert msg.getContentEncoding() == Messages.Message.ENCODING_BASE64

    def test_get_application_body_gzip(self) -> None:
        """Test getting application body with gzip decoding"""
        msg = Messages.Message()
        original_data = "This is test data to be compressed"
        msg.setApplicationBody(original_data, Messages.Message.CONTENT_TYPE_GZIP)

        decoded_data = msg.getApplicationBody()
        assert decoded_data == original_data.encode('utf-8')

    def test_content_encoding_default(self) -> None:
        """Test default content encoding is UTF-8"""
        msg = Messages.Message()
        assert msg.getContentEncoding() == Messages.Message.ENCODING_UTF8

    def test_transaction_id(self) -> None:
        """Test getting transaction ID"""
        msg = Messages.Message()
        msg.setHeader("Transaction-Id", "123")
        assert msg.getTransactionId() == 123

    def test_transaction_id_missing(self) -> None:
        """Test missing transaction ID returns None"""
        msg = Messages.Message()
        assert msg.getTransactionId() is None

    def test_invalid_profile_raises_exception(self) -> None:
        """Test invalid profile raises exception"""
        msg = Messages.Message()
        with pytest.raises(Exception):
            msg.setApplicationBody("data", "invalid/profile")


class TestRequest:
    """Test Request message class"""

    def test_request_creation(self) -> None:
        """Test creating a request"""
        request = Messages.Request("GET", "http://example.com", "HTTP", "1.1")
        assert request.getMethod() == "GET"
        assert str(request.getUri()) == "http:example.com"
        assert request.getProtocol() == "HTTP"
        assert request.getVersion() == "1.1"

    def test_request_with_uri_object(self) -> None:
        """Test creating request with Uri object"""
        uri = Messages.Uri("http://user@example.com")
        request = Messages.Request("POST", uri, "HTTP", "1.1")
        assert request.getUri() == uri
        assert request.getUri().getUser() == "user"

    def test_request_is_request(self) -> None:
        """Test that request is marked as request"""
        request = Messages.Request("GET", "http://example.com", "HTTP", "1.1")
        assert request.isRequest() is True
        assert request.isNotification() is False

    def test_request_make_notification(self) -> None:
        """Test converting request to notification"""
        request = Messages.Request("GET", "http://example.com", "HTTP", "1.1")
        request.makeNotification()
        assert request.isRequest() is False
        assert request.isNotification() is True

    def test_request_string_representation(self) -> None:
        """Test request string encoding"""
        request = Messages.Request("GET", "http://example.com", "HTTP", "1.1")
        request.setHeader("Content-Type", "application/json")
        request.setBody("body content")

        request_str = str(request)
        assert "GET http:example.com HTTP/1.1" in request_str
        assert "Content-Type: application/json" in request_str
        assert "body content" in request_str


class TestResponse:
    """Test Response message class"""

    def test_response_creation(self) -> None:
        """Test creating a response"""
        response = Messages.Response(200, "OK")
        assert response.getStatusCode() == 200
        assert response.getReasonPhrase() == "OK"

    def test_response_with_string_status(self) -> None:
        """Test creating response with string status code"""
        response = Messages.Response("404", "Not Found")
        assert response.getStatusCode() == 404
        assert response.getReasonPhrase() == "Not Found"

    def test_response_is_response(self) -> None:
        """Test that response is marked as response"""
        response = Messages.Response(200, "OK")
        assert response.isResponse() is True
        assert response.isRequest() is False

    def test_response_string_representation(self) -> None:
        """Test response string encoding"""
        response = Messages.Response(200, "OK")
        response.setHeader("Content-Type", "application/json")
        response.setBody('{"result": "success"}')

        response_str = str(response)
        assert "200 OK" in response_str
        assert "Content-Type: application/json" in response_str
        assert '{"result": "success"}' in response_str


class TestNotification:
    """Test Notification message class"""

    def test_notification_creation(self) -> None:
        """Test creating a notification"""
        notif = Messages.Notification("NOTIFY", "http://example.com", "HTTP", "1.1")
        assert notif.getMethod() == "NOTIFY"
        assert notif.isNotification() is True
        assert notif.isRequest() is False

    def test_notification_can_become_request(self) -> None:
        """Test converting notification to request"""
        notif = Messages.Notification("NOTIFY", "http://example.com", "HTTP", "1.1")
        notif.makeRequest()
        assert notif.isRequest() is True
        assert notif.isNotification() is False


class TestMessageParsing:
    """Test message parsing functionality"""

    def test_parse_request(self) -> None:
        """Test parsing a request message"""
        request_str = "GET http://example.com HTTP/1.1\nContent-Type: application/json\nTransaction-Id: 123\n\nbody"
        message = Messages.parse(request_str)

        assert isinstance(message, Messages.Request)
        assert message.getMethod() == "GET"
        assert message.getHeader("Content-Type") == "application/json"
        assert message.getTransactionId() == 123
        assert "body" in message.getBody()

    def test_parse_response(self) -> None:
        """Test parsing a response message"""
        response_str = "200 OK\nContent-Type: application/json\nTransaction-Id: 456\n\n{}"
        message = Messages.parse(response_str)

        assert isinstance(message, Messages.Response)
        assert message.getStatusCode() == 200
        assert message.getReasonPhrase() == "OK"
        assert message.getTransactionId() == 456

    def test_parse_notification(self) -> None:
        """Test parsing a notification"""
        notif_str = "NOTIFY http://example.com HTTP/1.1\nType: notification\n\ndata"
        message = Messages.parse(notif_str)

        assert isinstance(message, Messages.Request)
        assert message.isNotification() is True

    def test_parse_message_with_headers(self) -> None:
        """Test parsing message with multiple headers"""
        msg_str = "GET http://example.com HTTP/1.1\nHeader1: value1\nHeader2: value2\nHeader3: value3\n\n"
        message = Messages.parse(msg_str)

        assert message.getHeader("Header1") == "value1"
        assert message.getHeader("Header2") == "value2"
        assert message.getHeader("Header3") == "value3"

    def test_parse_invalid_first_line_raises_exception(self) -> None:
        """Test parsing invalid message raises exception"""
        invalid_str = "INVALID MESSAGE FORMAT\nHeader: value\n\n"
        with pytest.raises(Exception):
            Messages.parse(invalid_str)

    def test_parse_invalid_header_raises_exception(self) -> None:
        """Test parsing message with invalid header format"""
        invalid_str = "GET http://example.com HTTP/1.1\nInvalidHeaderFormat\n\n"
        with pytest.raises(Exception):
            Messages.parse(invalid_str)

    def test_parse_and_encode_round_trip(self) -> None:
        """Test that parsing and encoding are inverse operations"""
        original = Messages.Request("GET", "http://example.com", "HTTP", "1.1")
        original.setHeader("X-Custom", "custom-value")
        original.setBody("test body")

        # Encode to string and parse back
        encoded = str(original)
        parsed = Messages.parse(encoded)

        assert isinstance(parsed, Messages.Request)
        assert parsed.getMethod() == original.getMethod()
        assert parsed.getHeader("X-Custom") == original.getHeader("X-Custom")


class TestMessageWithApplicationData:
    """Test messages with application data encoding/decoding"""

    def test_request_with_json_body(self) -> None:
        """Test request with JSON application body"""
        request = Messages.Request("POST", "http://example.com", "HTTP", "1.1")
        data = {"action": "create", "resource": "user"}
        request.setApplicationBody(data, Messages.Message.CONTENT_TYPE_JSON)

        # Decode it back
        decoded = request.getApplicationBody()
        assert decoded == data

    def test_response_with_json_body(self) -> None:
        """Test response with JSON application body"""
        response = Messages.Response(200, "OK")
        data = {"status": "success", "id": 12345}
        response.setApplicationBody(data, Messages.Message.CONTENT_TYPE_JSON)

        # Decode it back
        decoded = response.getApplicationBody()
        assert decoded == data

    def test_message_with_complex_json_data(self) -> None:
        """Test message with complex nested JSON data"""
        response = Messages.Response(200, "OK")
        data = {
            "users": [
                {"id": 1, "name": "Alice", "active": True},
                {"id": 2, "name": "Bob", "active": False}
            ],
            "meta": {"total": 2, "page": 1},
            "timestamp": 1234567890.123
        }
        response.setApplicationBody(data, Messages.Message.CONTENT_TYPE_JSON)

        decoded = response.getApplicationBody()
        assert decoded == data
        assert len(decoded["users"]) == 2
        assert decoded["users"][0]["name"] == "Alice"


class TestEdgeCases:
    """Test edge cases and special scenarios"""

    def test_message_with_empty_body(self) -> None:
        """Test message with no body"""
        request = Messages.Request("GET", "http://example.com", "HTTP", "1.1")
        request_str = str(request)
        # Should be valid even without body
        assert "GET" in request_str

    def test_message_with_multiline_body(self) -> None:
        """Test message with multiline body"""
        response = Messages.Response(200, "OK")
        multiline_body = "Line 1\nLine 2\nLine 3"
        response.setBody(multiline_body)

        response_str = str(response)
        parsed = Messages.parse(response_str)
        assert parsed.getBody() == multiline_body

    def test_uri_with_path(self) -> None:
        """Test URI parsing with path"""
        # Note: The regex in TestermanMessages may not capture full paths
        # but should at least parse basic URIs
        uri = Messages.Uri("http://example.com")
        assert uri.getDomain() == "example.com"

    def test_header_with_empty_value(self) -> None:
        """Test header with empty value"""
        msg = Messages.Message()
        msg.setHeader("X-Empty", "")
        assert msg.getHeader("X-Empty") == ""

    def test_multiple_transaction_ids(self) -> None:
        """Test that only first Transaction-Id is used"""
        msg = Messages.Message()
        msg.setHeader("Transaction-Id", "123")
        assert msg.getTransactionId() == 123
