# -*- coding: utf-8 -*-
"""Legacy ATS profile identification.

The legacy profile recognizes ATS sources written for the original Testerman
runtime. TE generation is intentionally not implemented yet.
"""

from te_profiles.errors import ProfileNotImplementedError
from .generator import TEGenerator

__version__ = "1.0.0"
__all__ = ["TEGenerator", "ProfileNotImplementedError"]
