"""Base de connaissances avec recherche sémantique TF-IDF sur le corpus réel."""

from typing import List

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .models import KnowledgeArticle, new_id

MIN_RELEVANCE_SCORE = 0.12

DEFAULT_ARTICLES = [
    {
        "title": "Comment réinitialiser votre mot de passe",
        "content": (
            "Pour réinitialiser votre mot de passe, allez dans Paramètres > Sécurité > "
            "Réinitialiser le mot de passe. Vous recevrez un email avec un lien de "
            "réinitialisation."
        ),
        "category": "compte",
        "tags": ["mot de passe", "réinitialisation", "sécurité", "compte", "connexion"],
    },
    {
        "title": "Offre Premium - Avantages",
        "content": (
            "L'offre Premium inclut : support prioritaire 24/7, accès à toutes les "
            "fonctionnalités avancées, 100GB de stockage, et des réductions exclusives "
            "chez nos partenaires."
        ),
        "category": "produit",
        "tags": ["premium", "offre", "avantages", "prix", "abonnement"],
    },
    {
        "title": "Procédure de remboursement",
        "content": (
            "Vous avez 30 jours pour demander un remboursement. Contactez notre service "
            "client avec votre numéro de commande. Le remboursement est traité sous "
            "5-10 jours ouvrés."
        ),
        "category": "service",
        "tags": ["remboursement", "garantie", "satisfait ou remboursé", "paiement"],
    },
    {
        "title": "Guide de démarrage rapide",
        "content": (
            "Pour commencer, créez votre compte, configurez votre profil, importez vos "
            "données et suivez le tutoriel interactif. L'assistant vous guidera étape "
            "par étape."
        ),
        "category": "produit",
        "tags": ["démarrage", "tutoriel", "guide", "configuration"],
    },
]


class KnowledgeBase:
    """Base de connaissances avec recherche sémantique.

    Le vectoriseur TF-IDF est entraîné directement sur le corpus des articles
    (titre + contenu + tags), et non sur une liste de mots-clés d'intentions
    sans rapport : c'est ce qui rend la similarité pertinente.
    """

    def __init__(self, store=None, seed_defaults: bool = True):
        self.store = store
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None
        self._articles: List[KnowledgeArticle] = []

        if seed_defaults:
            for article_data in DEFAULT_ARTICLES:
                self.add_article(
                    title=article_data["title"],
                    content=article_data["content"],
                    category=article_data["category"],
                    tags=article_data["tags"],
                    persist=False,
                )
        self._rebuild_index()

    def add_article(self, title: str, content: str, category: str,
                     tags: List[str], persist: bool = True) -> KnowledgeArticle:
        article = KnowledgeArticle(
            id=new_id(), title=title, content=content, category=category, tags=tags,
        )
        self._articles.append(article)
        if persist and self.store is not None:
            self.store.add_knowledge(article)
        self._rebuild_index()
        return article

    def all_articles(self) -> List[KnowledgeArticle]:
        return list(self._articles)

    def _corpus_text(self, article: KnowledgeArticle) -> str:
        return f"{article.title}\n{article.content}\n{' '.join(article.tags)}"

    def _rebuild_index(self):
        if not self._articles:
            self._vectorizer = None
            self._matrix = None
            return
        self._vectorizer = TfidfVectorizer(max_features=2000)
        corpus = [self._corpus_text(a) for a in self._articles]
        self._matrix = self._vectorizer.fit_transform(corpus)

    def search(self, query: str, top_k: int = 3) -> List[KnowledgeArticle]:
        """Recherche les articles les plus pertinents pour une requête."""
        if not self._articles or self._vectorizer is None:
            return []

        query_vector = self._vectorizer.transform([query])
        similarities = cosine_similarity(query_vector, self._matrix)[0]

        query_lower = query.lower()
        scored = []
        for article, similarity in zip(self._articles, similarities):
            tag_score = sum(1 for tag in article.tags if tag.lower() in query_lower)
            tag_score_normalized = min(tag_score / max(len(article.tags), 1) * 3, 1.0)
            total_score = (similarity * 0.7) + (tag_score_normalized * 0.3)
            scored.append((article, total_score))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return [article for article, score in scored[:top_k] if score > MIN_RELEVANCE_SCORE]
