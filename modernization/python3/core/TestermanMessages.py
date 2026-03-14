# -*- coding: utf-8 -*-
"""
Testerman message library.

Provides a high-level class to encode/decode testerman messages
over most internal and external interfaces.
"""

import re
import base64
import zlib
import pickle
from typing import Any, Dict, Optional, Union

from . import JSON

# Message separator.
# On reference perf tests, 8% faster when using \n instead of \r\n.
SEPARATOR = '\n'

# Regular expressions for parsing messages
URI_REGEXP = re.compile(r'(?P<scheme>[a-z]+):((?P<user>[a-zA-Z0-9_\.-]+)@)?(?P<domain>[a-zA-Z0-9_\./%-]+)')
HEADERLINE_REGEXP = re.compile(r'(?P<header>[a-zA-Z0-9_-]+)\s*:\s*(?P<value>.*)')
REQUESTLINE_REGEXP = re.compile(
    r'(?P<method>[a-zA-Z0-9_-]+)\s*(?P<uri>[^\s]*)\s*(?P<protocol>[a-zA-Z0-9_-]+)/(?P<version>[0-9\.]+)'
)
STATUSLINE_REGEXP = re.compile(r'(?P<status>[0-9]+)\s*(?P<reason>.*)')


class Uri:
    """
    Testerman URI object.
    
    Encode/decode uri of the form:
    <scheme>:[<user>@]<domain>
    """

    def __init__(self, uri: str) -> None:
        """Initialize URI from string."""
        self.scheme: Optional[str] = None
        self.user: Optional[str] = None
        self.domain: Optional[str] = None
        self.parse(uri)

    def parse(self, uri: str) -> None:
        """
        Parse URI string.
        
        Args:
            uri: URI string to parse
            
        Raises:
            Exception: If URI format is invalid
        """
        m = URI_REGEXP.match(uri)
        if not m:
            raise Exception(f"Invalid URI format ({uri})")
        self.setScheme(m.group('scheme'))
        self.setDomain(m.group('domain'))
        self.setUser(m.group('user'))  # allows setting it to None

    def setScheme(self, scheme: str) -> None:
        """Set the URI scheme."""
        self.scheme = scheme

    def setUser(self, user: Optional[str]) -> None:
        """Set the URI user."""
        self.user = user

    def setDomain(self, domain: str) -> None:
        """Set the URI domain."""
        self.domain = domain

    def getScheme(self) -> Optional[str]:
        """Get the URI scheme."""
        return self.scheme

    def getUser(self) -> Optional[str]:
        """Get the URI user."""
        return self.user

    def getDomain(self) -> Optional[str]:
        """Get the URI domain."""
        return self.domain

    def __str__(self) -> str:
        """Return string representation of URI."""
        if self.user:
            return f"{self.scheme}:{self.user}@{self.domain}"
        else:
            return f"{self.scheme}:{self.domain}"


