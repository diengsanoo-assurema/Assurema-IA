from assurema_ia.knowledge_base import KnowledgeBase


def test_search_finds_relevant_article_for_password_reset():
    kb = KnowledgeBase()
    results = kb.search("Comment faire pour changer mon mot de passe oublié ?")
    assert results
    assert "mot de passe" in results[0].title.lower()


def test_search_finds_relevant_article_for_refund():
    kb = KnowledgeBase()
    results = kb.search("Je veux être remboursé de ma commande")
    assert results
    assert "remboursement" in results[0].title.lower()


def test_search_returns_empty_for_unrelated_query():
    kb = KnowledgeBase()
    results = kb.search("xyzzy plugh quux")
    assert results == []


def test_add_article_is_immediately_searchable():
    kb = KnowledgeBase()
    kb.add_article(
        title="Livraison internationale",
        content="Nous livrons dans 40 pays sous 5 à 7 jours ouvrés.",
        category="logistique",
        tags=["livraison", "international", "délai"],
    )
    results = kb.search("Quels sont les délais de livraison à l'international ?")
    assert any("livraison" in a.title.lower() for a in results)
