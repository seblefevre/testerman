"""Regression tests for codecs ported from the legacy Python 2 plugin tree."""

import importlib.util
import sys
from pathlib import Path

import pytest


PROFILES_ROOT = Path(__file__).parents[2] / "te_profiles"
RUNTIME_ROOT = PROFILES_ROOT / "python3"
PLUGIN_ROOT = PROFILES_ROOT.parent / "plugins"


def load_module(name):
    """Load a TE runtime or shared plugin module with its dependencies."""
    sys.path.insert(0, str(RUNTIME_ROOT))
    sys.path.insert(0, str(PROFILES_ROOT.parent))
    try:
        if name.startswith("plugins.codecs."):
            path = PLUGIN_ROOT.joinpath(*name.split(".")[1:]).with_suffix(".py")
        else:
            path = RUNTIME_ROOT / f"{name}.py"
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)
        sys.path.pop(0)


def clear_codec_modules():
    """Remove cached codec modules so each fixture gets a fresh manager."""
    for name in list(sys.modules):
        if name == "CodecManager" or name.startswith("plugins.codecs."):
            del sys.modules[name]


@pytest.fixture
def codecs():
    clear_codec_modules()
    manager = load_module("CodecManager")
    manager.TheInstance = manager.CodecManager()
    for name in (
        "Gzip",
        "Http",
        "MapCodec",
        "Rtsp",
        "Sdp",
        "Sip",
        "SipBasic",
        "SmsTpdu",
        "SnmpCodecs",
        "TcapCodec",
        "Telephony",
        "XerLite",
    ):
        load_module(f"plugins.codecs.{name}")
    yield manager
    clear_codec_modules()


def test_gzip_round_trip_uses_bytes(codecs):
    encoded, _ = codecs.encode("gzip", b"hello\x00world")
    assert isinstance(encoded, bytes)
    assert codecs.decode("gzip", encoded) == (b"hello\x00world", None)


def test_http_request_and_response_incremental_decoding(codecs):
    request, _ = codecs.encode(
        "http.request", {"method": "GET", "url": "/", "headers": {}}
    )
    assert request.startswith(b"GET / HTTP/1.1\r\n")
    status, _, decoded, _ = codecs.incrementalDecode("http.request", request, True)
    assert status == codecs.IncrementalCodec.DECODING_OK
    assert decoded["method"] == "GET"

    response, _ = codecs.encode(
        "http.response",
        {"status": 200, "reason": "OK", "headers": {}, "body": b"hello"},
    )
    status, _, decoded, _ = codecs.incrementalDecode("http.response", response, True)
    assert status == codecs.IncrementalCodec.DECODING_OK
    assert decoded["body"] == b"hello"

    chunked, _ = codecs.encode(
        "http.response",
        {
            "status": 200,
            "reason": "OK",
            "headers": {"Transfer-Encoding": "chunked"},
            "body": b"hello",
        },
    )
    status, _, decoded, _ = codecs.incrementalDecode("http.response", chunked, True)
    assert status == codecs.IncrementalCodec.DECODING_OK
    assert decoded["body"] == b"hello"


def test_rtsp_and_sdp_round_trip(codecs):
    request, _ = codecs.encode(
        "rtsp.request",
        {
            "method": "DESCRIBE",
            "uri": "rtsp://example.test/stream",
            "headers": {"Accept": "application/sdp"},
        },
    )
    decoded, _ = codecs.decode("rtsp.request", request)
    assert decoded["method"] == "DESCRIBE"
    assert decoded["headers"]["Accept"] == "application/sdp"

    response, _ = codecs.encode(
        "rtsp.response",
        {
            "status": 200,
            "reason": "OK",
            "headers": {"Content-Type": "application/sdp"},
            "body": "v=0\n",
        },
        lower_case=True,
    )
    decoded, _ = codecs.decode("rtsp.response", response, lower_case=True)
    assert decoded["status"] == 200
    assert decoded["headers"]["content-type"] == "application/sdp"

    sdp, _ = codecs.encode(
        "sdp",
        {
            "originator": "- 1 2 IN IP4 127.0.0.1",
            "media": [
                {
                    "name_transport": "audio 5000 RTP/AVP 0",
                    "attributes": ["sendrecv"],
                }
            ],
        },
    )
    decoded, _ = codecs.decode("sdp", sdp)
    assert decoded["media"][0]["name_transport"] == "audio 5000 RTP/AVP 0"
    assert decoded["media"][0]["attributes"] == ["sendrecv"]