class Message:
    """
    Base message class for Testerman messages
    (requests, notifications, responses)
    """

    # Message types
    TYPE_REQUEST = "request"
    TYPE_NOTIFICATION = "notification"

    # Content encodings
    ENCODING_UTF8 = "utf-8"
    ENCODING_BASE64 = "base64"
    ENCODING_NONE = "none"

    # Content types
    CONTENT_TYPE_PYTHON_PICKLE = "application/x-python-pickle"  # Legacy, for compatibility
    CONTENT_TYPE_JSON = "application/json"  # Official, recommended
    CONTENT_TYPE_GZIP = "application/x-gzip"

    def __init__(self) -> None:
        """Initialize message."""
        self.headers: Dict[str, str] = {}  # dict of str
        self.body: Optional[Union[str, bytes]] = None  # str or bytes

    def setHeader(self, header: str, value: Any) -> None:
        """
        Set a header value.
        
        Args:
            header: Header name
            value: Header value (will be converted to string if needed)
        """
        if value is None:
            return
        if not isinstance(value, str):
            value = str(value)
        self.headers[header] = value

    def getHeader(self, header: str) -> Optional[str]:
        """
        Get a header value.
        
        Args:
            header: Header name
            
        Returns:
            Header value or None if not present
        """
        return self.headers.get(header, None)

    def setBody(self, body: Optional[Union[str, bytes]]) -> None:
        """
        Set the message body directly.
        
        Args:
            body: Message body (str or bytes)
        """
        self.body = body

    def setApplicationBody(self, body: Any, profile: str = CONTENT_TYPE_JSON) -> None:
        """
        Convenience function: encode the body and set Content-Encoding and Content-Type headers.
        
        Args:
            body: Application data to encode
            profile: Content-Type profile (default: JSON)
            
        Raises:
            Exception: If profile is invalid
        """
        if profile == self.CONTENT_TYPE_JSON:
            self.body = JSON.dumps(body)
            self.setContentEncoding(self.ENCODING_UTF8)
            self.setContentType(self.CONTENT_TYPE_JSON)
        elif profile == self.CONTENT_TYPE_PYTHON_PICKLE:
            # Pickle support kept for backwards compatibility only
            # Note: Pickle is inherently unsafe - prefer JSON
            self.body = pickle.dumps(body)
            self.setContentEncoding(self.ENCODING_NONE)
            self.setContentType(self.CONTENT_TYPE_PYTHON_PICKLE)
        elif profile == self.CONTENT_TYPE_GZIP:
            if isinstance(body, str):
                body = body.encode('utf-8')
            self.body = base64.b64encode(zlib.compress(body)).decode('ascii')
            self.setContentEncoding(self.ENCODING_BASE64)
            self.setContentType(self.CONTENT_TYPE_GZIP)
        else:
            raise Exception(f"Invalid application body encoding profile ({profile})")

    def getBody(self) -> Optional[Union[str, bytes]]:
        """Get the raw message body."""
        return self.body

    def isResponse(self) -> bool:
        """Check if message is a Response."""
        return False

    def isNotification(self) -> bool:
        """Check if message is a Notification."""
        return False

    def isRequest(self) -> bool:
        """Check if message is a Request."""
        return False

    def getContentEncoding(self) -> str:
        """Get the content encoding (default: UTF-8)."""
        return self.headers.get("Content-Encoding", self.ENCODING_UTF8)

    def getContentType(self) -> Optional[str]:
        """Get the content type."""
        return self.headers.get("Content-Type", None)

    def setContentEncoding(self, encoding: str) -> None:
        """Set the content encoding."""
        self.headers["Content-Encoding"] = encoding

    def setContentType(self, contentType: str) -> None:
        """Set the content type."""
        self.headers["Content-Type"] = contentType

    def getApplicationBody(self) -> Any:
        """
        Get the decoded application body.
        
        According to Content-Encoding and Content-Type, tries to decode the body.
        Returns the raw body if the content encoding or type were unknown.
        
        Returns:
            Decoded application body
        """
        contentType = self.getContentType()
        contentEncoding = self.getContentEncoding()

        # Get raw body
        body = self.getBody()
        if body is None:
            return None

        # First handle the encoding part
        if contentEncoding == self.ENCODING_UTF8:
            if isinstance(body, bytes):
                body = body.decode('utf-8')
        elif contentEncoding == self.ENCODING_BASE64:
            if isinstance(body, str):
                body = body.encode('ascii')
            body = base64.b64decode(body)
        # Other encodings are not decoded/supported

        # Then turn the content type into something higher level
        if contentType == self.CONTENT_TYPE_JSON:
            if isinstance(self.body, bytes):
                return JSON.loads(self.body.decode('utf-8'))
            return JSON.loads(self.body)
        elif contentType == self.CONTENT_TYPE_PYTHON_PICKLE:
            if isinstance(self.body, str):
                return pickle.loads(self.body.encode('latin-1'))
            return pickle.loads(self.body)
        elif contentType == self.CONTENT_TYPE_GZIP:
            return zlib.decompress(body)
        else:
            # No application decoding, but encoding decoding done.
            return body

    def getTransactionId(self) -> Optional[int]:
        """Get the transaction ID from headers."""
        try:
            return int(self.headers["Transaction-Id"])
        except (KeyError, ValueError, TypeError):
            return None


