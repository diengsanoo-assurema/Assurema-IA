from assurema_ia.nlp import NLPEngine
from assurema_ia.types import Sentiment


def test_detect_intent_support():
    nlp = NLPEngine()
    intent, confidence = nlp.detect_intent("J'ai un bug, ça ne marche pas")
    assert intent == "support"
    assert confidence > 0


def test_detect_intent_falls_back_to_information():
    nlp = NLPEngine()
    intent, confidence = nlp.detect_intent("Bonjour tout le monde")
    assert intent == "information"


def test_analyze_sentiment_negative():
    nlp = NLPEngine()
    assert nlp.analyze_sentiment("C'est catastrophique, quelle erreur horrible") == Sentiment.NEGATIVE


def test_analyze_sentiment_positive():
    nlp = NLPEngine()
    assert nlp.analyze_sentiment("Merci, c'est parfait et génial") == Sentiment.POSITIVE


def test_analyze_sentiment_neutral_by_default():
    nlp = NLPEngine()
    assert nlp.analyze_sentiment("Je voudrais des informations") == Sentiment.NEUTRAL


def test_extract_entities_email_and_phone():
    nlp = NLPEngine()
    entities = nlp.extract_entities("Contactez-moi au 06 12 34 56 78 ou test@example.com")
    assert entities["email"] == "test@example.com"
    assert entities["phone"].replace(" ", "") == "0612345678"


def test_extract_entities_amount():
    nlp = NLPEngine()
    entities = nlp.extract_entities("Le tarif est de 49 €")
    assert "amount" in entities


def test_calculate_similarity_identical_texts_is_high():
    nlp = NLPEngine()
    score = nlp.calculate_similarity("réinitialiser mon mot de passe", "réinitialiser mon mot de passe")
    assert score > 0.9


def test_calculate_similarity_unrelated_texts_is_low():
    nlp = NLPEngine()
    score = nlp.calculate_similarity("réinitialiser mon mot de passe", "tarif abonnement premium")
    assert score < 0.5
