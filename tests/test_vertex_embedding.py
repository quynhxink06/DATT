"""Offline tests for Vertex embedding configuration and Qdrant compatibility."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import types as pytypes
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.vertex_client import VertexAIClient, load_project_env, vertex_client
from scripts.embed_rag_local import (
    DEFAULT_VERTEX_EMBED_MODEL,
    VertexEmbedder,
    ensure_qdrant_collection,
    resolve_embed_provider,
)


class VertexConfigurationTests(unittest.TestCase):
    def test_load_project_env_does_not_replace_existing_values(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / ".env").write_text("VERTEX_TEST_EXISTING=file-value\nVERTEX_TEST_NEW=new-value\n", encoding="utf-8")
            with patch.dict(os.environ, {"VERTEX_TEST_EXISTING": "shell-value"}, clear=False):
                os.environ.pop("VERTEX_TEST_NEW", None)
                load_project_env(root)
                self.assertEqual(os.environ["VERTEX_TEST_EXISTING"], "shell-value")
                self.assertEqual(os.environ["VERTEX_TEST_NEW"], "new-value")

    def test_project_id_is_read_from_service_account_json(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            credential_file = Path(temp_dir) / "service-account.json"
            credential_file.write_text(json.dumps({"type": "service_account", "project_id": "derived-project"}))
            with patch.dict(
                os.environ,
                {"VERTEX_PROJECT_ID": "", "GOOGLE_APPLICATION_CREDENTIALS": str(credential_file)},
                clear=False,
            ):
                client = VertexAIClient()
                self.assertEqual(client.project_id, "derived-project")
                self.assertEqual(client.detect_auth_method(), "service_account")

    def test_empty_credentials_remain_unconfigured(self) -> None:
        with patch.dict(
            os.environ,
            {"VERTEX_PROJECT_ID": "", "GOOGLE_APPLICATION_CREDENTIALS": "", "VERTEX_API_KEY": ""},
            clear=False,
        ):
            self.assertEqual(VertexAIClient().detect_auth_method(), "none")

    def test_provider_resolution(self) -> None:
        self.assertEqual(resolve_embed_provider("vertex", "BAAI/bge-m3"), "vertex")
        self.assertEqual(resolve_embed_provider("local", "gemini-embedding-001"), "local")
        self.assertEqual(resolve_embed_provider("auto", "gemini-embedding-001"), "vertex")
        self.assertEqual(resolve_embed_provider("auto", "text-embedding-005"), "vertex")
        self.assertEqual(resolve_embed_provider("auto", "text-multilingual-embedding-002"), "vertex")
        self.assertEqual(resolve_embed_provider("auto", "BAAI/bge-m3"), "local")


class FakeEmbedConfig:
    model_fields = {"task_type": object(), "output_dimensionality": object(), "auto_truncate": object()}

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class VertexEmbedderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[tuple[str, str, FakeEmbedConfig]] = []
        self.lock = threading.Lock()

        def embed_content(*, model, contents, config):
            with self.lock:
                self.calls.append((model, contents, config))
            # Different small vectors make ordering visible in the returned batch.
            marker = float(ord(contents[0]))
            time.sleep(0.002 if contents[0] == "a" else 0)
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[marker, 1.0])])

        self.sdk = SimpleNamespace(models=SimpleNamespace(embed_content=embed_content))
        self.client_factory = Mock(return_value=self.sdk)
        self.cache_client_patch = patch.object(vertex_client, "_genai_client", None)
        self.cache_signature_patch = patch.object(vertex_client, "_client_signature", None)
        self.cache_client_patch.start()
        self.cache_signature_patch.start()
        self.addCleanup(self.cache_client_patch.stop)
        self.addCleanup(self.cache_signature_patch.stop)
        genai_types = pytypes.ModuleType("google.genai.types")
        genai_types.EmbedContentConfig = FakeEmbedConfig
        genai_module = pytypes.ModuleType("google.genai")
        genai_module.types = genai_types
        genai_module.Client = self.client_factory
        google_module = pytypes.ModuleType("google")
        google_module.genai = genai_module
        self.modules_patch = patch.dict(
            sys.modules,
            {"google": google_module, "google.genai": genai_module, "google.genai.types": genai_types},
        )
        self.modules_patch.start()
        self.addCleanup(self.modules_patch.stop)
        self.env_patch = patch.dict(
            os.environ,
            {"VERTEX_API_KEY": "offline-test-key", "VERTEX_PROJECT_ID": "", "GOOGLE_APPLICATION_CREDENTIALS": ""},
        )
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def test_sends_one_text_per_request_and_preserves_order_and_task_type(self) -> None:
        embedder = VertexEmbedder(model_name=DEFAULT_VERTEX_EMBED_MODEL, concurrency=4)
        vectors, sparse = embedder.encode_batch(["a", "b", "c", "d"], 4, task_type="RETRIEVAL_DOCUMENT")
        self.assertIsNone(sparse)
        self.assertEqual([vector[0] for vector in vectors], [float(ord(text)) for text in "abcd"])
        self.assertEqual(len(self.calls), 4)
        self.assertEqual({call[1] for call in self.calls}, set("abcd"))
        self.assertTrue(all(call[2].task_type == "RETRIEVAL_DOCUMENT" for call in self.calls))
        self.assertTrue(all(call[2].auto_truncate is True for call in self.calls))
        self.assertGreaterEqual(self.client_factory.call_count, 1)
        self.assertLessEqual(self.client_factory.call_count, 4)
        for call in self.client_factory.call_args_list:
            self.assertEqual(call.kwargs, {"vertexai": True, "api_key": "offline-test-key"})

        embedder.encode_batch(["q"], 1, task_type="RETRIEVAL_QUERY")
        self.assertEqual(self.calls[-1][2].task_type, "RETRIEVAL_QUERY")

    def test_reduced_dimensions_are_l2_normalized(self) -> None:
        def reduced_embedding(*, model, contents, config):
            self.calls.append((model, contents, config))
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[3.0, 4.0])])

        self.sdk.models.embed_content = reduced_embedding
        embedder = VertexEmbedder(model_name=DEFAULT_VERTEX_EMBED_MODEL, output_dim=768)
        vectors, _ = embedder.encode_batch(["x"], 1)
        self.assertEqual(embedder.output_dimensionality, 768)
        self.assertEqual(embedder.dense_dim, 768)
        self.assertAlmostEqual(vectors[0][0], 0.6)
        self.assertAlmostEqual(vectors[0][1], 0.8)
        self.assertEqual(self.calls[-1][2].output_dimensionality, 768)

    def test_retries_rate_limit_then_succeeds(self) -> None:
        attempts = 0

        def rate_limited(**kwargs):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[1.0, 0.0])])

        self.sdk.models.embed_content = rate_limited
        with patch("scripts.embed_rag_local.time.sleep"):
            vectors, _ = VertexEmbedder().encode_batch(["retry"], 1)
        self.assertEqual(attempts, 2)
        self.assertEqual(vectors, [[1.0, 0.0]])

    def test_retries_ssl_connect_error_then_succeeds(self) -> None:
        class ConnectError(Exception):
            pass

        attempts = 0

        def flaky_embed(*, model, contents, config):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise ConnectError("[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol")
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.25, 0.75])])

        explicit_client = SimpleNamespace(models=SimpleNamespace(embed_content=flaky_embed))
        with patch("scripts.embed_rag_local.time.sleep"):
            vectors, _ = VertexEmbedder(client=explicit_client, concurrency=1).encode_batch(["ssl"], 1)
        self.assertEqual(attempts, 2)
        self.assertEqual(vectors, [[0.25, 0.75]])

    def test_transport_retry_resets_thread_client_and_creates_fresh_client(self) -> None:
        class ConnectError(Exception):
            pass

        def fail_ssl(*, model, contents, config):
            raise ConnectError("[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol")

        first_client = SimpleNamespace(
            models=SimpleNamespace(embed_content=fail_ssl),
            close=Mock(),
        )
        second_client = SimpleNamespace(
            models=SimpleNamespace(
                embed_content=lambda **kwargs: SimpleNamespace(
                    embeddings=[SimpleNamespace(values=[1.0, 0.0])]
                )
            ),
        )
        create_sdk_client = Mock(side_effect=[first_client, second_client])
        with patch.object(vertex_client, "create_sdk_client", create=True, side_effect=create_sdk_client), \
             patch("scripts.embed_rag_local.time.sleep"):
            embedder = VertexEmbedder(concurrency=1)
            vectors, _ = embedder.encode_batch(["fresh tls"], 1)

        self.assertEqual(vectors, [[1.0, 0.0]])
        self.assertEqual(create_sdk_client.call_count, 2)
        first_client.close.assert_called_once_with()
        self.assertIs(embedder._thread_local.client, second_client)


class QdrantCollectionTests(unittest.TestCase):
    def test_existing_collection_dimension_mismatch_explains_recreate(self) -> None:
        fake_models = SimpleNamespace()
        qdrant_module = pytypes.ModuleType("qdrant_client")
        qdrant_module.models = fake_models
        client = SimpleNamespace(
            collection_exists=lambda collection: True,
            get_collection=lambda collection: SimpleNamespace(
                config=SimpleNamespace(params=SimpleNamespace(vectors={"dense": SimpleNamespace(size=3072)}))
            ),
        )
        with patch.dict(sys.modules, {"qdrant_client": qdrant_module}):
            with self.assertRaisesRegex(ValueError, "--recreate"):
                ensure_qdrant_collection(client, "chunks", 768, False, False)


if __name__ == "__main__":
    unittest.main()
