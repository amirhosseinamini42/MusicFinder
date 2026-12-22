"""Backward-compatible exports for the Agent Core provider contract."""

from agent_core.core.provider import AIProvider, ProviderError

__all__ = ["AIProvider", "ProviderError"]