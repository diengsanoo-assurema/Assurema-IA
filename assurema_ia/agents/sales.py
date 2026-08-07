"""Agent spécialisé dans la vente (qualification BANT, présentation, négociation, closing)."""

from typing import Dict, Optional, Tuple

from ..models import Conversation, Lead, new_id
from ..store import Store
from ..types import AgentType, ConversationState
from .base import BaseAgent

# Une question par dimension BANT (Budget, Authority, Need, Timeline).
QUALIFICATION_QUESTIONS = {
    "budget": "Quel est votre budget approximatif pour ce projet ?",
    "timeline": "Quand souhaitez-vous mettre en place cette solution ?",
    "authority": "Qui sera le décisionnaire final pour cet achat ?",
    "need": "Quels sont vos critères les plus importants ?",
}
QUALIFICATION_THRESHOLD = 3  # champs BANT requis avant de passer à la présentation

# Mots-clés permettant de détecter qu'un champ BANT a été renseigné spontanément,
# même si la question correspondante n'a pas encore été posée explicitement.
FIELD_HINTS = {
    "budget": ["budget", "€", "euro", "prix", "tarif"],
    "timeline": ["dès que possible", "le plus vite possible", "au plus vite", "cette semaine",
                 "ce mois-ci", "ce trimestre", "immédiatement", "rapidement", "urgent"],
    "authority": ["décision", "décideur", "je décide", "moi qui décide", "direction",
                  "responsable"],
}


def _guess_filled_fields(message: str, entities: Dict, qdata: Dict) -> None:
    """Détecte les champs BANT renseignés spontanément dans le message libre."""
    message_lower = message.lower()
    if not qdata.get("budget") and (entities.get("amount") or
                                     any(h in message_lower for h in FIELD_HINTS["budget"])):
        qdata["budget"] = message.strip()
    for field in ("timeline", "authority"):
        if not qdata.get(field) and any(h in message_lower for h in FIELD_HINTS[field]):
            qdata[field] = message.strip()


