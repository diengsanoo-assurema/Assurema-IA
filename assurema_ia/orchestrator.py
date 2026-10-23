"""Orchestre les agents et gère le cycle de vie des conversations."""

from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

from .agents import SalesAgent, SupportAgent
from .knowledge_base import KnowledgeBase
from .models import Message, new_id
from .nlp import NLPEngine
from .store import InMemoryStore, Store
from .types import AgentType, Channel

SUPPORT_ROUTING_INTENTS = {"support", "reclamation"}


class Orchestrator:
    """Orchestre les agents et gère les conversations."""

    def __init__(self, store: Optional[Store] = None):
        self.store = store or InMemoryStore()
        self.nlp = NLPEngine()
        self.knowledge_base = KnowledgeBase(store=self.store)
        self.sales_agent = SalesAgent(store=self.store, nlp=self.nlp)
        self.support_agent = SupportAgent(
            store=self.store, nlp=self.nlp, knowledge_base=self.knowledge_base,
        )
        self.agents = {
            AgentType.SALES: self.sales_agent,
            AgentType.SUPPORT: self.support_agent,
        }
        self.metrics = defaultdict(float)

    def _route_new_conversation(self, user_id: str, message_text: str, channel: Channel):
        intent, _ = self.nlp.detect_intent(message_text)
        agent_type = AgentType.SUPPORT if intent in SUPPORT_ROUTING_INTENTS else AgentType.SALES
        return self.store.create_conversation(user_id, channel, agent_type)

    async def handle_message(self, user_id: str, message_text: str,
                              channel: Channel = Channel.WEB) -> Dict[str, Any]:
        """Point d'entrée principal pour traiter un message entrant."""
        start_time = datetime.now()

        conversation = self.store.get_active_user_conversation(user_id)
        if not conversation:
            conversation = self._route_new_conversation(user_id, message_text, channel)

        conversation.add_message(Message(id=new_id(), content=message_text, role="user"))

        agent = self.agents.get(conversation.agent_type, self.sales_agent)
        response_text, new_state, metadata = await agent.process(message_text, conversation)

        conversation.state = new_state
        conversation.context.update(metadata.get("data", {}))
        conversation.add_message(Message(
            id=new_id(), content=response_text, role="agent",
            metadata={"agent_id": agent.id, "agent_type": agent.agent_type.value},
        ))

        if metadata.get("end_conversation"):
            conversation.active = False
        self.store.save_conversation(conversation)

        processing_time = (datetime.now() - start_time).total_seconds()
        self.metrics["total_messages"] += 1
        self.metrics["total_processing_time"] += processing_time

        return {
            "message": response_text,
            "conversation_id": conversation.id,
            "state": new_state.value,
            "agent_type": agent.agent_type.value,
            "agent_name": agent.name,
            "actions": metadata.get("actions", []),
            "processing_time": processing_time,
            "timestamp": datetime.now().isoformat(),
        }

    def get_metrics(self) -> Dict:
        total_messages = self.metrics["total_messages"]
        return {
            "total_messages": int(total_messages),
            "avg_processing_time": (
                self.metrics["total_processing_time"] / total_messages
                if total_messages > 0 else 0
            ),
            "active_conversations": self.store.count_conversations(),
            "leads_created": len(self.store.list_leads()),
            "tickets_created": len(self.store.list_tickets()),
        }

    def get_conversation_history(self, user_id: str) -> List[Dict]:
        conversation = self.store.get_active_user_conversation(user_id)
        if not conversation:
            return []
        return [
            {"role": msg.role, "content": msg.content, "timestamp": msg.timestamp.isoformat()}
            for msg in conversation.messages
        ]
