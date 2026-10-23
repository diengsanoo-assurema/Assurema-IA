"""Structures de données métier (conversations, leads, tickets, base de connaissances)."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from .types import AgentType, Channel, ConversationState

MAX_CONVERSATION_MESSAGES = 100
TRIMMED_CONVERSATION_MESSAGES = 50


@dataclass
class Message:
    id: str
    content: str
    role: str  # "user" ou "agent"
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict = field(default_factory=dict)


@dataclass
class Conversation:
    id: str
    user_id: str
    channel: Channel
    agent_type: AgentType
    state: ConversationState = ConversationState.GREETING
    messages: List[Message] = field(default_factory=list)
    context: Dict = field(default_factory=dict)
    active: bool = True
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def add_message(self, message: Message):
        self.messages.append(message)
        self.updated_at = datetime.now()
        if len(self.messages) > MAX_CONVERSATION_MESSAGES:
            self.messages = self.messages[-TRIMMED_CONVERSATION_MESSAGES:]


@dataclass
class Lead:
    id: str
    name: str = ""
    email: str = ""
    phone: str = ""
    company: str = ""
    score: float = 0.0
    budget: str = ""
    authority: str = ""
    need: str = ""
    timeline: str = ""
    status: str = "new"
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class Ticket:
    id: str
    user_id: str
    subject: str
    description: str
    priority: str = "medium"
    status: str = "open"
    category: str = ""
    resolution: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    resolved_at: Optional[datetime] = None


@dataclass
class KnowledgeArticle:
    id: str
    title: str
    content: str
    category: str
    tags: List[str]
    created_at: datetime = field(default_factory=datetime.now)


def new_id() -> str:
    return str(uuid.uuid4())
