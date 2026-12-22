"""Provider-independent AI interface. Concrete providers are supplied by host integrations."""
from abc import ABC, abstractmethod
from typing import Sequence

from agent_core.core.types import Message, ProviderError, ProviderResponse, ToolDefinition

__all__ = ["AIProvider", "ProviderError"]


class AIProvider(ABC):
    """Contract: translate neutral messages/tools to a vendor API and return a *validated*, neutral response.

    Implementations must raise ProviderError(code) for every failure (timeout, transport, bad status,
    malformed response) and must never include secrets or raw vendor error text in the code.
    """

    @abstractmethod
    def generate(self, messages: Sequence[Message], tools: Sequence[ToolDefinition]) -> ProviderResponse:
        ...
