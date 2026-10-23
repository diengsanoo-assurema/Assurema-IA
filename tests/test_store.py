import pytest

from assurema_ia.store import SQLiteStore
from assurema_ia.types import AgentType, Channel


@pytest.fixture
def sqlite_store(tmp_path):
    return SQLiteStore(str(tmp_path / "test.db"))


def test_conversation_round_trip_survives_reload(tmp_path):
    db_path = str(tmp_path / "test.db")
    store = SQLiteStore(db_path)
    conv = store.create_conversation("u1", Channel.WEB, AgentType.SALES)
    conv.context["foo"] = "bar"
    store.save_conversation(conv)

    reloaded_store = SQLiteStore(db_path)
    fetched = reloaded_store.get_active_user_conversation("u1")
    assert fetched is not None
    assert fetched.id == conv.id
    assert fetched.context["foo"] == "bar"


def test_end_conversation_hides_it_from_active_lookup(sqlite_store):
    conv = sqlite_store.create_conversation("u2", Channel.WEB, AgentType.SUPPORT)
    sqlite_store.end_conversation(conv.id)
    assert sqlite_store.get_active_user_conversation("u2") is None
    assert sqlite_store.get_conversation(conv.id) is not None


def test_lead_and_ticket_crud(sqlite_store):
    from assurema_ia.models import Lead, Ticket, new_id

    lead = Lead(id=new_id(), email="a@b.com", score=0.8)
    sqlite_store.add_lead(lead)
    sqlite_store.update_lead(lead.id, status="won")
    assert sqlite_store.list_leads()[0].status == "won"

    ticket = Ticket(id=new_id(), user_id="u3", subject="s", description="d")
    sqlite_store.create_ticket(ticket)
    sqlite_store.update_ticket(ticket.id, status="resolved")
    assert sqlite_store.get_ticket(ticket.id).status == "resolved"
