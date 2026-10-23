import pytest

from assurema_ia.orchestrator import Orchestrator
from assurema_ia.store import InMemoryStore


@pytest.fixture
def orchestrator():
    return Orchestrator(store=InMemoryStore())


async def test_sales_flow_qualifies_lead_and_closes_deal(orchestrator):
    user_id = "user_sales"

    r1 = await orchestrator.handle_message(user_id, "Bonjour, je cherche une solution pour mon entreprise")
    assert r1["state"] == "qualification"

    r2 = await orchestrator.handle_message(user_id, "Notre budget est d'environ 1000 euros par mois")
    r3 = await orchestrator.handle_message(user_id, "Le plus tôt possible, ce mois-ci")
    r4 = await orchestrator.handle_message(user_id, "C'est moi le décisionnaire final")

    # 3 dimensions BANT renseignées (budget, timeline, authority) -> passage en présentation
    assert r4["state"] == "presentation"
    assert len(orchestrator.store.list_leads()) == 1
    lead = orchestrator.store.list_leads()[0]
    assert lead.score >= 0.75
    assert lead.status == "qualified"

    r5 = await orchestrator.handle_message(user_id, "Oui, je veux en savoir plus")
    assert r5["state"] == "negotiation"

    r6 = await orchestrator.handle_message(user_id, "Je veux un essai gratuit")
    assert r6["state"] == "closing"

    r7 = await orchestrator.handle_message(user_id, "Oui j'accepte")
    assert r7["state"] == "greeting"
    assert orchestrator.store.list_leads()[0].status == "won"

    # La conversation est terminée : un nouveau message démarre une nouvelle conversation.
    r8 = await orchestrator.handle_message(user_id, "Bonjour à nouveau")
    assert r8["conversation_id"] != r1["conversation_id"]


async def test_support_diagnostic_creates_a_single_ticket(orchestrator):
    user_id = "user_support"

    r1 = await orchestrator.handle_message(user_id, "Bonjour, j'ai un problème urgent")
    assert r1["state"] == "diagnostic"

    r2 = await orchestrator.handle_message(
        user_id, "J'ai une erreur 500 inconnue quand je lance l'application, ça plante direct"
    )
    r3 = await orchestrator.handle_message(user_id, "Oui, ma connexion internet fonctionne bien")
    r4 = await orchestrator.handle_message(user_id, "Je me suis reconnecté sans succès")
    r5 = await orchestrator.handle_message(user_id, "Le message affiché est 'Erreur 500 - Internal'")

    tickets = orchestrator.store.list_tickets()
    assert len(tickets) == 1, "un seul ticket doit être créé pour toute la boucle de diagnostic"
    assert tickets[0].status == "escalated"
    assert r5["state"] == "follow_up"
    # Les trois questions de l'arbre de diagnostic doivent être distinctes.
    assert len({r2["message"], r3["message"], r4["message"]}) == 3


async def test_support_finds_knowledge_article_directly(orchestrator):
    user_id = "user_kb"

    r1 = await orchestrator.handle_message(user_id, "Bonjour, j'ai un problème")
    r2 = await orchestrator.handle_message(
        user_id, "Comment réinitialiser mon mot de passe, je l'ai complètement oublié ?"
    )
    assert r2["state"] == "resolution"
    assert len(orchestrator.store.list_tickets()) == 1

    r3 = await orchestrator.handle_message(user_id, "Oui merci, ça a résolu mon souci")
    assert r3["state"] == "greeting"
    assert orchestrator.store.list_tickets()[0].status == "resolved"
