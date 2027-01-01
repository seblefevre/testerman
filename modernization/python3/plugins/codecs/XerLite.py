# -*- coding: utf-8 -*-
"""Small XER-like XML codec using only the Python standard library."""

import io
import xml.dom.minidom

try:
    from ._codec import CodecManager, as_bytes
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_bytes


def writexml(doc, prolog=True, encoding=None, indent="", addindent="", newl=""):
    """Serialize a DOM document with optional prolog and encoding."""
    output = io.StringIO()
    if prolog:
        if encoding is None:
            output.write('<?xml version="1.0" ?>%s' % newl)
        else:
            output.write('<?xml version="1.0" encoding="%s"?>%s' % (encoding, newl))
    for node in doc.childNodes:
        node.writexml(output, indent, addindent, newl)
    value = output.getvalue()
    if encoding is not None:
        return value.encode(encoding)
    return value


class XerLiteCodec(CodecManager.Codec):
    """Encode and decode the legacy XER-lite tuple representation."""

    def encode(self, template):
        root_tag, value = template
        dom = xml.dom.minidom.getDOMImplementation().createDocument(None, root_tag, None)
        self._encode(dom, dom.documentElement, value)
        encoding = self.getProperty("encoding", "utf-8")
        if self.getProperty("canonical", False):
            result = writexml(
                dom,
                prolog=self.getProperty("write_prolog", True),
                encoding=encoding,
            )
        else:
            result = writexml(
                dom,
                prolog=self.getProperty("write_prolog", True),
                encoding=encoding,
                addindent="\t",
                newl="\n",
            )
        return result, "XML data"

    def _encode(self, doc, element, value):
        if isinstance(value, list):
            for tag, child_value in value:
                child = doc.createElement(tag)
                self._encode(doc, child, child_value)
                element.appendChild(child)
        else:
            element.appendChild(doc.createTextNode(str(value)))

    def decode(self, data):
        dom = xml.dom.minidom.parseString(as_bytes(data))
        return self._decode(dom.documentElement), "XML data"

    def _decode(self, element):
        children = []
        for node in element.childNodes:
            if node.nodeType == node.ELEMENT_NODE:
                children.append(self._decode(node))
            elif node.nodeType == node.TEXT_NODE and node.nodeValue.strip():
                return element.tagName, node.nodeValue.strip()
        return element.tagName, children


CodecManager.registerCodecClass("xer.lite", XerLiteCodec)
CodecManager.alias("xer.noprolog", "xer.lite", write_prolog=False)
CodecManager.alias("xer.iso", "xer.lite", encoding="iso-8859-1")
CodecManager.alias("xer.canonical", "xer.lite", canonical=True)