class SalesAgent(BaseAgent):
    """Agent spécialisé dans la vente."""

    def __init__(self, name: str = "Sophie", store: Optional[Store] = None, **kwargs):
        super().__init__(name, AgentType.SALES, **kwargs)
        self.store = store

    async def process(self, message: str,
                       conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        state = conversation.state
        handlers = {
            ConversationState.GREETING: self._handle_greeting,
            ConversationState.QUALIFICATION: self._handle_qualification,
            ConversationState.PRESENTATION: self._handle_presentation,
            ConversationState.NEGOTIATION: self._handle_negotiation,
            ConversationState.CLOSING: self._handle_closing,
        }
        handler = handlers.get(state, self._handle_greeting)
        return handler(message, conversation)

    def _handle_greeting(self, message: str,
                          conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        greeting = (
            f"Bonjour ! Je suis {self.name}, votre conseillère commerciale. "
            f"Comment puis-je vous aider à trouver la solution idéale ?"
        )
        return self._create_response(
            greeting, ConversationState.QUALIFICATION,
            actions=["send_welcome", "start_qualification"],
        )

    def _handle_qualification(self, message: str,
                               conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        context = conversation.context
        context.setdefault("qualification_data", {})
        context.setdefault("asked_fields", [])
        qdata = context["qualification_data"]
        asked_fields = context["asked_fields"]

        # Le message répond à la dernière question posée (le cas échéant).
        last_asked = context.get("last_asked_field")
        if last_asked:
            qdata[last_asked] = message.strip()

        entities = self.nlp.extract_entities(message)
        qdata.update({f"entity_{k}": v for k, v in entities.items()})
        _guess_filled_fields(message, entities, qdata)

        filled = [f for f in QUALIFICATION_QUESTIONS if qdata.get(f)]
        lead_score = len(filled) / len(QUALIFICATION_QUESTIONS)
        remaining_fields = [f for f in QUALIFICATION_QUESTIONS if f not in asked_fields]

        if len(filled) >= QUALIFICATION_THRESHOLD or not remaining_fields:
            lead = self._create_lead(conversation, qdata, lead_score)
            return self._create_response(
                "Excellent ! J'ai bien cerné vos besoins. "
                "Laissez-moi vous présenter nos solutions adaptées.",
                ConversationState.PRESENTATION,
                actions=["lead_qualified", "create_crm_lead"],
                data={"lead_score": lead_score, "qualification": qdata, "lead_id": lead.id},
            )

        next_field = next((f for f in remaining_fields if f not in qdata), remaining_fields[0])
        asked_fields.append(next_field)
        context["last_asked_field"] = next_field
        return self._create_response(
            QUALIFICATION_QUESTIONS[next_field], ConversationState.QUALIFICATION,
            actions=["continue_qualification"],
            data={"asked_field": next_field},
        )

    def _create_lead(self, conversation: Conversation, qdata: Dict, score: float) -> Lead:
        lead = Lead(
            id=new_id(),
            email=qdata.get("entity_email", ""),
            phone=qdata.get("entity_phone", ""),
            budget=qdata.get("budget", ""),
            authority=qdata.get("authority", ""),
            need=qdata.get("need", ""),
            timeline=qdata.get("timeline", ""),
            score=round(score, 2),
            status="qualified",
        )
        conversation.context["lead_id"] = lead.id
        if self.store is not None:
            self.store.add_lead(lead)
        return lead

    def _handle_presentation(self, message: str,
                              conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        presentation = (
            "Voici notre offre qui correspond à vos besoins :\n\n"
            "🎯 **Solution Recommandée** : Pack Business\n"
            "✅ Fonctionnalités avancées\n"
            "✅ Support prioritaire 24/7\n"
            "✅ Intégration avec vos outils\n"
            "✅ Garantie satisfait ou remboursé 30 jours\n\n"
            "💰 **Tarif** : À partir de 49€/mois\n\n"
            "Souhaitez-vous en savoir plus ou préférez-vous une démonstration personnalisée ?"
        )
        return self._create_response(
            presentation, ConversationState.NEGOTIATION,
            actions=["show_pricing", "offer_demo"],
        )

    def _handle_negotiation(self, message: str,
                             conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        message_lower = message.lower()

        if "trop cher" in message_lower or "budget" in message_lower:
            response = (
                "Je comprends vos préoccupations budgétaires. "
                "Nous avons aussi une offre Essentielle à 29€/mois qui couvre l'essentiel de vos "
                "besoins. Ou je peux vous proposer un essai gratuit de 14 jours pour tester "
                "toutes les fonctionnalités ?"
            )
            next_state = ConversationState.NEGOTIATION
        elif "essai" in message_lower or "test" in message_lower or "oui" in message_lower:
            response = (
                "Parfait ! Je vous envoie immédiatement un accès à l'essai gratuit de 14 jours. "
                "Vous recevrez un email avec vos identifiants. Souhaitez-vous que je vous "
                "accompagne pour la configuration ?"
            )
            next_state = ConversationState.CLOSING
        else:
            response = (
                "Avez-vous d'autres questions sur notre offre ? "
                "Je peux vous mettre en relation avec un expert technique si vous le souhaitez."
            )
            next_state = ConversationState.NEGOTIATION

        return self._create_response(response, next_state, actions=["handle_objection"])

    def _handle_closing(self, message: str,
                         conversation: Conversation) -> Tuple[str, ConversationState, Dict]:
        message_lower = message.lower()
        lead_id = conversation.context.get("lead_id")

        if "oui" in message_lower or "j'accepte" in message_lower or "d'accord" in message_lower:
            if self.store is not None and lead_id:
                self.store.update_lead(lead_id, status="won")
            return self._create_response(
                "🎉 Félicitations ! Votre compte va être créé. "
                "Vous recevrez un email de confirmation dans quelques minutes. "
                "N'hésitez pas à me contacter si vous avez la moindre question. "
                "Merci de votre confiance !",
                ConversationState.GREETING,
                actions=["create_account", "send_confirmation", "close_deal"],
                end_conversation=True,
            )

        if self.store is not None and lead_id:
            self.store.update_lead(lead_id, status="follow_up")
        return self._create_response(
            "Pas de problème. Je reste disponible quand vous serez prêt. "
            "Je vous envoie un récapitulatif par email avec tous les détails de notre offre.",
            ConversationState.FOLLOW_UP,
            actions=["send_recap_email", "schedule_followup"],
        )
