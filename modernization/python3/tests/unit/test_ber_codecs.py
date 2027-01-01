"""Wire-vector tests for the Python 3 BER runtime and protocol codecs."""

import importlib.util
import sys
from pathlib import Path

import pytest


PROFILES_ROOT = Path(__file__).parents[2] / "te_profiles"
RUNTIME_ROOT = PROFILES_ROOT / "python3"
PLUGIN_ROOT = PROFILES_ROOT.parent / "plugins"


def load_module(name):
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


def clear_modules():
    for name in list(sys.modules):
        if name == "CodecManager" or name.startswith("plugins.codecs."):
            del sys.modules[name]


@pytest.fixture
def codecs():
    clear_modules()
    manager = load_module("CodecManager")
    manager.TheInstance = manager.CodecManager()
    for name in ("MapCodec", "SnmpCodecs", "TcapCodec"):
        load_module(f"plugins.codecs.{name}")
    yield manager
    clear_modules()


@pytest.mark.parametrize(
    "codec_name,hex_value",
    [
        (
            "snmp.v1",
            "303a02010004067075626c6963a42d06052a030405064004c0c1c2c3020106020163430137301530130605330c0d0e0f040a74657374737472696e67",
        ),
        (
            "snmp.v1",
            "302602010004067075626c6963a01902044ccdf1d1020100020100300b300906052a030405060500",
        ),
        (
            "snmp.v1",
            "302b02010004067075626c6963a21e020444ffe33e0201020201013010300e06052a03040506040568656c6c6f",
        ),
        (
            "snmp.v2c",
            "305902010104067075626c6963a74c020406307627020100020100303e300f06082b0601020101030043030e87bf3013060a2b06010603010104010006052a03040506301606092b060106030101050004094a7573742068657265",
        ),
        (
            "snmp.v2c",
            "302602010104067075626c6963a2190204031cd52c020100020100300b300906052a030405068000",
        ),
        ("map.RoutingInfoForSM-Arg", "30158007910026151101008101ff820791261010101010"),
        (
            "tcap",
            "62644804000227846b3e283c060700118605010101a031602fa109060704000001001302be222820060704000001010101a015a01380099622123008016901f98106a807000000016c1ca11a02010102013b301204010f0405a3986c36028006a80700000001",
        ),
        (
            "tcap",
            "626a48042f3b46026b3a2838060700118605010101a02d602b80020780a109060704000001001302be1a2818060704000001010101a00da00b80099656051124006913f66c26a12402010102013b301c04010f040eaa180da682dd6c31192d36bbdd468007917267415827f2",
        ),
    ],
)
def test_legacy_ber_vectors_round_trip_exactly(codecs, codec_name, hex_value):
    original = bytes.fromhex(hex_value)
    decoded, _ = codecs.decode(codec_name, original)
    encoded, _ = codecs.encode(codec_name, decoded)
    assert encoded == original
    redecoded, _ = codecs.decode(codec_name, encoded)
    assert redecoded == decoded


def test_dialogue_pdu_semantic_round_trip(codecs):
    original = bytes.fromhex("601aa109060704000001001902be0d280ba009a00780059691214365")
    decoded, _ = codecs.decode("tcap.DialoguePDU", original)
    encoded, _ = codecs.encode("tcap.DialoguePDU", decoded)
    redecoded, _ = codecs.decode("tcap.DialoguePDU", encoded)
    assert redecoded == decoded


def test_map_response_direct_encoding_uses_binary_octets(codecs):
    template = {
        "imsi": b"\x91\x10\x32\x54",
        "locationInfoWithLMSI": {
            "lmsi": b"\x01\x02\x03\x04",
            "networkNode-Number": b"\x91\x22\x22\x22\x22\x22",
        },
    }
    encoded, _ = codecs.encode("map.RoutingInfoForSM-Res", template)
    assert encoded.hex() == "3016040491103254a00e8106912222222222040401020304"
    decoded, _ = codecs.decode("map.RoutingInfoForSM-Res", encoded)
    assert decoded == template


def test_ber_primitive_encodings(codecs):
    asn1 = load_module("plugins.codecs.ber.Yapasn1")
    assert asn1.encode(asn1.INTEGER, 0) == b"\x02\x01\x00"
    assert asn1.encode(asn1.INTEGER, -1) == b"\x02\x01\xff"
    assert asn1.encode(asn1.INTEGER, 128) == b"\x02\x02\x00\x80"
    assert asn1.decode(asn1.INTEGER, b"\x02\x02\x00\x80") == 128
    assert asn1.encode(asn1.OBJECT_IDENTIFIER, "1.2.3.4.5") == b"\x06\x04\x2a\x03\x04\x05"
    assert asn1.decode(asn1.OBJECT_IDENTIFIER, b"\x06\x04\x2a\x03\x04\x05") == "1.2.3.4.5"
    assert asn1.decode(asn1.OBJECT_IDENTIFIER, b"\x06\x02\x50\x01") == "2.0.1"
    assert asn1.encode(asn1.OCTSTRING, b"\x00\xff") == b"\x04\x02\x00\xff"
    assert asn1.decode(asn1.OCTSTRING, b"\x04\x02\x00\xff") == b"\x00\xff"


def test_ber_length_tag_and_bitstring_edges(codecs):
    asn1 = load_module("plugins.codecs.ber.Yapasn1")
    assert asn1.decode_len_ber(b"\x80") == (None, 1)
    assert asn1.decode_len_ber(b"\x81\x80") == (128, 2)
    assert asn1.decode_tag_ber(b"\x1f\x81\x00") == ((0, 128), 3)
    assert asn1.encode_tag_ber((0, 128)) == b"\x1f\x81\x00"

    bits = asn1.BITSTRING_class([("first", 0), ("last", 8)], None, None)
    encoded = asn1.encode(bits, {"first": True, "last": True})
    assert encoded == b"\x03\x03\x07\x80\x80"
    assert asn1.decode(bits, encoded) == {"first": True, "last": True}

    sequence = asn1.SEQUENCE(
        [("value", None, asn1.OCTSTRING, 0, None)], seq_name="Example"
    )
    encoded = asn1.encode(sequence, {"value": b"abc"})
    assert encoded == b"\x30\x05\x04\x03abc"
    assert asn1.decode(sequence, encoded) == {"value": b"abc"}
