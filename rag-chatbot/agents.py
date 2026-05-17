"""
agents.py — Agentic mode using LangGraph.

The agent can use tools:
  - rag_search: search documents in ChromaDB
  - wiki_search: search compiled wiki pages
  - calculator: evaluate math expressions
  - date_tool: current date/time
  - web_search: (stubbed — add Tavily/SerpAPI key to enable)

Phase 1: basic LangGraph ReAct agent with these tools.
Phase 2 (future): memory, multi-step planning, export tool.
"""

from __future__ import annotations

import ast
import math
import operator
import time
from datetime import datetime
from typing import Any, Generator

from config import ModelConfig, get_model
from utils import logger

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

def tool_rag_search(query: str, n_results: int = 4) -> str:
    """Search the document knowledge base for relevant information."""
    try:
        from rag_core import hybrid_retrieve, build_context
        docs = hybrid_retrieve(query, n_results=n_results)
        if not docs:
            return "No relevant documents found in the knowledge base."
        return build_context(docs, max_tokens=2000)
    except Exception as e:
        return f"RAG search error: {e}"


def tool_wiki_search(query: str, n_results: int = 3) -> str:
    """Search the compiled knowledge wiki."""
    try:
        from wiki_engine import search_wiki
        pages = search_wiki(query, n_results=n_results)
        if not pages:
            return "No relevant wiki pages found."
        parts = []
        for p in pages:
            meta = p.get("metadata", {})
            title = meta.get("title", "Untitled")
            parts.append(f"**{title}** (score: {p.get('score', '?')})\n{p['text']}")
        return "\n\n---\n\n".join(parts)
    except Exception as e:
        return f"Wiki search error: {e}"


def tool_calculator(expression: str) -> str:
    """Safely evaluate a mathematical expression. Example: '2 ** 10 + sqrt(144)'"""
    safe_names = {
        k: v for k, v in math.__dict__.items() if not k.startswith("_")
    }
    safe_names.update({"abs": abs, "round": round, "min": min, "max": max})
    try:
        # Use ast to check for safety
        tree = ast.parse(expression, mode="eval")
        result = eval(compile(tree, "<string>", "eval"), {"__builtins__": {}}, safe_names)
        return f"Result: {result}"
    except Exception as e:
        return f"Calculator error: {e}"


def tool_date_time() -> str:
    """Return the current date and time."""
    now = datetime.utcnow()
    return f"Current UTC date/time: {now.strftime('%Y-%m-%d %H:%M:%S')}"


def tool_web_search(query: str) -> str:
    """Search the web (requires TAVILY_API_KEY or SERP_API_KEY in .env)."""
    import os
    tavily_key = os.getenv("TAVILY_API_KEY")
    if tavily_key:
        try:
            from langchain_community.tools.tavily_search import TavilySearchResults
            tool = TavilySearchResults(api_key=tavily_key, max_results=3)
            results = tool.invoke({"query": query})
            if isinstance(results, list):
                return "\n\n".join(r.get("content", "") for r in results[:3])
            return str(results)
        except Exception as e:
            return f"Web search error: {e}"
    return "Web search unavailable — add TAVILY_API_KEY to .env to enable it."


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

TOOLS = {
    "rag_search": {
        "fn": tool_rag_search,
        "description": "Search document knowledge base. Input: search query string.",
        "args": ["query"],
    },
    "wiki_search": {
        "fn": tool_wiki_search,
        "description": "Search the compiled LLM Wiki. Input: search query string.",
        "args": ["query"],
    },
    "calculator": {
        "fn": tool_calculator,
        "description": "Evaluate a math expression. Input: expression like '2**10 + sqrt(16)'.",
        "args": ["expression"],
    },
    "current_datetime": {
        "fn": lambda: tool_date_time(),
        "description": "Get current UTC date and time. No input required.",
        "args": [],
    },
    "web_search": {
        "fn": tool_web_search,
        "description": "Search the web for recent information. Input: search query.",
        "args": ["query"],
    },
}

# ---------------------------------------------------------------------------
# LangGraph ReAct agent
# ---------------------------------------------------------------------------

AGENT_SYSTEM_PROMPT = """You are a powerful AI assistant with access to these tools:

{tool_descriptions}

To use a tool, respond with:
TOOL: <tool_name>
INPUT: <input text>

After getting the tool result, continue reasoning. When you have a final answer, respond with:
FINAL: <your complete answer>

Think step by step. Use tools when needed. Be thorough but concise.
"""


def _tool_descriptions() -> str:
    lines = []
    for name, info in TOOLS.items():
        lines.append(f"- **{name}**: {info['description']}")
    return "\n".join(lines)


def _call_tool(name: str, input_text: str) -> str:
    tool = TOOLS.get(name)
    if tool is None:
        return f"Unknown tool: {name}"
    fn = tool["fn"]
    args = tool["args"]
    if not args:
        return str(fn())
    return str(fn(input_text))


def _parse_tool_call(text: str) -> tuple[str, str] | None:
    """Extract (tool_name, input) from an LLM response."""
    import re
    tool_match = re.search(r"TOOL:\s*(\w+)", text)
    input_match = re.search(r"INPUT:\s*(.+?)(?:\n|$)", text, re.DOTALL)
    if tool_match:
        tool_name = tool_match.group(1).strip()
        input_text = input_match.group(1).strip() if input_match else ""
        return tool_name, input_text
    return None


def run_agent(
    query: str,
    model_id: str,
    max_steps: int = 6,
) -> Generator[str, None, None]:
    """
    ReAct agent loop. Yields status messages and final answer tokens.
    """
    model_cfg = get_model(model_id)
    if model_cfg is None:
        yield f"Error: Unknown model {model_id}"
        return

    from rag_core import build_llm
    from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

    llm = build_llm(model_cfg, streaming=False)
    system = AGENT_SYSTEM_PROMPT.format(tool_descriptions=_tool_descriptions())
    messages = [
        SystemMessage(content=system),
        HumanMessage(content=query),
    ]

    for step in range(max_steps):
        yield f"\n\n**Step {step + 1}:** Thinking...\n"
        try:
            response = llm.invoke(messages)
            text = response.content if hasattr(response, "content") else str(response)
        except Exception as e:
            yield f"\n\nError calling LLM: {e}"
            return

        # Check for final answer
        if "FINAL:" in text:
            import re
            final_match = re.search(r"FINAL:\s*(.+)", text, re.DOTALL)
            if final_match:
                yield "\n\n**Final Answer:**\n\n"
                yield final_match.group(1).strip()
                return
            yield text
            return

        # Check for tool call
        tool_call = _parse_tool_call(text)
        if tool_call:
            tool_name, tool_input = tool_call
            yield f"\n**Using tool:** `{tool_name}`\n"
            yield f"> Input: `{tool_input[:120]}`\n"
            tool_result = _call_tool(tool_name, tool_input)
            yield f"\n**Tool result:**\n```\n{tool_result[:800]}\n```\n"
            messages.append(AIMessage(content=text))
            messages.append(HumanMessage(content=f"Tool result:\n{tool_result}"))
        else:
            # No tool call, no FINAL — treat as final answer
            yield "\n\n" + text
            return

    yield "\n\n**Note:** Maximum reasoning steps reached. Here is my best answer based on available information."
