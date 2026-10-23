"""Moteur de traitement du langage naturel (intentions, sentiment, entités)."""

import re
from typing import Dict, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .types import Sentiment

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# Numéros français : fixe/mobile avec ou sans séparateurs (ex: 06 12 34 56 78, 06.12.34.56.78, +33612345678)
PHONE_PATTERN = re.compile(r"(?:\+33|0)\s*[1-9](?:[\s.-]?\d{2}){4}\b")
AMOUNT_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:€|\$|£|eur\b|euros?\b)", re.IGNORECASE)

INTENT_KEYWORDS = {
    "achat": ["acheter", "commander", "prix", "tarif", "devis", "produit"],
    "support": ["problème", "aide", "erreur", "bug", "panne", "marche pas"],
    "information": ["renseignement", "info", "détail", "caractéristique"],
    "reclamation": ["plainte", "remboursement", "mécontent", "insatisfait"],
    "prise_rdv": ["rendez-vous", "rdv", "disponibilité", "créneau"],
}

NEGATIVE_WORDS = [
    "problème", "erreur", "bug", "urgent", "mécontent",
    "nul", "horrible", "catastrophique", "inadmissible", "scandaleux",
]
POSITIVE_WORDS = [
    "merci", "super", "génial", "parfait", "excellent",
    "bravo", "top", "impeccable",
]

DEFAULT_INTENT = "information"
MIN_INTENT_CONFIDENCE = 0.15


class NLPEngine:
    """Moteur NLP léger basé sur des règles (mots-clés) + TF-IDF pour la similarité."""

    def __init__(self):
        self.intents = INTENT_KEYWORDS
        self.negative_words = NEGATIVE_WORDS
        self.positive_words = POSITIVE_WORDS

    def detect_intent(self, text: str) -> Tuple[str, float]:
        """Détecte l'intention du message via un score de mots-clés normalisé."""
        text_lower = text.lower()
        scores = {}

        for intent, keywords in self.intents.items():
            matches = sum(1 for keyword in keywords if keyword in text_lower)
            # Normalisation par nb de mots du message pour éviter de favoriser
            # les intentions ayant peu de mots-clés.
            scores[intent] = matches / max(len(keywords), 1)

        best_intent = max(scores, key=scores.get)
        confidence = scores[best_intent]

        if confidence < MIN_INTENT_CONFIDENCE:
            return DEFAULT_INTENT, confidence

        return best_intent, confidence

    def analyze_sentiment(self, text: str) -> Sentiment:
        """Analyse le sentiment du message par comptage de mots-clés."""
        text_lower = text.lower()
        negative_score = sum(1 for word in self.negative_words if word in text_lower)
        positive_score = sum(1 for word in self.positive_words if word in text_lower)

        if negative_score > positive_score:
            return Sentiment.NEGATIVE
        if positive_score > negative_score:
            return Sentiment.POSITIVE
        return Sentiment.NEUTRAL

    def extract_entities(self, text: str) -> Dict[str, str]:
        """Extrait les entités simples (email, téléphone, montant) du texte."""
        entities = {}

        email_match = EMAIL_PATTERN.search(text)
        if email_match:
            entities["email"] = email_match.group(0)

        phone_match = PHONE_PATTERN.search(text)
        if phone_match:
            entities["phone"] = phone_match.group(0)

        amount_match = AMOUNT_PATTERN.search(text)
        if amount_match:
            entities["amount"] = amount_match.group(0)

        return entities

    @staticmethod
    def calculate_similarity(text1: str, text2: str) -> float:
        """Calcule la similarité cosinus TF-IDF entre deux textes (ad hoc, non biaisé)."""
        if not text1.strip() or not text2.strip():
            return 0.0
        try:
            vectorizer = TfidfVectorizer().fit([text1, text2])
            vectors = vectorizer.transform([text1, text2])
            return float(cosine_similarity(vectors[0:1], vectors[1:2])[0][0])
        except ValueError:
            return 0.0
