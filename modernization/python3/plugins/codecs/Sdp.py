# -*- coding: utf-8 -*-
"""Session Description Protocol (SDP) codec for Python 3."""

try:
    from ._codec import CodecManager, as_text, text_value
except ImportError:  # Support loading this file as a top-level plugin module.
    from _codec import CodecManager, as_text, text_value


class SdpCodec(CodecManager.Codec):
    """Encode and decode the Testerman SDP message structure."""

    def __init__(self):
        super().__init__()
        self.setDefaultProperty("version", "0")
        self.setDefaultProperty("name", "Testerman SDP")

    def encode(self, template):
        version = template.get("version", self["version"])
        originator = template.get("originator")
        name = template.get("name", self["name"])
        if not version or not originator or not name:
            raise ValueError("Missing mandatory SDP parameters: version, originator, or name")

        lines = [
            "v=%s" % text_value(version),
            "o=%s" % text_value(originator),
            "s=%s" % text_value(name),
        ]
        optional_fields = (
            ("information", "i"),
            ("description_uri", "u"),
            ("email_address", "e"),
            ("phone_number", "p"),
            ("connection", "c"),
        )
        for field, prefix in optional_fields:
            if template.get(field):
                lines.append("%s=%s" % (prefix, text_value(template[field])))
        for value in template.get("bandwidths", []):
            lines.append("b=%s" % text_value(value))
        if template.get("key"):
            lines.append("k=%s" % text_value(template["key"]))
        for value in template.get("attributes", []):
            lines.append("a=%s" % text_value(value))
        if template.get("time"):
            lines.append("t=%s" % text_value(template["time"]))
        for value in template.get("repeats", []):
            lines.append("r=%s" % text_value(value))

        for media in template.get("media", []):
            transport = media.get("name_transport", media.get("media_transport"))
            if transport is None:
                raise ValueError("Missing mandatory SDP media transport")
            lines.append("m=%s" % text_value(transport))
            for field, prefix in (("title", "i"), ("connection", "c")):
                if field in media:
                    lines.append("%s=%s" % (prefix, text_value(media[field])))
            for value in media.get("bandwidths", []):
                lines.append("b=%s" % text_value(value))
            if "key" in media:
                lines.append("k=%s" % text_value(media["key"]))
            for value in media.get("attributes", []):
                lines.append("a=%s" % text_value(value))
        return "\n".join(lines), "SDP"

    def decode(self, data):
        text = as_text(data)
        decoded = {
            "repeats": [],
            "bandwidths": [],
            "attributes": [],
            "media": [],
        }
        media = None
        for line in text.splitlines():
            if line.startswith("m="):
                media = {"name_transport": line[2:], "bandwidths": [], "attributes": []}
                decoded["media"].append(media)
                continue
            if media is None:
                fields = {
                    "v": "version",
                    "o": "originator",
                    "s": "name",
                    "i": "information",
                    "u": "description_uri",
                    "e": "email_address",
                    "p": "phone_number",
                    "c": "connection",
                    "k": "key",
                    "t": "time",
                }
                if len(line) >= 2 and line[0] in fields and line[1] == "=":
                    decoded[fields[line[0]]] = line[2:]
                elif line.startswith("r="):
                    decoded["repeats"].append(line[2:])
                elif line.startswith("b="):
                    decoded["bandwidths"].append(line[2:])
                elif line.startswith("a="):
                    decoded["attributes"].append(line[2:])
            else:
                if line.startswith("i="):
                    media["title"] = line[2:]
                elif line.startswith("c="):
                    media["connection"] = line[2:]
                elif line.startswith("k="):
                    media["key"] = line[2:]
                elif line.startswith("b="):
                    media["bandwidths"].append(line[2:])
                elif line.startswith("a="):
                    media["attributes"].append(line[2:])
        return decoded, "SDP"


CodecManager.registerCodecClass("sdp", SdpCodec)
