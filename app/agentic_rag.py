"""Native function-calling and streaming orchestration for academic RAG chat."""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable, Generator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from app.prompts import AGENTIC_SYSTEM_PROMPT, SYSTEM_PROMPT, assess_grounding, build_citations, build_rag_user_prompt
from app.rag_engine import QDRANT_COLLECTION, SearchRequest, execute_rag_search
from app.vertex_client import VertexAIClient, vertex_client

logger = logging.getLogger(__name__)
MAX_TOOL_ROUNDS = 2
MAX_SEARCHES = 3
_SEARCH_FILTERS = ("topic_slug", "year", "min_year", "academic_year", "cohort")
_SEARCH_FIELDS = (*_SEARCH_FILTERS, "chunk_type", "dense_only", "include_parent")


@dataclass(slots=True)
class AgenticResult:
    answer: str
    mode: str
    model_used: str
    prompt_tokens: int
    completion_tokens: int
    used_citations: list[dict[str, Any]]
    fallback_reason: str | None
    retrieval: dict[str, Any]
    ttft_ms: float
    total_ms: float


def _search_tool(types: Any) -> list[Any]:
    declaration = types.FunctionDeclaration(
        name="search_academic_docs",
        description=(
            "Tìm kiếm tài liệu học vụ Đại học Thăng Long. Chỉ đặt topic_slug, year, min_year, "
            "academic_year hoặc cohort khi người dùng nêu rõ giá trị đó; nếu không chắc, bỏ trống "
            "để tìm rộng theo query. Nếu lần đầu không có kết quả, thử lại một lần với query ngắn "
            "rộng hơn và không dùng filter tự suy đoán."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Câu truy vấn ngữ nghĩa ngắn, đủ ngữ cảnh."},
                "topic_slug": {"type": "string"},
                "year": {"type": "integer"},
                "min_year": {"type": "integer"},
                "academic_year": {"type": "string"},
                "cohort": {"type": "string"},
                "top_k": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": ["query"],
        },
    )
    return [types.Tool(function_declarations=[declaration])]


def _call_value(call: Any, key: str, default: Any = None) -> Any:
    if isinstance(call, dict):
        return call.get(key, default)
    return getattr(call, key, default)


def _call_args(call: Any) -> dict[str, Any]:
    args = _call_value(call, "args", {}) or {}
    if isinstance(args, dict):
        return args
    if hasattr(args, "model_dump"):
        return args.model_dump()
    if hasattr(args, "dict"):
        return args.dict()
    return {}


def _bounded_top_k(value: Any, default: int) -> int:
    try:
        return max(1, min(10, int(value)))
    except (TypeError, ValueError):
        return max(1, min(10, default))


def _broaden_query(query: str) -> str:
    without_specifics = re.sub(r"\b(?:20\d{2}(?:[-–/]20\d{2})?|k\d{2})\b", "", query, flags=re.IGNORECASE)
    words = without_specifics.split()
    broader = " ".join(words[:8]).strip(" ,;:.-")
    if not broader or broader.casefold() == query.strip().casefold():
        broader = " ".join(query.split()[:6]).strip(" ,;:.-")
    if broader.casefold() == query.strip().casefold() and len(broader) < 120:
        broader = f"{broader} thông tin liên quan".strip()
    return broader[:180] or query[:180]


def _make_search_request(query: str, filters: dict[str, Any], tool_args: dict[str, Any]) -> SearchRequest:
    explicit = {key: value for key, value in filters.items() if value is not None and value is not False}
    params: dict[str, Any] = {}
    for key in _SEARCH_FIELDS:
        user_value = explicit.get(key)
        tool_value = tool_args.get(key)
        value = user_value if user_value is not None else tool_value
        if value is not None and value is not False:
            params[key] = value

    try:
        filter_top_k = int(explicit.get("top_k") or 5)
    except (TypeError, ValueError):
        filter_top_k = 5
    if "top_k" in explicit:
        params["top_k"] = _bounded_top_k(explicit["top_k"], 5)
    elif tool_args.get("top_k") is not None:
        params["top_k"] = _bounded_top_k(tool_args["top_k"], min(filter_top_k, 6))
    else:
        params["top_k"] = max(1, min(filter_top_k, 6))
    return SearchRequest(query=query, **params)


