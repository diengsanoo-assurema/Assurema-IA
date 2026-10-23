"""Couche de stockage : interface commune + implémentations mémoire et SQLite.

Le prototype original ne connaissait qu'un stockage en mémoire (tout est perdu
au redémarrage). Pour une vraie plateforme, on garde ce backend pour les tests
et le développement, et on ajoute un backend SQLite persistant utilisable en
production sans dépendance externe supplémentaire.
"""

import json
import sqlite3
import threading
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Optional

from .models import Conversation, KnowledgeArticle, Lead, Message, Ticket, new_id
from .types import AgentType, Channel, ConversationState


class Store(ABC):
    """Interface commune aux backends de stockage."""

    @abstractmethod
    def create_conversation(self, user_id: str, channel: Channel,
                             agent_type: AgentType) -> Conversation: ...

    @abstractmethod
    def get_conversation(self, conv_id: str) -> Optional[Conversation]: ...

    @abstractmethod
    def get_active_user_conversation(self, user_id: str) -> Optional[Conversation]: ...

    @abstractmethod
    def save_conversation(self, conversation: Conversation) -> None: ...

    @abstractmethod
    def end_conversation(self, conv_id: str) -> None: ...

    @abstractmethod
    def add_lead(self, lead: Lead) -> None: ...

    @abstractmethod
    def update_lead(self, lead_id: str, **kwargs) -> None: ...

    @abstractmethod
    def list_leads(self) -> List[Lead]: ...

    @abstractmethod
    def create_ticket(self, ticket: Ticket) -> None: ...

    @abstractmethod
    def update_ticket(self, ticket_id: str, **kwargs) -> None: ...

    @abstractmethod
    def get_ticket(self, ticket_id: str) -> Optional[Ticket]: ...

    @abstractmethod
    def list_tickets(self) -> List[Ticket]: ...

    @abstractmethod
    def add_knowledge(self, article: KnowledgeArticle) -> None: ...

    @abstractmethod
    def count_conversations(self) -> int: ...


class InMemoryStore(Store):
    """Stockage en mémoire (par défaut pour les tests / le développement)."""

    def __init__(self):
        self._lock = threading.Lock()
        self.conversations: Dict[str, Conversation] = {}
        self.leads: Dict[str, Lead] = {}
        self.tickets: Dict[str, Ticket] = {}
        self.knowledge_base: List[KnowledgeArticle] = []

    def create_conversation(self, user_id: str, channel: Channel,
                             agent_type: AgentType) -> Conversation:
        conv = Conversation(id=new_id(), user_id=user_id, channel=channel, agent_type=agent_type)
        with self._lock:
            self.conversations[conv.id] = conv
        return conv

    def get_conversation(self, conv_id: str) -> Optional[Conversation]:
        return self.conversations.get(conv_id)

    def get_active_user_conversation(self, user_id: str) -> Optional[Conversation]:
        with self._lock:
            candidates = [c for c in self.conversations.values()
                          if c.user_id == user_id and c.active]
        if not candidates:
            return None
        return max(candidates, key=lambda c: c.updated_at)

    def save_conversation(self, conversation: Conversation) -> None:
        # Mêmes objets en mémoire : les mutations sont déjà visibles.
        with self._lock:
            self.conversations[conversation.id] = conversation

    def end_conversation(self, conv_id: str) -> None:
        conv = self.conversations.get(conv_id)
        if conv:
            conv.active = False

    def add_lead(self, lead: Lead) -> None:
        with self._lock:
            self.leads[lead.id] = lead

    def update_lead(self, lead_id: str, **kwargs) -> None:
        lead = self.leads.get(lead_id)
        if lead is None:
            return
        for key, value in kwargs.items():
            setattr(lead, key, value)

    def list_leads(self) -> List[Lead]:
        return list(self.leads.values())

    def create_ticket(self, ticket: Ticket) -> None:
        with self._lock:
            self.tickets[ticket.id] = ticket

    def update_ticket(self, ticket_id: str, **kwargs) -> None:
        ticket = self.tickets.get(ticket_id)
        if ticket is None:
            return
        for key, value in kwargs.items():
            setattr(ticket, key, value)

    def get_ticket(self, ticket_id: str) -> Optional[Ticket]:
        return self.tickets.get(ticket_id)

    def list_tickets(self) -> List[Ticket]:
        return list(self.tickets.values())

    def add_knowledge(self, article: KnowledgeArticle) -> None:
        with self._lock:
            self.knowledge_base.append(article)

    def count_conversations(self) -> int:
        return len(self.conversations)


