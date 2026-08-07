"""Serveur web de la plateforme Assurema-IA (API REST + WebSocket).

Lancement :
    uvicorn server.main:app --reload

Variables d'environnement :
    ASSUREMA_STORE      "memory" (défaut) ou "sqlite"
    ASSUREMA_DB_PATH    chemin du fichier SQLite (défaut: assurema_ia.db)
    ASSUREMA_API_KEY    si définie, requise via l'en-tête X-API-Key sur les
                         routes d'administration (connaissances, tickets, leads)
"""

import os
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from assurema_ia import AgentAPI, InMemoryStore, SQLiteStore

STATIC_DIR = Path(__file__).parent / "static" / "dashboard"

STORE_BACKEND = os.getenv("ASSUREMA_STORE", "memory").lower()
DB_PATH = os.getenv("ASSUREMA_DB_PATH", "assurema_ia.db")
API_KEY = os.getenv("ASSUREMA_API_KEY")


def _build_store():
    if STORE_BACKEND == "sqlite":
        return SQLiteStore(DB_PATH)
    return InMemoryStore()


app = FastAPI(
    title="Assurema-IA",
    description="Plateforme d'agents IA de vente et de support client.",
    version="0.2.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

agent_api = AgentAPI(store=_build_store())

if STATIC_DIR.is_dir():
    app.mount("/dashboard", StaticFiles(directory=str(STATIC_DIR), html=True), name="dashboard")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/dashboard/")


def require_api_key(x_api_key: Optional[str] = Header(default=None)):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Clé API invalide ou manquante")


class ChatRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    channel: str = "web"


class ChatResponse(BaseModel):
    message: str
    conversation_id: str
    state: str
    agent_type: str
    agent_name: str
    actions: List[str]
    processing_time: float
    timestamp: str


class KnowledgeArticleRequest(BaseModel):
    title: str
    content: str
    category: str = "général"
    tags: List[str] = []


@app.get("/health")
def health():
    return {"status": "ok", "store_backend": STORE_BACKEND}


@app.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest):
    try:
        return await agent_api.chat_full(payload.user_id, payload.message, payload.channel)
    except Exception as exc:  # noqa: BLE001 - retourner une erreur propre à l'API
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/history/{user_id}")
def history(user_id: str):
    return {"user_id": user_id, "messages": agent_api.get_history(user_id)}


@app.get("/metrics")
def metrics():
    return agent_api.get_metrics()


@app.get("/leads", dependencies=[Depends(require_api_key)])
def list_leads():
    leads = agent_api.orchestrator.store.list_leads()
    return [
        {
            "id": lead.id, "email": lead.email, "phone": lead.phone,
            "budget": lead.budget, "authority": lead.authority, "need": lead.need,
            "timeline": lead.timeline, "score": lead.score, "status": lead.status,
            "created_at": lead.created_at.isoformat(),
        }
        for lead in leads
    ]


@app.get("/tickets", dependencies=[Depends(require_api_key)])
def list_tickets():
    tickets = agent_api.orchestrator.store.list_tickets()
    return [
        {
            "id": t.id, "user_id": t.user_id, "subject": t.subject, "category": t.category,
            "status": t.status, "priority": t.priority, "created_at": t.created_at.isoformat(),
            "resolved_at": t.resolved_at.isoformat() if t.resolved_at else None,
        }
        for t in tickets
    ]


@app.get("/knowledge")
def list_knowledge():
    kb = agent_api.orchestrator.knowledge_base
    return [
        {"id": a.id, "title": a.title, "category": a.category, "tags": a.tags}
        for a in kb.all_articles()
    ]


@app.post("/knowledge", dependencies=[Depends(require_api_key)])
def add_knowledge(payload: KnowledgeArticleRequest):
    kb = agent_api.orchestrator.knowledge_base
    article = kb.add_article(
        title=payload.title, content=payload.content,
        category=payload.category, tags=payload.tags,
    )
    return {"id": article.id, "title": article.title}


@app.websocket("/ws/chat/{user_id}")
async def websocket_chat(websocket: WebSocket, user_id: str):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            message = data.get("message", "")
            channel = data.get("channel", "web")
            if not message:
                await websocket.send_json({"error": "Le champ 'message' est requis"})
                continue
            response = await agent_api.chat_full(user_id, message, channel)
            await websocket.send_json(response)
    except WebSocketDisconnect:
        pass