def _function_calls(chunk: Any, types: Any) -> tuple[list[Any], list[Any]]:
    calls = list(getattr(chunk, "function_calls", None) or [])
    model_parts: list[Any] = []
    candidates = getattr(chunk, "candidates", None) or []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        for part in getattr(content, "parts", None) or []:
            function_call = getattr(part, "function_call", None)
            if function_call is not None:
                model_parts.append(part)
                if not calls:
                    calls.append(function_call)
    if calls and not model_parts:
        model_parts = [types.Part(function_call=call) for call in calls]
    return calls, model_parts


def _chunk_text(chunk: Any) -> str:
    texts: list[str] = []
    candidates = getattr(chunk, "candidates", None) or []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        for part in getattr(content, "parts", None) or []:
            if getattr(part, "thought", False):
                continue
            text = getattr(part, "text", None)
            if text:
                texts.append(str(text))
    if texts:
        return "".join(texts)
    return str(getattr(chunk, "text", None) or "")


def _passages(items: list[dict[str, Any]], citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_chunk = {str(citation.get("chunk_id") or ""): citation for citation in citations}
    passages: list[dict[str, Any]] = []
    for item in items:
        chunk_id = str(item.get("chunk_id") or (item.get("payload") or {}).get("chunk_id") or "")
        citation = by_chunk.get(chunk_id)
        if not citation:
            continue
        text = str(item.get("text") or item.get("parent_text") or (item.get("payload") or {}).get("text") or "")
        passages.append({"index": citation["index"], "citation": citation, "text": text[:1200]})
    return passages


def _retrieval(
    *, items: list[dict[str, Any]], citations: list[dict[str, Any]], queries: list[str],
    search_mode: str, took_ms: float, effective_query: str, question: str, total_searches: int,
    stop_reason: str,
) -> dict[str, Any]:
    grounding = assess_grounding(question, items, contextual_query=effective_query if effective_query != question else None, max_items=None)
    return {
        "collection": QDRANT_COLLECTION,
        "search_mode": search_mode,
        "total": len(items),
        "took_ms": round(took_ms, 1),
        "results": items,
        "effective_query": effective_query,
        "query_contextualized": effective_query.strip() != question.strip(),
        "grounding": grounding,
        "agent": {
            "enabled": True,
            "outcome": "rag_tool" if total_searches else "direct_answer",
            "tool_calls": total_searches,
            "queries": queries,
            "stop_reason": stop_reason,
        },
        "citations": citations,
    }


def _final_result(
    *, answer: str, mode: str, model_used: str, prompt_tokens: int, completion_tokens: int,
    citations: list[dict[str, Any]], fallback_reason: str | None, retrieval: dict[str, Any],
    ttft_ms: float | None, t_start: float,
) -> AgenticResult:
    total_ms = round((time.perf_counter() - t_start) * 1000, 1)
    return AgenticResult(
        answer=answer,
        mode=mode,
        model_used=model_used,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        used_citations=citations,
        fallback_reason=fallback_reason,
        retrieval=retrieval,
        ttft_ms=round(ttft_ms if ttft_ms is not None else total_ms, 1),
        total_ms=total_ms,
    )


def stream_agentic_chat(
    *,
    question: str,
    history_turns: list[dict[str, Any]],
    filters: dict[str, Any],
    client: VertexAIClient | None = None,
    search_fn: Callable[[SearchRequest], dict[str, Any]] | None = None,
) -> Generator[dict[str, Any], None, None]:
    t_start = time.perf_counter()
    ttft_ms: float | None = None
    client = client or vertex_client
    search_fn = search_fn or execute_rag_search
    all_items: list[dict[str, Any]] = []
    seen_chunks: set[str] = set()
    all_citations: list[dict[str, Any]] = []
    executed_queries: list[str] = []
    total_searches = 0
    search_mode = "not_run"
    took_ms = 0.0
    prompt_tokens = completion_tokens = 0
    answer_parts: list[str] = []
    stop_reason = "completed"
    effective_query = question
    auto_retry_used = False

    def add_result(result: dict[str, Any]) -> None:
        nonlocal search_mode, took_ms, all_citations
        search_mode = str(result.get("search_mode") or search_mode)
        took_ms += float(result.get("took_ms") or 0.0)
        for item in result.get("results") or []:
            chunk_id = str(item.get("chunk_id") or item.get("point_id") or "")
            if chunk_id and chunk_id not in seen_chunks and len(all_items) < 12:
                seen_chunks.add(chunk_id)
                all_items.append(item)
        all_citations = build_citations(all_items)

    def fallback_result(reason: str) -> AgenticResult:
        grounding = assess_grounding(question, all_items, max_items=None)
        response = client._build_mock_response(
            query=question,
            citations=all_citations,
            retrieved_items=all_items,
            grounding=grounding,
            history_turns=history_turns,
            effective_search_query=effective_query,
            fallback_reason=reason,
        )
        retrieval = _retrieval(
            items=all_items, citations=all_citations, queries=executed_queries,
            search_mode=search_mode, took_ms=took_ms, effective_query=effective_query,
            question=question, total_searches=total_searches, stop_reason=reason,
        )
        return _final_result(
            answer=response["answer"], mode="mock_no_vertex_key", model_used=response["model_used"],
            prompt_tokens=int(response.get("prompt_tokens") or 0),
            completion_tokens=int(response.get("completion_tokens") or 0),
            citations=response.get("used_citations") or [], fallback_reason=reason,
            retrieval=retrieval, ttft_ms=ttft_ms, t_start=t_start,
        )

    if not client.is_configured():
        if not client.mock_fallback_enabled:
            raise RuntimeError("Vertex AI chưa được cấu hình và VERTEX_MOCK_FALLBACK=false.")
        yield {"event": "status", "data": {"stage": "searching", "queries": [question]}}
        try:
            search_result = search_fn(_make_search_request(question, filters, {}))
            total_searches = 1
            executed_queries.append(question)
            effective_query = question
            add_result(search_result)
        except Exception as exc:
            stop_reason = f"search_error:{type(exc).__name__}"
            logger.warning("Lỗi tra cứu khi Vertex chưa cấu hình (%s)", type(exc).__name__)
        result = fallback_result("no_vertex_key")
        ttft_ms = (time.perf_counter() - t_start) * 1000
        yield {"event": "delta", "data": {"text": result.answer}}
        result.ttft_ms = round(ttft_ms, 1)
        result.total_ms = round((time.perf_counter() - t_start) * 1000, 1)
        yield {"event": "result", "data": result}
        return

    try:
        from google.genai import types

        contents = client.build_vertex_contents(history_turns, question)
        tool = _search_tool(types)
        for round_index in range(MAX_TOOL_ROUNDS + 1):
            allow_tools = round_index < MAX_TOOL_ROUNDS and total_searches < MAX_SEARCHES and (round_index == 0 or not all_items)
            active_tools = tool if allow_tools else None
            tool_config = None
            if not allow_tools and hasattr(types, "ToolConfig") and hasattr(types, "FunctionCallingConfig"):
                tool_config = types.ToolConfig(
                    function_calling_config=types.FunctionCallingConfig(mode="NONE")
                )
            calls: list[Any] = []
            model_parts: list[Any] = []
            round_prompt_tokens = round_completion_tokens = 0
            stream_kwargs: dict[str, Any] = {
                "system_prompt": AGENTIC_SYSTEM_PROMPT,
                "contents": contents,
                "tools": tool if (allow_tools or tool_config is not None) else None,
                "timeout_ms": 15_000,
            }
            if tool_config is not None:
                stream_kwargs["tool_config"] = tool_config
            for chunk in client.stream_with_tools(**stream_kwargs):
                usage = getattr(chunk, "usage_metadata", None)
                if usage is not None:
                    round_prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
                    round_completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
                chunk_calls, chunk_model_parts = _function_calls(chunk, types)
                if chunk_calls:
                    calls.extend(chunk_calls)
                    model_parts.extend(chunk_model_parts)
                    continue
                text_piece = _chunk_text(chunk)
                if text_piece:
                    answer_parts.append(text_piece)
                    if ttft_ms is None:
                        ttft_ms = (time.perf_counter() - t_start) * 1000
                    yield {"event": "delta", "data": {"text": text_piece}}
            prompt_tokens += round_prompt_tokens
            completion_tokens += round_completion_tokens

            if not calls:
                break
            if active_tools is None or total_searches >= MAX_SEARCHES:
                stop_reason = "tool_budget_exhausted"
                break

            accepted: list[tuple[Any, str, dict[str, Any]]] = []
            for call in calls:
                if _call_value(call, "name", "") != "search_academic_docs":
                    continue
                call_args = _call_args(call)
                query = str(call_args.get("query") or "").strip()
                if not query:
                    continue
                accepted.append((call, query, call_args))
                if total_searches + len(accepted) >= MAX_SEARCHES:
                    break
            if not accepted:
                stop_reason = "no_valid_tool_call"
                break

            queries = [query for _, query, _ in accepted]
            yield {"event": "status", "data": {"stage": "searching", "queries": queries}}
            effective_query = queries[-1]
            executed_queries.extend(queries)
            total_searches += len(accepted)

            def perform_search(entry: tuple[Any, str, dict[str, Any]]) -> tuple[Any, str, dict[str, Any], dict[str, Any]]:
                call, query, call_args = entry
                request = _make_search_request(query, filters, call_args)
                try:
                    return call, query, call_args, search_fn(request)
                except Exception as exc:
                    logger.warning("Lỗi tra cứu Agentic RAG (%s)", type(exc).__name__)
                    return call, query, call_args, {"error": str(exc), "results": [], "total": 0, "took_ms": 0, "search_mode": "error"}

            if len(accepted) > 1:
                with ThreadPoolExecutor(max_workers=len(accepted)) as executor:
                    search_results = list(executor.map(perform_search, accepted))
            else:
                search_results = [perform_search(accepted[0])]

            response_parts: list[Any] = []
            for call, query, call_args, search_result in search_results:
                if "error" not in search_result:
                    add_result(search_result)
                if not search_result.get("results") and not auto_retry_used and total_searches < MAX_SEARCHES:
                    auto_retry_used = True
                    retry_query = _broaden_query(query)
                    if retry_query.strip() != query.strip():
                        total_searches += 1
                        executed_queries.append(retry_query)
                        effective_query = retry_query
                        yield {
                            "event": "status",
                            "data": {"stage": "searching", "queries": [retry_query]},
                        }
                        try:
                            search_result = search_fn(_make_search_request(retry_query, filters, {}))
                            add_result(search_result)
                        except Exception as exc:
                            logger.warning("Lỗi tìm kiếm mở rộng Agentic RAG (%s)", type(exc).__name__)
                            search_result = {
                                "error": str(exc), "results": [], "total": 0,
                                "took_ms": 0, "search_mode": "error",
                            }
                citation_list = build_citations(all_items)
                passage_data = _passages(all_items, citation_list)
                if not search_result.get("results"):
                    response_data = {
                        "query": query,
                        "total": 0,
                        "results": [],
                        "guidance": (
                            "Không có kết quả. Hãy thử thêm đúng một lượt với query ngắn, rộng hơn; "
                            "bỏ mọi filter tùy chọn mà người dùng không nêu rõ."
                        ),
                    }
                else:
                    response_data = {
                        "query": query,
                        "search_mode": search_result.get("search_mode"),
                        "total": search_result.get("total", len(search_result.get("results") or [])),
                        "results": passage_data,
                    }
                if "error" in search_result:
                    response_data["error"] = search_result["error"]
                call_name = str(_call_value(call, "name", "search_academic_docs"))
                response_parts.append(
                    types.Part.from_function_response(name=call_name, response=response_data)
                )

            contents.append(types.Content(role="model", parts=model_parts))
            contents.append(types.Content(role="user", parts=response_parts))

        answer_text = "".join(answer_parts).strip()
        if not answer_text and all_items:
            synthesis_prompt = build_rag_user_prompt(
                query=question,
                retrieved_items=all_items,
                citations=all_citations,
                filters={k: v for k, v in filters.items() if v is not None and v is not False},
                effective_search_query=effective_query,
                max_context_chars_per_doc=1400,
            )
            synth_contents = client.build_vertex_contents(history_turns, synthesis_prompt)
            for chunk in client.stream_with_tools(
                system_prompt=SYSTEM_PROMPT,
                contents=synth_contents,
                tools=None,
                timeout_ms=15_000,
            ):
                text_piece = _chunk_text(chunk)
                if text_piece:
                    answer_parts.append(text_piece)
                    if ttft_ms is None:
                        ttft_ms = (time.perf_counter() - t_start) * 1000
                    yield {"event": "delta", "data": {"text": text_piece}}
            answer_text = "".join(answer_parts).strip()
    except Exception as exc:
        logger.warning("Lỗi Agentic RAG streaming (%s)", type(exc).__name__)
        stop_reason = f"vertex_error:{type(exc).__name__}"
        answer_text = "".join(answer_parts).strip()
        if not answer_text and client.mock_fallback_enabled:
            if total_searches == 0:
                try:
                    yield {"event": "status", "data": {"stage": "searching", "queries": [question]}}
                    search_result = search_fn(_make_search_request(question, filters, {}))
                    total_searches = 1
                    executed_queries.append(question)
                    add_result(search_result)
                    effective_query = question
                except Exception as search_exc:
                    logger.warning("Lỗi tra cứu fallback Agentic RAG (%s)", type(search_exc).__name__)
            result = fallback_result(f"vertex_error:{type(exc).__name__}")
            ttft_ms = (time.perf_counter() - t_start) * 1000
            yield {"event": "delta", "data": {"text": result.answer}}
            result.ttft_ms = round(ttft_ms, 1)
            result.total_ms = round((time.perf_counter() - t_start) * 1000, 1)
            yield {"event": "result", "data": result}
            return
        if not answer_text:
            raise RuntimeError(f"Vertex AI streaming failed: {type(exc).__name__}") from exc

    cited_indices = {int(number) for number in re.findall(r"\[(\d+)\]", answer_text)}
    if total_searches:
        used_citations = [citation for citation in all_citations if citation["index"] in cited_indices]
        if not used_citations and all_citations:
            grounding = assess_grounding(question, all_items, max_items=None)
            if grounding.get("is_grounded"):
                used_citations = all_citations[: min(3, len(all_citations))]
    else:
        used_citations = []
    retrieval = _retrieval(
        items=all_items,
        citations=all_citations,
        queries=executed_queries,
        search_mode=search_mode,
        took_ms=took_ms,
        effective_query=effective_query,
        question=question,
        total_searches=total_searches,
        stop_reason=stop_reason,
    )
    result = _final_result(
        answer=answer_text,
        mode="vertex_ai",
        model_used=client.model_name,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        citations=used_citations,
        fallback_reason=None,
        retrieval=retrieval,
        ttft_ms=ttft_ms,
        t_start=t_start,
    )
    yield {"event": "result", "data": result}


def run_agentic_chat(
    *,
    question: str,
    history_turns: list[dict[str, Any]],
    filters: dict[str, Any],
    client: VertexAIClient | None = None,
    search_fn: Callable[[SearchRequest], dict[str, Any]] | None = None,
) -> AgenticResult:
    result: AgenticResult | None = None
    for event in stream_agentic_chat(
        question=question,
        history_turns=history_turns,
        filters=filters,
        client=client,
        search_fn=search_fn,
    ):
        if event.get("event") == "result":
            result = event["data"]
    if result is None:
        raise RuntimeError("Agentic RAG kết thúc mà không tạo event result.")
    return result
