# -*- coding: utf-8 -*-
"""TTCN-3 ATS profile placeholder.

The TTCN-3 lexer, parser, and runtime are present in ``TTCN3.py``, but ATS
metadata parsing, autodetection, and TE generation are not implemented yet.
"""

from typing import Dict

from te_profiles.errors import ProfileNotImplementedError


class TEGenerator:
    """Placeholder for the future TTCN-3 TE generator."""

    def __init__(self, te_profiles_root: str):
        self.te_profiles_root = te_profiles_root

    def create_te(
        self,
        job_id: str,
        ats_source: str,
        ats_file: str,
        ats_profile: str = "ttcn3",
    ) -> Dict[str, str]:
        """Fail explicitly because TTCN-3 TE generation is not implemented."""
        raise ProfileNotImplementedError(ats_profile)