class SQLiteStore(Store):
    """Stockage persistant basé sur SQLite (aucune dépendance externe requise).

    Les leads/tickets sont modélisés en colonnes ; les conversations (dont la
    structure imbriquée messages/context varie) sont sérialisées en JSON.
    """

    def __init__(self, db_path: str = "assurema_ia.db"):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        with self._lock, self._conn:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    agent_type TEXT NOT NULL,
                    state TEXT NOT NULL,
                    messages TEXT NOT NULL,
                    context TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_conv_user ON conversations(user_id, active)"
            )
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS leads (
                    id TEXT PRIMARY KEY, name TEXT, email TEXT, phone TEXT, company TEXT,
                    score REAL, budget TEXT, authority TEXT, need TEXT, timeline TEXT,
                    status TEXT, created_at TEXT
                )
            """)
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS tickets (
                    id TEXT PRIMARY KEY, user_id TEXT, subject TEXT, description TEXT,
                    priority TEXT, status TEXT, category TEXT, resolution TEXT,
                    created_at TEXT, resolved_at TEXT
                )
            """)
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_articles (
                    id TEXT PRIMARY KEY, title TEXT, content TEXT, category TEXT,
                    tags TEXT, created_at TEXT
                )
            """)

    @staticmethod
    def _messages_to_json(messages: List[Message]) -> str:
        return json.dumps([
            {"id": m.id, "content": m.content, "role": m.role,
             "timestamp": m.timestamp.isoformat(), "metadata": m.metadata}
            for m in messages
        ])

    @staticmethod
    def _messages_from_json(raw: str) -> List[Message]:
        return [
            Message(id=m["id"], content=m["content"], role=m["role"],
                    timestamp=datetime.fromisoformat(m["timestamp"]), metadata=m["metadata"])
            for m in json.loads(raw)
        ]

    def _row_to_conversation(self, row: sqlite3.Row) -> Conversation:
        return Conversation(
            id=row["id"], user_id=row["user_id"], channel=Channel(row["channel"]),
            agent_type=AgentType(row["agent_type"]), state=ConversationState(row["state"]),
            messages=self._messages_from_json(row["messages"]),
            context=json.loads(row["context"]), active=bool(row["active"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def create_conversation(self, user_id: str, channel: Channel,
                             agent_type: AgentType) -> Conversation:
        conv = Conversation(id=new_id(), user_id=user_id, channel=channel, agent_type=agent_type)
        self.save_conversation(conv)
        return conv

    def get_conversation(self, conv_id: str) -> Optional[Conversation]:
        cur = self._conn.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,))
        row = cur.fetchone()
        return self._row_to_conversation(row) if row else None

    def get_active_user_conversation(self, user_id: str) -> Optional[Conversation]:
        cur = self._conn.execute(
            "SELECT * FROM conversations WHERE user_id = ? AND active = 1 "
            "ORDER BY updated_at DESC LIMIT 1",
            (user_id,),
        )
        row = cur.fetchone()
        return self._row_to_conversation(row) if row else None

    def save_conversation(self, conversation: Conversation) -> None:
        with self._lock, self._conn:
            self._conn.execute("""
                INSERT INTO conversations
                    (id, user_id, channel, agent_type, state, messages, context, active,
                     created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    state=excluded.state, messages=excluded.messages,
                    context=excluded.context, active=excluded.active,
                    updated_at=excluded.updated_at
            """, (
                conversation.id, conversation.user_id, conversation.channel.value,
                conversation.agent_type.value, conversation.state.value,
                self._messages_to_json(conversation.messages),
                json.dumps(conversation.context), int(conversation.active),
                conversation.created_at.isoformat(), conversation.updated_at.isoformat(),
            ))

    def end_conversation(self, conv_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("UPDATE conversations SET active = 0 WHERE id = ?", (conv_id,))

    def add_lead(self, lead: Lead) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO leads VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (lead.id, lead.name, lead.email, lead.phone, lead.company, lead.score,
                 lead.budget, lead.authority, lead.need, lead.timeline, lead.status,
                 lead.created_at.isoformat()),
            )

    def update_lead(self, lead_id: str, **kwargs) -> None:
        if not kwargs:
            return
        columns = ", ".join(f"{key} = ?" for key in kwargs)
        with self._lock, self._conn:
            self._conn.execute(
                f"UPDATE leads SET {columns} WHERE id = ?",
                (*kwargs.values(), lead_id),
            )

    def list_leads(self) -> List[Lead]:
        cur = self._conn.execute("SELECT * FROM leads")
        return [
            Lead(id=r["id"], name=r["name"], email=r["email"], phone=r["phone"],
                 company=r["company"], score=r["score"], budget=r["budget"],
                 authority=r["authority"], need=r["need"], timeline=r["timeline"],
                 status=r["status"], created_at=datetime.fromisoformat(r["created_at"]))
            for r in cur.fetchall()
        ]

    def create_ticket(self, ticket: Ticket) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO tickets VALUES (?,?,?,?,?,?,?,?,?,?)",
                (ticket.id, ticket.user_id, ticket.subject, ticket.description,
                 ticket.priority, ticket.status, ticket.category, ticket.resolution,
                 ticket.created_at.isoformat(),
                 ticket.resolved_at.isoformat() if ticket.resolved_at else None),
            )

    def update_ticket(self, ticket_id: str, **kwargs) -> None:
        if not kwargs:
            return
        kwargs = {
            key: (value.isoformat() if isinstance(value, datetime) else value)
            for key, value in kwargs.items()
        }
        columns = ", ".join(f"{key} = ?" for key in kwargs)
        with self._lock, self._conn:
            self._conn.execute(
                f"UPDATE tickets SET {columns} WHERE id = ?",
                (*kwargs.values(), ticket_id),
            )

    def get_ticket(self, ticket_id: str) -> Optional[Ticket]:
        cur = self._conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        row = cur.fetchone()
        return self._row_from_ticket(row) if row else None

    @staticmethod
    def _row_from_ticket(row: sqlite3.Row) -> Ticket:
        return Ticket(
            id=row["id"], user_id=row["user_id"], subject=row["subject"],
            description=row["description"], priority=row["priority"], status=row["status"],
            category=row["category"], resolution=row["resolution"],
            created_at=datetime.fromisoformat(row["created_at"]),
            resolved_at=datetime.fromisoformat(row["resolved_at"]) if row["resolved_at"] else None,
        )

    def list_tickets(self) -> List[Ticket]:
        cur = self._conn.execute("SELECT * FROM tickets")
        return [self._row_from_ticket(r) for r in cur.fetchall()]

    def add_knowledge(self, article: KnowledgeArticle) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO knowledge_articles VALUES (?,?,?,?,?,?)",
                (article.id, article.title, article.content, article.category,
                 json.dumps(article.tags), article.created_at.isoformat()),
            )

    def count_conversations(self) -> int:
        cur = self._conn.execute("SELECT COUNT(*) AS c FROM conversations")
        return cur.fetchone()["c"]
