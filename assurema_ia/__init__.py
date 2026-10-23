"""Assurema-IA : agents IA de vente et de support client."""

from .api import AgentAPI
from .orchestrator import Orchestrator
from .store import InMemoryStore, SQLiteStore, Store
from .types import AgentType, Channel, ConversationState, Sentiment

__all__ = [
    "AgentAPI",
    "Orchestrator",
    "Store",
    "InMemoryStore",
    "SQLiteStore",
    "AgentType",
    "Channel",
    "ConversationState",
    "Sentiment",
]

__version__ = "0.2.0"