def test_sip_basic_and_structured_sip_round_trip(codecs):
    basic, _ = codecs.encode(
        "sip.basic",
        {
            "__type": "request",
            "__message": "INVITE",
            "__requesturi": "sip:user@example.test",
            "Via": "SIP/2.0/UDP example.test",
        },
    )
    decoded, _ = codecs.decode("sip.basic", basic)
    assert decoded["__message"] == "INVITE"
    assert basic.count("content-length") == 1

    structured, _ = codecs.encode(
        "sip",
        {
            "requestLine": {
                "method": "INVITE",
                "requestUri": {"scheme": "sip:", "hostPort": {"host": "example.test"}},
                "sipVersion": "SIP/2.0",
            },
            "messageHeaders": {
                "Via": {
                    "fieldName": "Via",
                    "fieldValue": {
                        "sentProtocol": {
                            "protocolName": "SIP",
                            "protocolVersion": "2.0",
                            "transport": "UDP",
                        },
                        "sentBy": {"host": "example.test", "port": 5060},
                    },
                }
            },
        },
    )
    decoded, _ = codecs.decode("sip", structured)
    assert decoded["requestLine"]["method"] == "INVITE"
    assert decoded["messageHeaders"]["Via"]["fieldValue"][0]["sentBy"]["port"] == 5060


def test_legacy_sip_sample_decodes_and_reencodes(codecs):
    sample = (
        "INVITE sip:146127953@esg SIP/2.0\r\n"
        "Via: SIP/2.0/UDP 172.16.4.238:57516;branch=z9hG4bK-test;rport\r\n"
        "Max-Forwards: 70\r\n"
        "Contact: <sip:seb@172.16.4.238:57516>\r\n"
        "To: \"146127953\"<sip:146127953@esg>\r\n"
        "From: \"Seb\"<sip:seb@esg>;tag=f4287c66\r\n"
        "Call-ID: test-call-id\r\n"
        "CSeq: 1 INVITE\r\n"
        "Allow: INVITE, ACK,\r\n"
        "Allow: CANCEL, OPTIONS\r\n"
        "Content-Type: application/sdp\r\n"
        "Content-Length: 4\r\n"
        "\r\n"
        "v=0\r\n"
    )
    structured, _ = codecs.decode("sip", sample)
    assert structured["requestLine"]["method"] == "INVITE"
    assert structured["messageHeaders"]["Allow"]["fieldValue"] == [
        "INVITE", "ACK", "CANCEL", "OPTIONS"
    ]
    reencoded, _ = codecs.encode("sip", structured)
    decoded_again, _ = codecs.decode("sip", reencoded)
    assert decoded_again["requestLine"] == structured["requestLine"]
    assert decoded_again["messageBody"] == structured["messageBody"]
    assert {
        name: header["fieldValue"]
        for name, header in decoded_again["messageHeaders"].items()
    } == {
        name: header["fieldValue"]
        for name, header in structured["messageHeaders"].items()
    }

    basic, _ = codecs.decode("sip.basic", sample)
    assert basic["__message"] == "INVITE"
    assert basic["allow"] == "INVITE\nACK\nCANCEL\nOPTIONS"
    basic_reencoded, _ = codecs.encode("sip.basic", basic)
    basic_again, _ = codecs.decode("sip.basic", basic_reencoded)
    assert {
        key: value for key, value in basic_again.items() if key != "content-length"
    } == {
        key: value for key, value in basic.items() if key != "content-length"
    }


def test_telephony_and_sms_vectors(codecs):
    encoded, _ = codecs.encode("tbcd", "123")
    assert encoded == b"\x21\xf3"
    assert codecs.decode("tbcd", encoded)[0] == "123"

    packed, _ = codecs.encode("packed.7bit", "hellohello")
    assert packed.hex() == "e8329bfd4697d9ec37"
    assert codecs.decode("packed.7bit", packed)[0] == "hellohello"

    address, _ = codecs.encode(
        "gsm.AddressString",
        {
            "digits": "1234",
            "numberingPlanIndicator": "isdn",
            "natureOfAddress": "international",
        },
    )
    assert address == b"\x91\x21\x43"
    assert codecs.decode("gsm.AddressString", address)[0]["digits"] == "1234"

    sms, _ = codecs.encode(
        "sms.tpdu.SMS-DELIVER",
        {
            "TP-Originating-Address": {
                "typeOfNumber": "international",
                "numberingPlanIndication": "isdn",
                "digits": "12345",
            },
            "TP-Protocol-Identifier": 0,
            "TP-Data-Coding-Scheme": 0,
            "TP-Service-Centre-Time-Stamp": {
                "year": 24,
                "month": 1,
                "day": 2,
                "hour": 3,
                "minute": 4,
                "second": 5,
                "timezone": 0,
            },
            "TP-User-Data": b"hello",
        },
    )
    decoded, _ = codecs.decode("sms.tpdu.SMS-DELIVER", sms)
    assert decoded["TP-Originating-Address"]["digits"] == "12345"
    assert decoded["TP-User-Data"] == b"hello"
    assert codecs.encode("sms.tpdu.SMS-DELIVER", decoded)[0] == sms


def test_xer_lite_and_gsm_alphabet(codecs):
    template = ("name", [("givenName", "John"), ("familyName", "Smith")])
    encoded, _ = codecs.encode("xer.lite", template)
    assert isinstance(encoded, bytes)
    assert codecs.decode("xer.lite", encoded)[0] == template

    gsm = load_module("plugins.codecs.gsm0338")
    assert gsm.decode(gsm.encode("Hello €")) == "Hello €"
    assert gsm.encode("Hello €").hex().endswith("1b65")
