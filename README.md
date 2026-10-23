# Assurema-IA

Plateforme d'agents IA conversationnels pour la **vente** et le **support
client**, avec une API REST/WebSocket prête à être branchée sur un site web,
WhatsApp, Messenger, l'email ou le téléphone.

## Architecture

```
assurema_ia/
  types.py            Enums (AgentType, ConversationState, Sentiment, Channel)
  models.py            Message, Conversation, Lead, Ticket, KnowledgeArticle
  store.py             Interface Store + InMemoryStore (tests/dev) + SQLiteStore (production)
  nlp.py                Détection d'intention, sentiment, extraction d'entités, similarité TF-IDF
  knowledge_base.py    Recherche sémantique dans la base de connaissances
  agents/
    base.py             Classe de base commune aux agents
    sales.py            Agent de vente (qualification BANT, présentation, négociation, closing)
    support.py          Agent de support (diagnostic, base de connaissances, escalade)
  orchestrator.py       Routage des conversations vers le bon agent, cycle de vie
  api.py                Façade AgentAPI (chat, historique, métriques)

server/
  main.py               API FastAPI (REST + WebSocket) qui expose la plateforme
  static/dashboard/     Tableau de bord (HTML/CSS/JS statique, aucun build)

tests/                  Suite pytest (NLP, base de connaissances, agents, store, API, dashboard)
demo.py                 Démonstration en ligne de commande
```

## Ce qui a été corrigé par rapport au prototype initial

- **Tickets dupliqués** : chaque message reçu pendant un diagnostic créait un
  nouveau ticket. Un seul ticket est désormais créé par incident, mis à jour
  au fil du diagnostic.
- **Score de lead artificiel** : le score n'était qu'un comptage de champs de
  contexte (y compris des méta-données internes). Il repose maintenant sur un
  vrai scoring BANT (Budget, Authority, Need, Timeline).
- **Recherche de connaissances non pertinente** : le vectoriseur TF-IDF était
  entraîné sur les mots-clés d'intention (5 courtes listes) puis réutilisé
  pour comparer une requête au contenu des articles — vocabulaire sans
  rapport, résultats peu fiables. Il est maintenant entraîné directement sur
  le corpus des articles.
- **Conversation infinie par utilisateur** : une fois une vente conclue ou un
  ticket résolu, la même conversation était réutilisée indéfiniment,
  mélangeant plusieurs cycles. Les conversations se terminent désormais
  explicitement (`active=False`) et un nouveau contact démarre une nouvelle
  conversation.
- **Regex téléphone/montant trop strictes** : ne capturaient pas les formats
  courants (espaces, points, "€" en fin de chaîne). Corrigées et testées.
- **Aucune persistance** : tout était perdu au redémarrage. Un backend SQLite
  optionnel a été ajouté derrière la même interface `Store`.
- **Pas de plateforme exposée** : le prototype n'était qu'un script de démo.
  Une API FastAPI (REST + WebSocket, CORS, clé API optionnelle pour les
  routes d'administration) expose désormais les agents.

## Installation

```bash
pip install -r requirements.txt
```

## Démonstration en ligne de commande

```bash
python demo.py
```

## Lancer la plateforme (API web + tableau de bord)

```bash
uvicorn server.main:app --reload
```

Puis ouvrir <http://localhost:8000/> (redirige vers `/dashboard/`) : indicateurs
clés, répartition des leads/tickets par statut, tables leads/tickets, gestion
de la base de connaissances et un testeur d'agent en direct (WebSocket avec
repli REST). Le tableau de bord est une page statique (`server/static/dashboard/`)
servie par FastAPI — aucune étape de build, aucune dépendance front. L'URL de
l'API et la clé API (pour les routes d'administration) se configurent depuis
le bouton ⚙ Réglages, stockées dans le `localStorage` du navigateur.

Variables d'environnement :

| Variable            | Défaut             | Description                                         |
|---------------------|--------------------|------------------------------------------------------|
| `ASSUREMA_STORE`     | `memory`           | `memory` ou `sqlite`                                  |
| `ASSUREMA_DB_PATH`   | `assurema_ia.db`   | Chemin du fichier SQLite si `ASSUREMA_STORE=sqlite`   |
| `ASSUREMA_API_KEY`   | *(non défini)*     | Si défini, requis via l'en-tête `X-API-Key` sur les routes d'administration (`/leads`, `/tickets`, `POST /knowledge`) |

### Endpoints principaux

- `POST /chat` — `{"user_id", "message", "channel"}` → réponse complète de l'agent
- `GET /history/{user_id}` — historique de la conversation active
- `GET /metrics` — métriques d'usage
- `GET /leads`, `GET /tickets` — (protégés par clé API si configurée)
- `GET /knowledge`, `POST /knowledge` — base de connaissances
- `WS /ws/chat/{user_id}` — chat temps réel (`{"message": "...", "channel": "web"}`)

## Tests

```bash
pytest
```

## Docker

```bash
docker build -t assurema-ia .
docker run -p 8000:8000 -e ASSUREMA_STORE=sqlite -v $(pwd)/data:/app/data \
  -e ASSUREMA_DB_PATH=/app/data/assurema_ia.db assurema-ia
```

## Limites connues et pistes d'évolution

- Le NLP reste basé sur des règles/mots-clés (pas de LLM) : suffisant pour un
  prototype, mais la détection d'intention et le scoring resteront
  approximatifs sur des formulations imprévues.
- `SQLiteStore` est adapté à un usage mono-instance ; pour un déploiement
  multi-instance, remplacer par PostgreSQL derrière la même interface `Store`.
- Aucune authentification utilisateur (uniquement une clé API globale pour
  l'administration) : à ajouter avant une exposition publique.
