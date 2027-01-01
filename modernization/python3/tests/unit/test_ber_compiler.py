"""Regression tests for the Python 3 ASN.1 compiler and generated BER modules."""

import ast
import contextlib
import importlib
import io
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


@pytest.fixture
def compiler_modules():
    for name in list(sys.modules):
        if name == "plugins" or name.startswith("plugins.codecs.ber"):
            del sys.modules[name]
    compiler = load_module("plugins.codecs.ber.compiler")
    py_output = load_module("plugins.codecs.ber.py_output")
    asn1 = load_module("plugins.codecs.ber.Yapasn1")
    yield compiler, py_output, asn1
    for name in list(sys.modules):
        if name == "plugins" or name.startswith("plugins.codecs.ber"):
            del sys.modules[name]


def generate(py_output, source, name="generated"):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        py_output.parse_and_output(source, f"{name}.asn", {}, "explicit")
    return output.getvalue()


def assignment_expressions(source):
    tree = ast.parse(source)
    return {
        node.targets[0].id: ast.dump(node.value, include_attributes=False)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
    }


def load_generated(tmp_path, py_output, asn1, source, name="generated"):
    package_name = f"generated_ber_{name}"
    package = tmp_path / package_name
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "Yapasn1.py").write_text(Path(asn1.__file__).read_text())
    (package / f"{name}.py").write_text(generate(py_output, source, name))
    sys.path.insert(0, str(tmp_path))
    try:
        return importlib.import_module(f"{package_name}.{name}")
    finally:
        sys.path.pop(0)


def test_compiler_generates_package_relative_declarations(compiler_modules):
    _, py_output, _ = compiler_modules
    generated = generate(
        py_output,
        "SimpleTest DEFINITIONS ::= BEGIN\n"
        "Value ::= SEQUENCE { number INTEGER, text OCTET STRING }\n"
        "END\n",
    )
    assert "from . import Yapasn1 as asn1" in generated
    assert "Value=asn1.SEQUENCE" in generated
    compile(generated, "generated.py", "exec")


def test_compiler_generates_recursive_declarations_and_round_trips(
    compiler_modules, tmp_path
):
    _, py_output, asn1 = compiler_modules
    module = load_generated(
        tmp_path,
        py_output,
        asn1,
        "RecursiveTest DEFINITIONS ::= BEGIN\n"
        "Node ::= SEQUENCE { value INTEGER, next Node OPTIONAL }\n"
        "END\n",
        "recursive",
    )
    value = {"value": 1, "next": {"value": 2}}
    encoded = asn1.encode(module.Node, value)
    assert encoded == bytes.fromhex("30080201013003020102")
    assert asn1.decode(module.Node, encoded) == value


def test_compiler_generates_mutual_and_tagged_recursive_declarations(
    compiler_modules, tmp_path
):
    _, py_output, asn1 = compiler_modules
    mutual = load_generated(
        tmp_path,
        py_output,
        asn1,
        "MutualTest DEFINITIONS ::= BEGIN\n"
        "A ::= SEQUENCE { b B OPTIONAL }\n"
        "B ::= SEQUENCE { a A OPTIONAL }\n"
        "END\n",
        "mutual",
    )
    value = {"b": {"a": {}}}
    encoded = asn1.encode(mutual.A, value)
    assert asn1.decode(mutual.A, encoded) == value

    tagged = load_generated(
        tmp_path,
        py_output,
        asn1,
        "TaggedTest DEFINITIONS ::= BEGIN\n"
        "Node ::= SEQUENCE { value INTEGER, next [0] IMPLICIT Node OPTIONAL }\n"
        "END\n",
        "tagged",
    )
    value = {"value": 1, "next": {"value": 2}}
    encoded = asn1.encode(tagged.Node, value)
    assert encoded == bytes.fromhex("3008020101a003020102")
    assert asn1.decode(tagged.Node, encoded) == value


def test_compiler_handles_hyphenated_recursive_identifiers(
    compiler_modules, tmp_path
):
    _, py_output, asn1 = compiler_modules
    module = load_generated(
        tmp_path,
        py_output,
        asn1,
        "HyphenTest DEFINITIONS ::= BEGIN\n"
        "My-Node ::= SEQUENCE { value INTEGER, next My-Node OPTIONAL }\n"
        "END\n",
        "hyphen",
    )
    value = {"value": 1, "next": {"value": 2}}
    encoded = asn1.encode(module.My_Node, value)
    assert asn1.decode(module.My_Node, encoded) == value


@pytest.mark.parametrize(
    "source_name,module_name,tag_mode",
    [
        ("tcap.asn", "TcapAsn.py", "implicit"),
        ("MAP-All.asn", "MapAsn.py", "implicit"),
        ("DialoguePDUs.asn", "TcapDialoguePdusAsn.py", "explicit"),
        ("RFC1157-SMI.asn", "Snmpv1Asn.py", "explicit"),
        ("RFC2578-SMIv2.asn", "Snmpv2cAsn.py", "explicit"),
    ],
)
def test_compiler_reproduces_committed_declarations(
    compiler_modules, source_name, module_name, tag_mode
):
    _, py_output, _ = compiler_modules
    source = PLUGIN_ROOT / "codecs" / "ber" / "asn" / source_name
    # Use the same tag mode as the checked-in declaration header.
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        py_output.parse_and_output(source.read_text(), str(source), {}, tag_mode)
    committed = (PLUGIN_ROOT / "codecs" / "ber" / module_name).read_text()
    assert assignment_expressions(output.getvalue()) == assignment_expressions(committed)


def test_compiler_import_does_not_write_parser_artifacts(compiler_modules, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in list(sys.modules):
        if name == "plugins" or name.startswith("plugins.codecs.ber"):
            del sys.modules[name]
    compiler = load_module("plugins.codecs.ber.compiler")
    assert not (tmp_path / "parser.out").exists()
    assert not (tmp_path / "parsetab.py").exists()
    assert len(compiler.yacc.parser.productions) == 212


def test_bundled_lexer_supports_python3_state_names():
    lex = load_module("plugins.codecs.ber.lex")
    namespace = {
        "tokens": ["NUMBER", "WORD"],
        "states": (("OTHER", "exclusive"),),
        "t_ignore": " ",
        "t_NUMBER": r"\d+",
        "t_WORD": r"[a-z]+",
        "t_OTHER_NUMBER": r"\d+",
        "t_OTHER_WORD": r"[a-z]+",
        "t_OTHER_ignore": " ",
    }
    lexer = lex.lex(object=type("LexerDefinition", (), namespace))
    lexer.input("123 abc")
    assert [(token.type, token.value) for token in iter(lexer.token, None)] == [
        ("NUMBER", "123"),
        ("WORD", "abc"),
    ]
    lexer.begin("OTHER")
    lexer.input("456 def")
    assert [(token.type, token.value) for token in iter(lexer.token, None)] == [
        ("NUMBER", "456"),
        ("WORD", "def"),
    ]


def test_lexer_accepts_asn1_punctuation(compiler_modules):
    compiler, _, _ = compiler_modules
    compiler.lexer.input("A ::= [0] IMPLICIT INTEGER")
    tokens = []
    while True:
        token = compiler.lexer.token()
        if token is None:
            break
        tokens.append(token.type)
    assert tokens == [
        "UCASE_IDENT",
        "GETS",
        "LBRACK",
        "NUMBER",
        "RBRACK",
        "IMPLICIT",
        "INTEGER",
    ]
