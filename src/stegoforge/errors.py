"""Typed errors.

Every failure mode is explicit so the report can say *why* something was not
checked, instead of printing nothing and letting the user assume "clean".
"""
from __future__ import annotations


class StegoForgeError(Exception):
    """Base class for all StegoForge errors."""


class UnsupportedFormat(StegoForgeError):
    """The bytes are not a container this build can parse."""


class TruncatedStructure(StegoForgeError):
    """A chunk or segment claims more bytes than the file contains."""


class CapExceeded(StegoForgeError):
    """Input or intermediate output exceeded a documented size cap."""


class ToolFailure(StegoForgeError):
    """An external tool was present but failed or timed out."""


class InvalidRegion(StegoForgeError):
    """A selected rectangle is malformed or does not fit the image."""


class DecodeFailure(StegoForgeError):
    """The container parsed, but the pixel data could not be decoded."""
