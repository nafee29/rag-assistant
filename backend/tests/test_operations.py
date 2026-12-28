"""Traces, the usage page, sharing with approval, stuck files, and rebuilding the index."""

# The fixtures of other test files are used by name.
# ruff: noqa: F811

import asyncio
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app import index, llm, storage, worker
from app.answer import answer
from app.db import new_session
from app.models import Conversation, DocumentVersion, Message, Status
from app.reindex import reindex
from app.search import search
from tests.test_access import PRIVATE_TEXT, add_version, texts  # noqa: F401
from tests.test_auth import PDF, api, as_user  # noqa: F401


@pytest.fixture
def ask(db, monkeypatch):
    def run(user, question: str, *words: str, error: Exception | None = None):
        def stream(models, system, turns):
            if error:
                raise error
            usage = llm.Usage("gemini/gemini-3.5-flash-lite", 1000, 100)
            return llm.Reply(usage.model, iter(words), usage, ["gemini/gemini-3.8-flash"])

        monkeypatch.setattr(llm, "stream", stream)
        conversation = Conversation(id=uuid.uuid4(), user_id=user.id, title=question)
        db.add(conversation)
        db.commit()
        return list(answer(db, user, conversation, question))[-1]

    return run


def test_every_answer_records_its_steps_and_cost(db, make_user, add_version, ask):
    ana = make_user("ana")
    add_version(ana, PRIVATE_TEXT)
    done = ask(ana, "secret bonus", "It is 50 percent [1].")
    assert [s["name"] for s in done.trace["steps"]] == ["understand", "search", "write"]
    assert done.trace["steps"][-1]["failed_models"] == ["gemini/gemini-3.8-flash"]
    assert done.trace["cost_usd"] == pytest.approx(0.00055)
    saved = db.query(Message).filter_by(role="user").one().trace
    assert saved["outcome"] == "answered"
    # Admins see traces, so what people ask must stay out of them.
    assert "bonus" not in str(saved)


def test_a_failed_answer_is_recorded_too(db, make_user, add_version, ask):
    ana = make_user("ana")
    add_version(ana, PRIVATE_TEXT)
    with pytest.raises(llm.AllModelsFailed):
        ask(ana, "secret bonus", error=llm.AllModelsFailed("busy"))
    assert db.query(Message).one().trace["outcome"] == "failed"


@pytest.mark.parametrize("second_try_works", [True, False])
def test_a_cut_off_answer_is_written_again(
    db, make_user, add_version, monkeypatch, second_try_works
):
    ana = make_user("ana")
    add_version(ana, PRIVATE_TEXT)
    tries = []

    def words():
        yield "It is"
        if len(tries) == 1 or not second_try_works:
            raise llm.CutOff("ended with None")
        yield " 50 percent [1]."

    def stream(models, system, turns):
        tries.append(1)
        usage = llm.Usage("gemini/gemini-3.5-flash-lite", 1000, 100)
        return llm.Reply(usage.model, words(), usage)

    monkeypatch.setattr(llm, "stream", stream)
    conversation = Conversation(id=uuid.uuid4(), user_id=ana.id, title="bonus")
    db.add(conversation)
    db.commit()
    if second_try_works:
        first, done = answer(db, ana, conversation, "secret bonus")
        assert (first.text, done.text) == ("It is", "It is 50 percent [1].")
        writes = [s for s in done.trace["steps"] if s["name"] == "write"]
        assert [s.get("cut_off", False) for s in writes] == [True, False]
        assert done.trace["cost_usd"] == pytest.approx(2 * 0.00055)
    else:
        with pytest.raises(llm.CutOff):
            list(answer(db, ana, conversation, "secret bonus"))
        assert db.query(Message).one().trace["outcome"] == "failed"
    assert len(tries) == 2


def test_usage_page_adds_up_and_is_for_admins(db, api, make_user, add_version, ask):
    ana, admin = make_user("ana"), make_user("root", role="admin")
    add_version(ana, PRIVATE_TEXT)
    ask(ana, "secret bonus", "It is 50 percent [1].")
    ask(ana, "secret bonus", "I couldn't find that in the documents.")
    assert api.get("/admin/usage", headers=as_user(ana)).status_code == 403
    page = api.get("/admin/usage?days=7", headers=as_user(admin)).json()
    assert (page["totals"]["questions"], page["totals"]["not_found"]) == (2, 1)
    assert page["totals"]["cost_usd"] == pytest.approx(0.0011)
    assert len(page["days"]) == 7
    assert page["days"][-1]["questions"] == 2
    assert len(page["recent"]) == 2


