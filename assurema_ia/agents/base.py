"""Classe de base pour tous les agents."""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from ..models import Conversation
from ..nlp import NLPEngine
from ..types import AgentType, ConversationState


class BaseAgent(ABC):
    """Classe de base pour tous les agents."""

    def __init__(self, name: str, agent_type: AgentType, nlp: Optional[NLPEngine] = None):
        self.id = str(uuid.uuid4())
        self.name = name
        self.agent_type = agent_type
        self.nlp = nlp or NLPEngine()
        self.messages_processed = 0

    @abstractmethod
    async def process(self, message: str,
                       conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        """Traite un message et retourne (réponse, nouvel état, métadonnées)."""
        raise NotImplementedError

    def _create_response(self, text: str, next_state: ConversationState,
                          actions: List[str] = None, data: Dict = None,
                          end_conversation: bool = False) -> Tuple[str, ConversationState, Dict]:
        """Crée une réponse standardisée."""
        self.messages_processed += 1
        return text, next_state, {
            "actions": actions or [],
            "data": data or {},
            "agent_id": self.id,
            "agent_name": self.name,
            "end_conversation": end_conversation,
            "timestamp": datetime.now().isoformat(),
        }
