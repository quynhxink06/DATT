"""Offline contract tests for the unified chat and streaming routes."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from qdrant_client import QdrantClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.auth import create_access_token
from app.database import Base, get_db
from app.models import User
from app.rag_api import app
from app.routers import chat_router


class AgenticChatTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine = create_engine(f"sqlite:///{Path(self.temp.name) / 'chat.db'}")
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        with Session(self.engine) as db:
            user = User(email="student@example.test", full_name="Sinh viên", password_hash="unused")
            db.add(user)
            db.commit()
            token, _ = create_access_token(user)
        def test_db():
            with Session(self.engine) as db:
                yield db
        self.addCleanup(app.dependency_overrides.pop, get_db, None)
        app.dependency_overrides[get_db] = test_db
        self.http = TestClient(app, headers={"Authorization": f"Bearer {token}"})
        self.addCleanup(self.http.close)
        self.search = Mock(return_value={
            "collection": "thanglong_hoc_vu", "search_mode": "dense", "total": 1,
            "took_ms": 2, "results": [],
        })
        self.search_patch = patch.object(chat_router, "execute_rag_search", self.search)
        self.search_patch.start()
        self.addCleanup(self.search_patch.stop)
        self.configured = patch.object(chat_router.vertex_client, "is_configured", return_value=True)
        self.configured.start()
        self.addCleanup(self.configured.stop)

    @staticmethod
    def result(answer="Xin chào!", *, mode="vertex_ai", citations=None, search_mode="none",
               total=0, fallback=None, filters=None):
        return SimpleNamespace(
            answer=answer, mode=mode, model_used="gemini-test", prompt_tokens=4,
            completion_tokens=3, used_citations=citations or [], fallback_reason=fallback,
            ttft_ms=12.5, total_ms=33.0,
            retrieval={
                "collection": "thanglong_hoc_vu", "search_mode": search_mode, "total": total,
                "took_ms": 2, "results": [], "effective_query": "q", "query_contextualized": False,
                "grounding": {"is_grounded": total > 0}, "agent": {"tool_calls": 0 if total == 0 else 1},
            },
        )

    def test_direct_chat_greeting_and_general_turn_do_not_search(self):
        run = Mock(side_effect=[self.result("Chào bạn!"), self.result("Bạn có thể hỏi mình." )])
        with patch.object(chat_router, "run_agentic_chat", run):
            for message in ("Chào bạn", "Bạn có thể giúp gì?"):
                response = self.http.post("/api/chat", json={"message": message})
                self.assertEqual(response.status_code, 200, response.text)
                payload = response.json()
                self.assertEqual(payload["retrieval"]["search_mode"], "none")
                self.assertEqual(payload["citations"], [])
                self.assertEqual(payload["retrieval"]["agent"]["tool_calls"], 0)
        self.search.assert_not_called()
        self.assertEqual(run.call_count, 2)

    def test_academic_question_passes_tool_search_and_returns_citation(self):
        citation = {"index": 1, "doc_id": "hoc-phi", "title": "Thông báo học phí"}
        def run(**kwargs):
            kwargs["search_fn"](SimpleNamespace(query="Học phí K38", top_k=5))
            return self.result("Hạn nộp là 20/9 [1].", citations=[citation], search_mode="dense", total=1)
        with patch.object(chat_router, "run_agentic_chat", side_effect=run):
            response = self.http.post("/api/chat", json={"message": "Học phí K38 khi nào?"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["citations"], [citation])
        self.search.assert_called_once()

    def test_multi_part_question_can_dispatch_two_search_tools_and_preserve_filters(self):
        citation_list = [
            {"index": 1, "doc_id": "hoc-phi"}, {"index": 2, "doc_id": "hoc-bong"},
        ]
        requests = []
        def run(**kwargs):
            for query in ("học phí K38", "học bổng K38"):
                request = SimpleNamespace(query=query, top_k=kwargs["filters"]["top_k"],
                                          cohort=kwargs["filters"].get("cohort"),
                                          year=kwargs["filters"].get("year"),
                                          topic_slug=kwargs["filters"].get("topic_slug"))
                requests.append(request)
                kwargs["search_fn"](request)
            return self.result("Học phí [1]; học bổng [2].", citations=citation_list,
                               search_mode="dense", total=2)
        with patch.object(chat_router, "run_agentic_chat", side_effect=run):
            response = self.http.post("/api/chat", json={
                "message": "Học phí và học bổng K38?", "cohort": "K38", "year": 2025,
                "topic_slug": "hoc-vu",
            })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(requests), 2)
        self.assertTrue(all((r.cohort, r.year, r.topic_slug) == ("K38", 2025, "hoc-vu") for r in requests))
        self.assertEqual(response.json()["citations"], citation_list)
        self.assertEqual(self.search.call_count, 2)

    def test_stream_emits_status_delta_done_and_persists_both_messages(self):
        result = self.result("Hạn nộp 20/9 [1].", citations=[{"index": 1, "doc_id": "hoc-phi"}],
                             search_mode="dense", total=1)
        def stream(**_kwargs):
            yield {"event": "status", "data": {"stage": "searching", "queries": ["học phí"]}}
            yield {"event": "delta", "data": {"text": "Hạn nộp "}}
            yield {"event": "delta", "data": {"text": "20/9 [1]."}}
            yield {"event": "result", "data": result}
        with patch.object(chat_router, "stream_agentic_chat", side_effect=stream):
            response = self.http.post("/api/chat/stream", json={"message": "Học phí K38?"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("text/event-stream", response.headers["content-type"])
        events = [line for line in response.text.splitlines() if line.startswith("event: ")]
        self.assertEqual(events, ["event: status", "event: delta", "event: delta", "event: done"])
        done_line = next(line[6:] for line in response.text.splitlines() if line.startswith("data: ") and "conversation_id" in line)
        payload = json.loads(done_line)
        self.assertEqual(payload["generation"]["ttft_ms"], 12.5)
        self.assertEqual(payload["generation"]["total_ms"], 33.0)
        messages = self.http.get(f"/api/conversations/{payload['conversation_id']}/messages").json()["messages"]
        self.assertEqual([message["role"] for message in messages], ["user", "assistant"])
        self.assertEqual(messages[-1]["content"], result.answer)

    def test_missing_vertex_key_fallback_is_persisted_without_error(self):
        fallback = self.result("Chưa cấu hình Vertex AI.", mode="mock_no_vertex_key", fallback="no_vertex_key")
        with patch.object(chat_router, "run_agentic_chat", return_value=fallback), \
             patch.object(chat_router.vertex_client, "is_configured", return_value=False):
            response = self.http.post("/api/chat", json={"message": "Xin chào"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["mode"], "mock_no_vertex_key")
        self.assertEqual(response.json()["generation"]["fallback_reason"], "no_vertex_key")

    def test_qdrant_memory_is_available_for_offline_search_fixture(self):
        qdrant = QdrantClient(":memory:")
        self.addCleanup(qdrant.close)
        self.assertEqual(qdrant.get_collections().collections, [])


if __name__ == "__main__":
    unittest.main()
