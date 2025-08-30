"""
Custom exceptions for the vibesort library.
"""

class VibesortError(Exception):
    """Base exception class for vibesort library."""
    pass

class APIKeyError(VibesortError):
    """Raised when API key is missing or invalid."""
    pass

class ModelError(VibesortError):
    """Raised when there's an issue with the language model."""
    pass