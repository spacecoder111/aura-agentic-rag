from tempfile import TemporaryDirectory
from pathlib import Path

from workspaces.manager import WorkspaceManager
from memory.conversation_store import ConversationStore
from retrieval.query_router import (
    QueryRouter,
    QueryIntent
)


def test_workspace():

    with TemporaryDirectory() as tmp:

        manager = WorkspaceManager(
            Path(tmp)
        )

        workspace = manager.create(
            "Test Workspace"
        )

        assert (
            manager
            .get(workspace.id)
            .name
            == "Test Workspace"
        )

        assert (
            manager
            .vector_path(workspace.id)
            .exists()
        )

        assert (
            manager
            .documents_path(workspace.id)
            .exists()
        )


def test_conversation():

    with TemporaryDirectory() as tmp:

        store = ConversationStore(
            Path(tmp)
        )

        conversation_id = (
            store.create("Test")
        )

        assert (
            store
            .get(conversation_id)["title"]
            == "Test"
        )


def test_router():

    router = QueryRouter()

    assert (
        router.route(
            "hello",
            False
        )
        == QueryIntent.GENERAL
    )

    assert (
        router.route(
            "what does page 10 say?",
            True
        )
        == QueryIntent.PAGE_LOOKUP
    )