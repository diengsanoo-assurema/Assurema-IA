"""Types et énumérations partagés par la plateforme Assurema-IA."""

from enum import Enum


class AgentType(Enum):
    SALES = "sales"
    SUPPORT = "support"
    HYBRID = "hybrid"


class ConversationState(Enum):
    GREETING = "greeting"
    QUALIFICATION = "qualification"
    PRESENTATION = "presentation"
    NEGOTIATION = "negotiation"
    CLOSING = "closing"
    DIAGNOSTIC = "diagnostic"
    RESOLUTION = "resolution"
    FOLLOW_UP = "follow_up"


class Sentiment(Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class Channel(Enum):
    WEB = "web"
    WHATSAPP = "whatsapp"
    MESSENGER = "messenger"
    EMAIL = "email"
    PHONE = "phone"
