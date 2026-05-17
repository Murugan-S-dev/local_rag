"""
agents.py — ReAct agent with tools (LangGraph-style manual loop).

Tools available:
  - rag_search      Search the document knowledge base
  - wiki_search     Search compiled LLM wiki
  - calculator      Safe math evaluation
  - current_time    Current UTC date/time
  - web_search      Web search via Tavily (requires TAVILY_API_KEY)
  - export_chat     Export current chat to markdown (returns download path)
  - summarize_docs  Summarize all indexed documents
"""

from __future__ import annotations

import ast
import math
import os
import re
import time
from datetime import datetime
from typing import Generator

from config import get_model
from utils import logger

# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def _rag_search(query: str, n: int = 5) -> str:
    try:
        from document_processor import hybrid_retrieve
        from rag_core import build_context
        docs = hybrid_retrieve(query, n_results=n)
        if not docs:
            return "No relevant documents found. Upload documents on the Documents page first."
        return build_context(docs, max_chars=3000)
    except Exception as e:
        return f"RAG search error: {e}"


def _wiki_search(query: str) -> str:
    try:
        from wiki_engine import search_wiki
        pages = search_wiki(query, n_results=4)
        if not pages:
            return "No wiki pages found. Process documents with wiki compilation enabled."
        return "\n\n---\n\n".join(
            f"**{p['metadata'].get('title', 'Untitled')}** (score: {p.get('score', '?')})\n{p['text']}"
            for p in pages
        )
    except Exception as e:
        return f"Wiki search error: {e}"


def _calculator(expr: str) -> str:
    safe = {k: v for k, v in math.__dict__.items() if not k.startswith("_")}
    safe.update({"abs": abs, "round": round, "min": min, "max": max, "sum": sum})
    try:
        tree = ast.parse(expr.strip(), mode="eval")
        result = eval(compile(tree, "<string>", "eval"), {"__builtins__": {}}, safe)
        return f"Result: {result}"
    except Exception as e:
        return f"Calculator error: {e}"


def _current_time() -> str:
    return f"Current UTC: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}"


def _web_search(query: str) -> str:
    key = os.getenv("TAVILY_API_KEY", "")
    if not key:
        return "Web search unavailable — add TAVILY_API_KEY in Settings → Web Search."
    try:
        from langchain_community.tools.tavily_search import TavilySearchResults
        tool = TavilySearchResults(api_key=key, max_results=3)
        results = tool.invoke({"query": query})
        if isinstance(results, list):
            return "\n\n".join(
                f"**{r.get('title', '')}**\n{r.get('content', '')[:500]}"
                for r in results[:3]
            )
        return str(results)
    except Exception as e:
        return f"Web search error: {e}"


def _summarize_docs() -> str:
    try:
        from document_processor import list_documents, collection_stats
        docs = list_documents()
        stats = collection_stats()
        if not docs:
            return "No documents indexed yet."
        lines = [f"**Indexed Documents** ({stats.get('total_chunks', 0)} total chunks)\n"]
        for d in docs:
            lines.append(f"- `{d['filename']}` — {d.get('chunk_count', '?')} chunks, ingested {d.get('ingested_at', '')[:10]}")
        return "\n".join(lines)
    except Exception as e:
        return f"Summarize docs error: {e}"


TOOLS: dict[str, dict] = {
    "rag_search": {
        "fn": _rag_search,
        "desc": "Search the document knowledge base. Input: plain text query.",
        "args": ["query"],
    },
    "wiki_search": {
        "fn": _wiki_search,
        "desc": "Search the compiled LLM Knowledge Wiki. Input: plain text query.",
        "args": ["query"],
    },
    "calculator": {
        "fn": _calculator,
        "desc": "Evaluate a math expression safely. Input: e.g. '2**10 + sqrt(144)'",
        "args": ["expr"],
    },
    "current_time": {
        "fn": lambda: _current_time(),
        "desc": "Get the current UTC date and time. No input needed.",
        "args": [],
    },
    "web_search": {
        "fn": _web_search,
        "desc": "Search the web for recent information. Input: search query.",
        "args": ["query"],
    },
    "list_documents": {
        "fn": lambda: _summarize_docs(),
        "desc": "List all indexed documents and their chunk counts. No input needed.",
        "args": [],
    },
}

