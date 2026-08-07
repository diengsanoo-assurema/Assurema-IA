"""Interface simplifiée (façade) pour utiliser les agents sans connaître l'orchestrateur."""

from typing import Dict, List, Optional

from .orchestrator import Orchestrator
from .store import Store
from .types import Channel


class AgentAPI:
    """Interface simplifiée pour utiliser les agents."""

    def __init__(self, store: Optional[Store] = None):
        self.orchestrator = Orchestrator(store=store)

    @staticmethod
    def _resolve_channel(channel: str) -> Channel:
        return Channel[channel.upper()] if channel.upper() in Channel.__members__ else Channel.WEB

    async def chat(self, user_id: str, message: str, channel: str = "web") -> str:
        """Interface de chat simple : ne retourne que le texte de réponse."""
        response = await self.chat_full(user_id, message, channel)
        return response["message"]

    async def chat_full(self, user_id: str, message: str, channel: str = "web") -> Dict:
        """Interface de chat avec réponse complète (état, actions, métriques...)."""
        channel_enum = self._resolve_channel(channel)
        return await self.orchestrator.handle_message(user_id, message, channel_enum)

    def get_history(self, user_id: str) -> List[Dict]:
        return self.orchestrator.get_conversation_history(user_id)

    def get_metrics(self) -> Dict:
        return self.orchestrator.get_metrics()
