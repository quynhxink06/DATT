"""
Google Cloud Vertex AI Client (Gemini qua `google-genai` với `vertexai=True`)
- Hỗ trợ đẩy lịch sử hội thoại nhiều lượt (`history_turns`, mặc định tối đa 20 tin nhắn gần nhất theo thứ tự cũ → mới)
  trực tiếp vào `contents` của Vertex AI Gemini.
- Tự động chạy chế độ Mock Fallback (`mode="mock_no_vertex_key"`) khi chưa cấu hình key.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from app.prompts import (
    ACADEMIC_SCOPE_PROMPT, GREETING_ANSWER, OUT_OF_SCOPE_ANSWER, is_greeting, local_academic_scope,
)

logger = logging.getLogger("thanglong_rag.vertex")
ROOT_DIR = Path(__file__).resolve().parent.parent


def load_project_env(repo_root: Path | None = None) -> None:
    """Load the repository .env without replacing variables already set by the caller."""
    env_path = (repo_root or ROOT_DIR) / ".env"
    try:
        from dotenv import load_dotenv

        load_dotenv(env_path, override=False)
        return
    except ImportError:
        pass
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        if separator and key.strip():
            value = value.strip().strip("\"'")
            os.environ.setdefault(key.strip(), value)


def _env_bool(name: str, default: bool = True) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


class VertexAIClient:
    def __init__(self) -> None:
        self._genai_client: Any = None
        self._client_signature: tuple[str, ...] | None = None

    @property
    def project_id(self) -> str:
        project = os.getenv("VERTEX_PROJECT_ID", "").strip()
        if project:
            return project
        credentials_path = self.credentials_path
        if not credentials_path:
            return ""
        try:
            with open(credentials_path, encoding="utf-8") as credentials_file:
                project = str(json.load(credentials_file).get("project_id") or "").strip()
                return project
        except (OSError, ValueError, AttributeError):
            return ""

    @property
    def location(self) -> str:
        return os.getenv("VERTEX_LOCATION", "asia-southeast1").strip() or "asia-southeast1"

    @property
    def model_name(self) -> str:
        return os.getenv("VERTEX_MODEL", "gemini-3.5-flash").strip() or "gemini-3.5-flash"

    @property
    def api_key(self) -> str:
        return os.getenv("VERTEX_API_KEY", "").strip()

    @property
    def credentials_path(self) -> str:
        configured = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
        if not configured:
            return ""
        path = Path(configured).expanduser()
        candidates = [path] if path.is_absolute() else [Path.cwd() / path, ROOT_DIR / path]
        for candidate in candidates:
            if candidate.is_file():
                resolved = str(candidate.resolve())
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = resolved
                return resolved
        return configured

    @property
    def mock_fallback_enabled(self) -> bool:
        return _env_bool("VERTEX_MOCK_FALLBACK", True)

    @property
    def temperature(self) -> float:
        try:
            return float(os.getenv("VERTEX_TEMPERATURE", "0.2"))
        except ValueError:
            return 0.2

    @property
    def max_output_tokens(self) -> int:
        try:
            return int(os.getenv("VERTEX_MAX_OUTPUT_TOKENS", "2048"))
        except ValueError:
            return 2048

    def detect_auth_method(self) -> str:
        cred_file = self.credentials_path
        if self.project_id and cred_file and Path(cred_file).is_file():
            return "service_account"
        if self.api_key:
            return "api_key"
        if self.project_id and _env_bool("VERTEX_USE_ADC", False):
            return "adc"
        return "none"

    def is_configured(self) -> bool:
        return self.detect_auth_method() != "none"

    def get_status(self) -> dict[str, Any]:
        auth_method = self.detect_auth_method()
        configured = auth_method != "none"
        return {
            "status": "configured" if configured else "mock_mode",
            "configured": configured,
            "auth_method": auth_method,
            "project_id": self.project_id or None,
            "location": self.location,
            "model": self.model_name,
            "mock_fallback_enabled": self.mock_fallback_enabled,
            "credentials_file_exists": bool(self.credentials_path and Path(self.credentials_path).is_file()),
        }

    def create_sdk_client(self) -> Any:
        """Create a fresh google-genai client using the configured Vertex AI auth."""
        try:
            from google import genai
        except ImportError as exc:
            raise RuntimeError("Thiếu thư viện google-genai; hãy cài đặt dependencies của ứng dụng.") from exc

        cred_file = self.credentials_path
        auth_method = self.detect_auth_method()
        if auth_method == "none" and cred_file and not Path(cred_file).is_file():
            raise RuntimeError(
                f"Không tìm thấy file Service Account tại GOOGLE_APPLICATION_CREDENTIALS={cred_file}. "
                "Hãy kiểm tra đường dẫn credentials trong .env."
            )
        if auth_method == "api_key":
            return genai.Client(vertexai=True, api_key=self.api_key)
        elif auth_method in ("service_account", "adc"):
            return genai.Client(
                vertexai=True,
                project=self.project_id,
                location=self.location,
            )
        else:
            raise RuntimeError(
                "Chưa cấu hình thông tin xác thực Vertex AI: đặt GOOGLE_APPLICATION_CREDENTIALS, "
                "VERTEX_API_KEY hoặc VERTEX_PROJECT_ID cùng VERTEX_USE_ADC=true."
            )

    def _get_sdk_client(self) -> Any:
        auth_method = self.detect_auth_method()
        sig = (auth_method, self.project_id, self.location, self.api_key, self.credentials_path)
        if self._genai_client is not None and self._client_signature == sig:
            return self._genai_client

        self._genai_client = self.create_sdk_client()
        self._client_signature = sig
        return self._genai_client

    @staticmethod
    def build_vertex_contents(
        history_turns: list[dict[str, Any]] | None,
        current_user_prompt: str,
    ) -> list[Any]:
        """
        Chuyển danh sách `history_turns` (đã sắp từ cũ → mới, tối đa CHAT_HISTORY_LIMIT=20 tin nhắn)
        cùng `current_user_prompt` sang danh sách `google.genai.types.Content` chuẩn multi-turn cho Gemini:
        - Luôn bắt đầu bằng `role="user"`
        - Gộp các tin nhắn liên tiếp cùng role để đảm bảo luân phiên `user` / `model` hợp lệ với Vertex AI.
        """
        from google.genai import types

        normalized: list[tuple[str, str]] = []
        for turn in history_turns or []:
            raw_role = str(turn.get("role") or "user").strip().lower()
            sdk_role = "model" if raw_role in ("assistant", "model") else "user"
            text = str(turn.get("content") or "").strip()
            if not text:
                continue

            if not normalized and sdk_role == "model":
                # Nếu cửa sổ cắt 20 tin nhắn bắt đầu bằng tin nhắn assistant, bọc ngữ cảnh mở đầu ở role user
                normalized.append(("user", "(Ngữ cảnh câu trả lời trước đó trong cuộc trò chuyện)"))
                normalized.append(("model", text))
            elif normalized and normalized[-1][0] == sdk_role:
                prev_role, prev_text = normalized[-1]
                normalized[-1] = (prev_role, f"{prev_text}\n\n{text}")
            else:
                normalized.append((sdk_role, text))

        if normalized and normalized[-1][0] == "user":
            prev_role, prev_text = normalized[-1]
            normalized[-1] = (prev_role, f"{prev_text}\n\n{current_user_prompt}")
        else:
            normalized.append(("user", current_user_prompt))

        return [
            types.Content(role=role, parts=[types.Part.from_text(text=txt)])
            for role, txt in normalized
        ]

    def _generate_content(
        self, user_prompt: str, history_turns: list[dict[str, Any]] | None, config: Any,
    ) -> tuple[str, int, int]:
        resp = self._get_sdk_client().models.generate_content(
            model=self.model_name,
            contents=self.build_vertex_contents(history_turns, user_prompt),
            config=config,
        )
        usage = getattr(resp, "usage_metadata", None)
        return (
            (getattr(resp, "text", None) or "").strip(),
            int(getattr(usage, "prompt_token_count", 0) or 0),
            int(getattr(usage, "candidates_token_count", 0) or 0),
        )

    def _fast_thinking_config(self, *, final: bool = False) -> Any:
        from google.genai import types

        model = self.model_name.split("/")[-1]
        if model in {"gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3-flash-preview"}:
            return types.ThinkingConfig(thinking_level="LOW" if final else "MINIMAL")
        if model == "gemini-2.5-flash":
            return types.ThinkingConfig(thinking_budget=512 if final else 0)
        return None

    def get_low_latency_thinking_config(self) -> Any:
        """Return the lowest-latency thinking configuration supported by this model."""
        from google.genai import types

        model = self.model_name.split("/")[-1]
        if model in {"gemini-2.5-flash", "gemini-2.5-flash-lite"}:
            return types.ThinkingConfig(thinking_budget=0)
        if model in {"gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3-flash-preview"}:
            return types.ThinkingConfig(thinking_level="MINIMAL")
        return None

    def stream_with_tools(
        self,
        *,
        system_prompt: str,
        contents: list[Any],
        tools: list[Any] | None = None,
        tool_config: Any = None,
        timeout_ms: int | None = None,
    ) -> Iterator[Any]:
        """Stream Gemini text or native function calls with a low-latency configuration."""
        from google.genai import types

        config_args: dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": self.temperature,
            "max_output_tokens": self.max_output_tokens,
            "thinking_config": self.get_low_latency_thinking_config(),
        }
        if tools:
            config_args["tools"] = tools
        if tool_config is not None:
            config_args["tool_config"] = tool_config
        if timeout_ms:
            config_args["http_options"] = types.HttpOptions(timeout=timeout_ms)
        return self._get_sdk_client().models.generate_content_stream(
            model=self.model_name,
            contents=contents,
            config=types.GenerateContentConfig(**config_args),
        )

    def generate_json(
        self, system_prompt: str, user_prompt: str, *, timeout_ms: int, max_output_tokens: int,
        fast: bool = False, final: bool = False,
    ) -> tuple[str, int, int]:
        from google.genai import types

        return self._generate_content(
            user_prompt,
            None,
            types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                thinking_config=self._fast_thinking_config(final=final) if fast else None,
                temperature=0,
                max_output_tokens=max_output_tokens,
                http_options=types.HttpOptions(timeout=timeout_ms),
            ),
        )

    def answer_without_retrieval(
        self, query: str, history_turns: list[dict[str, Any]], *, fast: bool = False,
    ) -> dict[str, Any] | None:
        if is_greeting(query):
            return {
                "answer": GREETING_ANSWER,
                "mode": "greeting",
                "model_used": "local-scope",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "used_citations": [],
            }

        decision = local_academic_scope(query, history_turns)
        if decision is True:
            return None

        prompt_tokens = completion_tokens = 0
        model_used = "local-scope"
        if decision is None and self.is_configured():
            context = [
                {"role": turn["role"], "content": turn["content"][:1200]}
                for turn in history_turns[-4:]
            ]
            try:
                raw, prompt_tokens, completion_tokens = self.generate_json(
                    ACADEMIC_SCOPE_PROMPT,
                    json.dumps({"question": query, "history": context}, ensure_ascii=False),
                    timeout_ms=15_000,
                    max_output_tokens=1024,
                    fast=fast,
                )
                result = json.loads(raw or "")
                if isinstance(result, dict) and set(result) == {"academic"}:
                    if result["academic"] is True:
                        return None
                    if result["academic"] is False:
                        model_used = self.model_name
            except Exception as exc:
                logger.info("Không phân loại được phạm vi câu hỏi (%s)", type(exc).__name__)

        return {
            "answer": OUT_OF_SCOPE_ANSWER,
            "mode": "out_of_scope",
            "model_used": model_used,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "used_citations": [],
        }

    def _build_mock_response(
        self,
        query: str,
        citations: list[dict[str, Any]],
        retrieved_items: list[dict[str, Any]],
        grounding: dict[str, Any],
        history_turns: list[dict[str, Any]] | None = None,
        effective_search_query: str | None = None,
        fallback_reason: str = "no_vertex_key",
    ) -> dict[str, Any]:
        hist_count = len(history_turns or [])
        if not retrieved_items or not grounding.get("is_grounded", False):
            missing = grounding.get("missing_anchors") or []
            missing_note = (
                f" (không có tài liệu nào đề cập tới: **{', '.join(missing)}**)"
                if missing
                else ""
            )
            answer = (
                "Hiện tại trong kho tài liệu học vụ Trường Đại học Thăng Long **chưa có văn bản quy định "
                f"hoặc thông tin chính thức** trả lời trực tiếp cho nội dung bạn hỏi{missing_note}.\n\n"
                "Theo nguyên tắc tư vấn học vụ chính xác, hệ thống không suy đoán hoặc sử dụng nguồn ngoài nhà trường. "
                "Bạn vui lòng:\n"
                "- Liên hệ trực tiếp **Phòng Đào tạo** hoặc **Phòng Công tác Chính trị - Sinh viên** Trường Đại học Thăng Long.\n"
                "- Hoặc tra cứu thông báo mới nhất trên cổng thông tin chính thức: https://thanglong.edu.vn/vi/thong-bao\n\n"
                f"*(Phản hồi từ chế độ kiểm thử local `mock_no_vertex_key` · đã nạp `{hist_count}` tin nhắn lịch sử — "
                "khi cấu hình Vertex AI key trong `.env`, Gemini sẽ trực tiếp diễn giải câu trả lời.)*"
            )
            return {
                "answer": answer,
                "mode": "mock_no_vertex_key",
                "model_used": "mock-extractive-rag (no-vertex-key)",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "used_citations": [],
                "history_messages_used": hist_count,
                "fallback_reason": fallback_reason,
            }

        top_n = min(3, len(retrieved_items), len(citations))
        ctx_note = ""
        if hist_count > 0:
            if effective_search_query and effective_search_query.strip() != query.strip():
                ctx_note = f" *(đã kết hợp `{hist_count}` tin nhắn lịch sử & mở rộng ngữ cảnh truy vấn)*"
            else:
                ctx_note = f" *(đã nạp `{hist_count}` tin nhắn lịch sử hội thoại)*"

        lines: list[str] = [
            f"Dựa trên kho tài liệu học vụ Trường Đại học Thăng Long liên quan đến câu hỏi **\"{query.strip()}\"**"
            f"{ctx_note} (truy xuất Hybrid BGE-M3 từ Qdrant), dưới đây là các quy định và thông tin chính thức:\n"
        ]

        ref_lines: list[str] = ["\n### Nguồn tham khảo"]
        used_citations: list[dict[str, Any]] = []

        for i in range(top_n):
            item = retrieved_items[i]
            cit = citations[i]
            idx = cit["index"]
            used_citations.append(cit)

            raw_text = str(item.get("text") or item.get("parent_text") or "").strip()
            if "|" in raw_text and "---" in raw_text:
                excerpt_lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
                excerpt = "\n  ".join(excerpt_lines[:12])
                if len(excerpt_lines) > 12:
                    excerpt += "\n  *(...xem thêm chi tiết trong văn bản gốc)*"
            else:
                compact = re.sub(r"\s+", " ", raw_text).strip()
                excerpt = compact[:520].rstrip() + ("…" if len(compact) > 520 else "")

            meta_badges: list[str] = []
            if cit.get("academic_year"):
                meta_badges.append(f"Năm học {cit['academic_year']}")
            elif cit.get("year"):
                meta_badges.append(f"Năm {cit['year']}")
            if cit.get("cohorts"):
                meta_badges.append("Khóa " + ", ".join(cit["cohorts"][:4]))
            badge_str = f" ({' · '.join(meta_badges)})" if meta_badges else ""

            heading_str = (
                f" — *{cit['heading_path']}*"
                if cit.get("heading_path") and cit["heading_path"] != cit["title"]
                else ""
            )
            lines.append(f"- **[{idx}] {cit['title']}**{badge_str}{heading_str}:\n  {excerpt} [{idx}]")

            url = cit.get("source_page_url") or cit.get("target_url") or ""
            url_part = f" — [Xem nguồn]({url})" if url else ""
            ref_lines.append(f"- **[{idx}]** {cit['title']}{badge_str}{url_part}")

        lines.extend(ref_lines)
        lines.append(
            f"\n*(Chế độ `mock_no_vertex_key` · `history_messages_used={hist_count}`: Ngữ cảnh Qdrant và trích dẫn là dữ liệu thật 100%; "
            "thêm `VERTEX_PROJECT_ID` + `GOOGLE_APPLICATION_CREDENTIALS` hoặc `VERTEX_API_KEY` vào `.env` để bật Gemini sinh câu trả lời tự nhiên.)*"
        )

        return {
            "answer": "\n".join(lines),
            "mode": "mock_no_vertex_key",
            "model_used": "mock-extractive-rag (no-vertex-key)",
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "used_citations": used_citations,
            "history_messages_used": hist_count,
            "fallback_reason": fallback_reason,
        }

    def generate_answer(
        self,
        query: str,
        system_prompt: str,
        user_prompt: str,
        citations: list[dict[str, Any]],
        retrieved_items: list[dict[str, Any]],
        grounding: dict[str, Any],
        history_turns: list[dict[str, Any]] | None = None,
        effective_search_query: str | None = None,
        timeout_ms: int | None = None,
        fast: bool = False,
    ) -> dict[str, Any]:
        hist_count = len(history_turns or [])
        if not self.is_configured():
            if self.mock_fallback_enabled:
                return self._build_mock_response(
                    query=query,
                    citations=citations,
                    retrieved_items=retrieved_items,
                    grounding=grounding,
                    history_turns=history_turns,
                    effective_search_query=effective_search_query,
                    fallback_reason="no_vertex_key",
                )
            raise RuntimeError(
                "Vertex AI chưa được cấu hình (thiếu VERTEX_PROJECT_ID/GOOGLE_APPLICATION_CREDENTIALS hoặc VERTEX_API_KEY) "
                "và VERTEX_MOCK_FALLBACK=false."
            )

        try:
            from google.genai import types

            answer_text, prompt_tokens, completion_tokens = self._generate_content(
                user_prompt,
                history_turns,
                types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=self.temperature,
                    thinking_config=self._fast_thinking_config() if fast else None,
                    max_output_tokens=self.max_output_tokens,
                    http_options=types.HttpOptions(timeout=timeout_ms) if timeout_ms else None,
                ),
            )
            if not answer_text:
                answer_text = (
                    "Không nhận được phản hồi văn bản từ mô hình Vertex AI. "
                    "Vui lòng thử lại hoặc kiểm tra bộ lọc nội dung."
                )

            cited_nums = {int(m) for m in re.findall(r"\[(\d+)\]", answer_text)}
            used_citations = [c for c in citations if c["index"] in cited_nums]
            if not fast and not used_citations and (cited_nums or grounding.get("is_grounded", True)):
                used_citations = citations
            if answer_text == OUT_OF_SCOPE_ANSWER:
                used_citations = []

            return {
                "answer": answer_text,
                "mode": "vertex_ai",
                "model_used": self.model_name,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "used_citations": used_citations,
                "history_messages_used": hist_count,
                "fallback_reason": None,
            }
        except Exception as exc:
            logger.warning("Lỗi khi gọi Vertex AI (%s)", type(exc).__name__)
            if self.mock_fallback_enabled:
                return self._build_mock_response(
                    query=query,
                    citations=citations,
                    retrieved_items=retrieved_items,
                    grounding=grounding,
                    history_turns=history_turns,
                    effective_search_query=effective_search_query,
                    fallback_reason=f"vertex_error: {type(exc).__name__}",
                )
            raise


vertex_client = VertexAIClient()