AGENT_SYSTEM = """You are a powerful AI research assistant with access to tools.

Available tools:
{tool_list}

Reasoning protocol:
- Think step by step.
- Use TOOL: <name> INPUT: <input> to call a tool.
- After the tool result, continue reasoning.
- When you have a complete answer, respond with FINAL: <your answer>.

Rules:
- Always use rag_search before answering factual questions about documents.
- Use calculator for any math — never estimate arithmetic in your head.
- Be thorough but concise in your final answer.
- Format the final answer clearly with markdown.
"""


def _tool_list_str() -> str:
    return "\n".join(f"  - **{name}**: {info['desc']}" for name, info in TOOLS.items())


def _call_tool(name: str, inp: str) -> str:
    tool = TOOLS.get(name)
    if not tool:
        return f"Unknown tool: `{name}`. Available: {', '.join(TOOLS)}"
    try:
        if not tool["args"]:
            return str(tool["fn"]())
        return str(tool["fn"](inp))
    except Exception as e:
        return f"Tool error ({name}): {e}"


def _parse_action(text: str) -> tuple[str, str] | None:
    tm = re.search(r"TOOL:\s*(\w+)", text)
    im = re.search(r"INPUT:\s*(.+?)(?:\n(?:TOOL:|FINAL:)|$)", text, re.DOTALL)
    if tm:
        return tm.group(1).strip(), (im.group(1).strip() if im else "")
    return None


def run_agent(query: str, model_id: str, max_steps: int = 8) -> Generator[str, None, None]:
    """Generator — yields formatted markdown chunks for streaming display."""
    model_cfg = get_model(model_id)
    if not model_cfg:
        yield f"**Error:** Unknown model `{model_id}`"
        return

    try:
        from rag_core import build_llm
        from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
        llm = build_llm(model_cfg, streaming=False)
    except Exception as e:
        yield f"**Error initializing model:** {e}"
        return

    system = AGENT_SYSTEM.format(tool_list=_tool_list_str())
    messages = [SystemMessage(content=system), HumanMessage(content=query)]

    yield f"**Agent Mode** — {model_cfg.label}\n\n"

    for step in range(1, max_steps + 1):
        yield f"**Step {step}:** Reasoning…\n"
        try:
            resp = llm.invoke(messages)
            text = resp.content if hasattr(resp, "content") else str(resp)
        except Exception as e:
            yield f"\n**LLM error:** {e}"
            return

        # Check FINAL
        if "FINAL:" in text:
            fm = re.search(r"FINAL:\s*(.+)", text, re.DOTALL)
            final = fm.group(1).strip() if fm else text
            yield f"\n---\n\n### Answer\n\n{final}"
            return

        # Check tool call
        action = _parse_action(text)
        if action:
            tool_name, tool_input = action
            yield f"\n🔧 **Tool:** `{tool_name}`"
            if tool_input:
                yield f"\n> Input: `{tool_input[:100]}`"
            tool_result = _call_tool(tool_name, tool_input)
            yield f"\n\n<details><summary>Tool result</summary>\n\n```\n{tool_result[:1000]}\n```\n</details>\n"
            messages.append(AIMessage(content=text))
            messages.append(HumanMessage(content=f"Tool `{tool_name}` returned:\n{tool_result}"))
        else:
            # No tool call, no FINAL — treat as final answer
            yield f"\n---\n\n### Answer\n\n{text}"
            return

    yield "\n\n*Note: Max reasoning steps reached. This is the best answer based on available steps.*"