def test_a_member_shares_only_after_an_admin_agrees(db, api, make_user, add_version):
    ana, ben, admin = make_user("ana"), make_user("ben"), make_user("root", role="admin")
    document, version = add_version(ana, PRIVATE_TEXT)
    storage.save(version.id, b"%PDF-1.7 fake")
    sharing, file = f"/documents/{document.id}/sharing", f"/versions/{version.id}/file"

    def share(user, shared=True):
        return api.put(sharing, json={"shared": shared}, headers=as_user(user))

    # Nobody else can start it, and an admin cannot share or open what was not offered.
    assert share(ben).status_code == share(admin).status_code == 404
    assert api.get(file, headers=as_user(admin)).status_code == 404
    asked = share(ana).json()
    assert (asked["visibility"], asked["share_requested"]) == ("private", True)
    assert share(ben).status_code == 404
    assert search(db, ben, "secret bonus") == search(db, admin, "secret bonus") == []

    # The admin sees the request and may open the file. Ben may not.
    assert api.get("/admin/share-requests", headers=as_user(ben)).status_code == 403
    [request] = api.get("/admin/share-requests", headers=as_user(admin)).json()
    assert request["owner_email"] == "ana@example.com"
    assert api.get(file, headers=as_user(admin)).status_code == 200
    assert api.get(file, headers=as_user(ben)).status_code == 404

    done = share(admin).json()
    assert (done["visibility"], done["share_requested"]) == ("shared", False)
    assert texts(search(db, ben, "secret bonus")) == [PRIVATE_TEXT]

    # What was approved cannot be swapped afterwards. Taking it back needs no approval.
    swap = {"files": PDF, "data": {"document_id": str(document.id)}}
    assert api.post("/documents", **swap, headers=as_user(ana)).status_code == 403
    assert share(ana, shared=False).status_code == 200
    assert search(db, ben, "secret bonus") == []
    assert texts(search(db, ana, "secret bonus")) == [PRIVATE_TEXT]


def test_a_new_file_cancels_the_request(db, api, make_user, add_version):
    ana, admin = make_user("ana"), make_user("root", role="admin")
    document, _ = add_version(ana, PRIVATE_TEXT)
    sharing = f"/documents/{document.id}/sharing"
    api.put(sharing, json={"shared": True}, headers=as_user(ana))
    api.post("/documents", files=PDF, data={"document_id": str(document.id)}, headers=as_user(ana))
    assert api.put(sharing, json={"shared": True}, headers=as_user(admin)).status_code == 404


def test_a_file_shared_while_it_is_read_is_found(db, make_user, add_version, monkeypatch):
    ana, ben = make_user("ana"), make_user("ben")
    add = index.add

    def share_meanwhile(document, chunks):
        add(document, chunks)
        with new_session() as other:
            other.execute(text("update documents set visibility = 'shared'"))
            other.commit()

    monkeypatch.setattr(index, "add", share_meanwhile)
    add_version(ana, "Office opens at nine")
    assert texts(search(db, ben, "office opens")) == ["Office opens at nine"]


@pytest.mark.parametrize(
    ("attempts", "job", "file"),
    [(0, "todo", Status.PARSING), (2, "failed", Status.FAILED)],
)
def test_a_file_whose_worker_died(db, make_user, add_version, attempts, job, file):
    _, version = add_version(make_user("ana"), "Some text")
    version.status = Status.PARSING
    db.execute(text("delete from procrastinate_jobs"))
    worker.enqueue(db, version.id)
    # As the database looks after a power cut: the job is running, but no worker is alive.
    db.execute(
        text("update procrastinate_jobs set status = 'doing', attempts = :a"), {"a": attempts}
    )
    db.commit()

    async def recover():
        async with worker.jobs.open_async():
            context = SimpleNamespace(app=worker.jobs)
            await worker.recover_stuck.func(context, int(datetime.now(UTC).timestamp()))

    asyncio.run(recover())
    assert db.scalar(text("select status from procrastinate_jobs")) == job
    db.expire_all()
    assert db.get(DocumentVersion, version.id).status == file


def test_the_index_can_be_rebuilt(db, make_user, add_version):
    ana, ben = make_user("ana"), make_user("ben")
    document, _ = add_version(ana, "Minimum length is 8")
    add_version(ana, "Minimum length is 15", document=document, number=2)
    index.client().delete_collection("test_chunks")
    assert reindex(db) == 2
    assert texts(search(db, ana, "minimum length")) == ["Minimum length is 15"]
    assert search(db, ben, "minimum length") == []
