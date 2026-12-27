# -*- coding: utf-8 -*-
"""Errors shared by ATS profile identification and TE generation."""


class ProfileNotImplementedError(NotImplementedError):
    """Raised when a known ATS profile has no TE generator implementation."""

    def __init__(self, profile: str):
        self.profile = profile
        super().__init__("This profile is not implemented yet")