class Request(Message):
    """Testerman Request message."""

    def __init__(self, method: str, uri: Union[str, Uri], protocol: str, version: str) -> None:
        """
        Initialize a Request message.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            uri: URI (as string or Uri object)
            protocol: Protocol name
            version: Protocol version
        """
        super().__init__()
        self.method = method
        if isinstance(uri, str):
            self.uri = Uri(uri)
        else:
            self.uri = uri
        self.protocol = protocol
        self.version = version
        self.setHeader('Type', Message.TYPE_REQUEST)

    def __str__(self) -> str:
        """
        Encode message to string.
        
        The format is:
        METHOD URI PROTOCOL/VERSION
        Header: value
        
        body
        """
        parts = [f"{self.method} {str(self.uri)} {self.protocol}/{self.version}"]
        
        for header, value in self.headers.items():
            parts.append(f"{header}: {value}")
        
        parts.append('')  # Empty line before body
        
        if self.body:
            if self.getContentEncoding() == self.ENCODING_UTF8:
                if isinstance(self.body, bytes):
                    parts.append(self.body.decode('utf-8'))
                else:
                    parts.append(self.body)
            else:
                if isinstance(self.body, bytes):
                    parts.append(self.body.decode('latin-1'))
                else:
                    parts.append(self.body)
        
        return SEPARATOR.join(parts)

    def getUri(self) -> Uri:
        """Get the request URI."""
        return self.uri

    def getMethod(self) -> str:
        """Get the HTTP method."""
        return self.method

    def getProtocol(self) -> str:
        """Get the protocol name."""
        return self.protocol

    def getVersion(self) -> str:
        """Get the protocol version."""
        return self.version

    def makeRequest(self) -> None:
        """Mark this as a request message."""
        self.setHeader('Type', Message.TYPE_REQUEST)

    def makeNotification(self) -> None:
        """Mark this as a notification message."""
        self.setHeader('Type', Message.TYPE_NOTIFICATION)

    def isRequest(self) -> bool:
        """Check if this is a request."""
        return self.headers.get("Type") == Message.TYPE_REQUEST

    def isNotification(self) -> bool:
        """Check if this is a notification."""
        return self.headers.get("Type") == Message.TYPE_NOTIFICATION


class Notification(Request):
    """Testerman Notification message (non-blocking request)."""

    def __init__(self, method: str, uri: Union[str, Uri], protocol: str, version: str) -> None:
        """Initialize a Notification message."""
        super().__init__(method, uri, protocol, version)
        self.makeNotification()


class Response(Message):
    """Testerman Response message."""

    def __init__(self, statusCode: Union[int, str], reasonPhrase: str) -> None:
        """
        Initialize a Response message.
        
        Args:
            statusCode: HTTP status code
            reasonPhrase: HTTP reason phrase
        """
        super().__init__()
        self.statusCode = int(statusCode)
        self.reasonPhrase = reasonPhrase

    def __str__(self) -> str:
        """
        Encode message to string.
        
        The format is:
        STATUS_CODE REASON_PHRASE
        Header: value
        
        body
        """
        parts = [f"{self.statusCode} {self.reasonPhrase}"]
        
        for header, value in self.headers.items():
            parts.append(f"{header}: {value}")
        
        parts.append('')  # Empty line before body
        
        if self.body:
            if self.getContentEncoding() == self.ENCODING_UTF8:
                if isinstance(self.body, bytes):
                    parts.append(self.body.decode('utf-8'))
                else:
                    parts.append(self.body)
            else:
                if isinstance(self.body, bytes):
                    parts.append(self.body.decode('latin-1'))
                else:
                    parts.append(self.body)
        
        return SEPARATOR.join(parts)

    def getStatusCode(self) -> int:
        """Get the HTTP status code."""
        return self.statusCode

    def getReasonPhrase(self) -> str:
        """Get the HTTP reason phrase."""
        return self.reasonPhrase

    def isResponse(self) -> bool:
        """Check if this is a response."""
        return True


def parse(data: str) -> Union[Request, Response]:
    """
    Parse a message string into a Message object.
    
    Args:
        data: Message string to parse
        
    Returns:
        Parsed message (Request, Notification, or Response)
        
    Raises:
        Exception: If message format is invalid
    """
    lines = data.split(SEPARATOR)

    # Try to match request line (request or notification)
    m = REQUESTLINE_REGEXP.match(lines[0])
    if m:
        # This is a request
        message: Union[Request, Response] = Request(
            method=m.group('method').upper(),
            uri=Uri(m.group('uri')),
            protocol=m.group('protocol'),
            version=m.group('version')
        )
    else:
        # Try to match status line (response)
        m = STATUSLINE_REGEXP.match(lines[0])
        if not m:
            raise Exception(f"Invalid message first line ({lines[0]}) - not a response, not a request")
        # This is a response
        message = Response(
            statusCode=m.group('status'),
            reasonPhrase=m.group('reason')
        )

    # Common part: parse headers and body
    i = 1
    for header_line in lines[1:]:
        i += 1
        header_line = header_line.strip()
        if not header_line:
            break  # reached body

        m = HEADERLINE_REGEXP.match(header_line)
        if m:
            message.setHeader(m.group('header'), m.group('value'))
        else:
            raise Exception(f"Invalid header in message ({header_line})")

    # Body - raw, no additional decoding or interpretation.
    # Use getApplicationBody() for that.
    body_lines = lines[i:]
    if body_lines:
        message.setBody(SEPARATOR.join(body_lines))

    # Done
    return message
