"""grok-x-search: search X with Grok's live X search, from the CLI."""

from .api import DEFAULT_MODEL, GrokXSearchError, search

__all__ = ["DEFAULT_MODEL", "GrokXSearchError", "search"]
__version__ = "0.1.0"
