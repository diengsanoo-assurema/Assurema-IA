"""Agent spécialisé dans le support client (diagnostic, base de connaissances, escalade)."""

from datetime import datetime
from typing import Dict, List, Optional, Tuple

from ..knowledge_base import KnowledgeBase
from ..models import Conversation, Ticket, new_id
from ..store import Store
from ..types import AgentType, ConversationState, Sentiment
from .base import BaseAgent

DIAGNOSTIC_TREE = {
    "connexion": [
        "Avez-vous vérifié votre connexion internet ?",
        "Pouvez-vous essayer de vous reconnecter ?",
        "Quel message d'erreur voyez-vous exactement ?",
    ],
    "paiement": [
        "Quel mode de paiement utilisez-vous ?",
        "Avez-vous reçu un message d'erreur de votre banque ?",
        "Le montant a-t-il été débité de votre compte ?",
    ],
    "compte": [
        "Quelle est l'adresse email associée à votre compte ?",
        "Depuis combien de temps avez-vous ce problème ?",
        "Avez-vous essayé de réinitialiser votre mot de passe ?",
    ],
}
DEFAULT_DIAGNOSTIC_QUESTIONS = ["Pouvez-vous me donner plus de détails sur le problème ?"]


class SupportAgent(BaseAgent):
    """Agent spécialisé dans le support client."""

    def __init__(self, name: str = "Thomas", store: Optional[Store] = None,
                 knowledge_base: Optional[KnowledgeBase] = None, **kwargs):
        super().__init__(name, AgentType.SUPPORT, **kwargs)
        self.store = store
        self.knowledge_base = knowledge_base or KnowledgeBase(store=store)

    async def process(self, message: str,
                       conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        state = conversation.state
        sentiment = self.nlp.analyze_sentiment(message)

        if state == ConversationState.DIAGNOSTIC:
            return self._handle_diagnostic(message, conversation)
        if state == ConversationState.RESOLUTION:
            return self._handle_resolution(message, conversation)
        return self._handle_greeting(message, conversation, sentiment)

    def _handle_greeting(self, message: str, conversation: Conversation,
                          sentiment: Sentiment) -> Tuple[str, ConversationState, Dict]:
        if sentiment == Sentiment.NEGATIVE:
            greeting = (
                f"Bonjour, je suis {self.name}. "
                f"Je comprends que vous rencontrez des difficultés et je vais vous aider à les "
                f"résoudre rapidement. Pouvez-vous me décrire précisément le problème que vous "
                f"rencontrez ?"
            )
        else:
            greeting = (
                f"Bonjour ! Je suis {self.name}, votre conseiller support. "
                f"Comment puis-je vous aider aujourd'hui ?"
            )
        return self._create_response(
            greeting, ConversationState.DIAGNOSTIC,
            actions=["create_support_session", "start_diagnostic"],
        )

    def _handle_diagnostic(self, message: str,
                            conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        context = conversation.context
        ticket_id = context.get("ticket_id")

        if ticket_id is None:
            return self._open_ticket_and_diagnose(message, conversation)
        return self._continue_diagnostic(conversation)

    def _open_ticket_and_diagnose(self, message: str,
                                   conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        context = conversation.context
        category = self._categorize_problem(message)
        articles = self.knowledge_base.search(message)

        ticket = Ticket(
            id=new_id(), user_id=conversation.user_id,
            subject=f"Support - {message[:50]}", description=message, category=category,
        )
        if self.store is not None:
            self.store.create_ticket(ticket)
        context["ticket_id"] = ticket.id
        context["category"] = category

        if articles:
            article = articles[0]
            context["article_id"] = article.id
            return self._create_response(
                f"J'ai trouvé une solution qui pourrait vous aider :\n\n"
                f"📚 **{article.title}**\n\n"
                f"{article.content}\n\n"
                f"Est-ce que cela résout votre problème ?",
                ConversationState.RESOLUTION,
                actions=["kb_article_found", "create_ticket"],
                data={"ticket_id": ticket.id, "article_id": article.id},
            )

        questions = DIAGNOSTIC_TREE.get(category, DEFAULT_DIAGNOSTIC_QUESTIONS)
        context["diagnostic_step"] = 1
        return self._create_response(
            questions[0], ConversationState.DIAGNOSTIC,
            actions=["diagnose_issue", "create_ticket"],
            data={"ticket_id": ticket.id, "category": category, "diagnostic_step": 1},
        )

    def _continue_diagnostic(self, conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        context = conversation.context
        ticket_id = context["ticket_id"]
        category = context.get("category", "general")
        questions = DIAGNOSTIC_TREE.get(category, DEFAULT_DIAGNOSTIC_QUESTIONS)
        step = context.get("diagnostic_step", 0)

        if step < len(questions):
            context["diagnostic_step"] = step + 1
            return self._create_response(
                questions[step], ConversationState.DIAGNOSTIC,
                actions=["diagnose_issue"],
                data={"ticket_id": ticket_id, "diagnostic_step": step + 1},
            )

        if self.store is not None:
            self.store.update_ticket(ticket_id, status="escalated")
        return self._create_response(
            "Je vais escalader votre cas à notre équipe technique qui vous contactera "
            f"dans les plus brefs délais. Votre numéro de ticket est #{ticket_id}.",
            ConversationState.FOLLOW_UP,
            actions=["escalate", "notify_team"],
            data={"ticket_id": ticket_id},
        )

    def _handle_resolution(self, message: str,
                            conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        message_lower = message.lower()
        ticket_id = conversation.context.get("ticket_id")

        if "oui" in message_lower or "résolu" in message_lower or "merci" in message_lower:
            if self.store is not None and ticket_id:
                self.store.update_ticket(
                    ticket_id, status="resolved", resolved_at=datetime.now(),
                )
            return self._create_response(
                "Excellent ! Je suis ravi que le problème soit résolu. "
                "N'hésitez pas à nous recontacter si vous avez d'autres questions. "
                "Bonne journée !",
                ConversationState.GREETING,
                actions=["close_ticket", "send_satisfaction_survey"],
                end_conversation=True,
            )

        if self.store is not None and ticket_id:
            self.store.update_ticket(ticket_id, status="escalated")
        return self._create_response(
            "Je suis désolé que cela n'ait pas fonctionné. "
            "Je vais escalader votre cas à notre équipe technique qui vous contactera "
            f"dans les plus brefs délais. Votre numéro de ticket est #{ticket_id}.",
            ConversationState.FOLLOW_UP,
            actions=["escalate", "notify_team"],
            data={"ticket_id": ticket_id},
        )

    @staticmethod
    def _categorize_problem(message: str) -> str:
        """Catégorise le problème du client."""
        message_lower = message.lower()
        if any(w in message_lower for w in ["connexion", "login", "mot de passe", "compte"]):
            return "compte"
        if any(w in message_lower for w in ["paiement", "facture", "carte", "prix"]):
            return "paiement"
        if any(w in message_lower for w in ["bug", "erreur", "plantage", "marche pas"]):
            return "connexion"
        return "general"
