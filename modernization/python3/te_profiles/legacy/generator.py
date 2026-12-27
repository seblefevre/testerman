# -*- coding: utf-8 -*-
"""Legacy ATS profile identification and unimplemented TE generation."""

import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, Optional

from te_profiles.errors import ProfileNotImplementedError
from te_profiles.metadata import normalize_metadata


class TEGenerator:
    """Identify legacy ATS sources; TE generation is not implemented yet."""

    # These patterns cover the original Testerman ATS runtime, including its
    # Python 2 syntax and XML metadata. They are deliberately conservative so
    # the Python 3 profile is not mistaken for legacy input.
    DETECTION_PATTERNS = (
        re.compile(r"^#\s*<metadata\s+version=[\"']1\.0[\"']", re.MULTILINE),
        re.compile(r"^\s*print\s+[^\(]", re.MULTILINE),
        re.compile(r"^\s*except\s+[^:]+,\s*\w+\s*:", re.MULTILINE),
        re.compile(r"\b(?:basestring|xrange|unicode|long)\b"),
        re.compile(r"\.has_key\s*\("),
        re.compile(r"\.iteritems\s*\("),
        re.compile(r"\.iterkeys\s*\("),
        re.compile(r"\.itervalues\s*\("),
    )

    def __init__(self, te_profiles_root: str):
        self.te_profiles_root = te_profiles_root

    @classmethod
    def matches(cls, ats_source: str) -> bool:
        """Return whether the source uses the legacy ATS profile."""
        return any(pattern.search(ats_source) for pattern in cls.DETECTION_PATTERNS)

    @classmethod
    def parse_metadata(cls, ats_source: str) -> Optional[Dict[str, Any]]:
        """Parse the XML metadata block used by legacy ATS sources."""
        match = re.search(
            r"^#\s*__METADATA__BEGIN__\s*\n(.*?)^#\s*__METADATA__END__",
            ats_source,
            re.MULTILINE | re.DOTALL,
        )
        if not match:
            return None

        xml_source = "\n".join(
            line[1:].lstrip()
            for line in match.group(1).splitlines()
            if line.startswith("#")
        )
        try:
            root = ET.fromstring(xml_source)
        except ET.ParseError:
            return None
        if root.tag != "metadata":
            return None

        def text(element, tag, default=""):
            child = element.find(tag)
            return child.text if child is not None and child.text is not None else default

        parameters = []
        for parameter in root.findall("./parameters/parameter"):
            parameters.append({
                "name": parameter.get("name"),
                "default": parameter.get("default", ""),
                "type": parameter.get("type", "string"),
                "description": parameter.text or "",
            })

        groups = [
            group.get("name")
            for group in root.findall("./groups/group")
            if group.get("name")
        ]
        prerequisites = text(root, "prerequisites")

        return normalize_metadata({
            "description": text(root, "description"),
            "prerequisites": prerequisites,
            "parameters": parameters,
            "groups": groups,
        }, "legacy")

    def create_te(
        self,
        job_id: str,
        ats_source: str,
        ats_file: str,
        ats_profile: str = "legacy",
    ) -> Dict[str, str]:
        """Fail explicitly because legacy TE generation is not implemented."""
        raise ProfileNotImplementedError(ats_profile)
