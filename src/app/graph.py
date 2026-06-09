from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END

from app.config import Settings
from app.state import ShoppingState
from app.data_access import ShoppingDataStore, build_data_tools
from app.prompts import SUPERVISOR_PROMPT, POLICY_WORKER_PROMPT, DATA_WORKER_PROMPT, RESPONSE_WORKER_PROMPT
from rag.embeddings import SentenceTransformerEmbeddings
from rag.vector_store import ChromaPolicyStore
from provider import get_chat_model


class ShoppingAssistant:
    """Hoàn thiện LangGraph orchestration."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings.load()

        self.chat_model = get_chat_model(self.settings)

        data_path = Path("data/order_customer_mock_data.json")
        self.store = ShoppingDataStore(data_path)
        self.tools = build_data_tools(self.store)

        embed_model = SentenceTransformerEmbeddings("sentence-transformers/all-MiniLM-L6-v2")
        self.policy_store = ChromaPolicyStore(
            persist_directory=Path("chroma_db"),
            embedding_model=embed_model
        )

        self.graph = build_graph(self.chat_model, self.tools, self.policy_store)

    def ask(
        self,
        question: str,
        trace_file: Path | None = None,
        rebuild_index: bool = False,
    ) -> dict[str, Any]:
        if rebuild_index:
            self.policy_store.rebuild(Path("data/policy_mock_vi.md"))
        else:
            self.policy_store.ensure_index(Path("data/policy_mock_vi.md"))

        state = {
            "question": question,
            "route": {},
            "policy_result": {},
            "data_result": {},
            "final_answer": "",
            "trace": []
        }

        result = self.graph.invoke(state)

        payload = {
            "route": result.get("route"),
            "policy_result": result.get("policy_result"),
            "data_result": result.get("data_result"),
            "final_answer": result.get("final_answer"),
            "trace": result.get("trace")
        }

        if trace_file:
            trace_file.parent.mkdir(parents=True, exist_ok=True)
            with open(trace_file, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)

        return payload

    def run_batch(
        self,
        test_file: Path,
        output_dir: Path,
        rebuild_index: bool = False,
    ) -> dict[str, Any]:
        if rebuild_index:
            self.policy_store.rebuild(Path("data/policy_mock_vi.md"))
        else:
            self.policy_store.ensure_index(Path("data/policy_mock_vi.md"))

        with open(test_file, "r", encoding="utf-8") as f:
            tests = json.load(f)

        output_dir.mkdir(parents=True, exist_ok=True)
        summary = []

        for idx, t in enumerate(tests):
            q = t.get("question", "")
            trace_path = output_dir / f"trace_{idx}.json"
            
            print(f"Running test {idx}: {q}")
            res = self.ask(question=q, trace_file=trace_path, rebuild_index=False)
            
            summary.append({
                "question": q,
                "expected": t.get("expected_route", {}),
                "actual_route": res.get("route"),
                "final_answer": res.get("final_answer"),
                "trace_file": str(trace_path)
            })

        sum_path = output_dir / "summary.json"
        with open(sum_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        return {"total": len(tests), "summary_file": str(sum_path)}


def build_graph(chat_model, data_tools, policy_store) -> Any:
    def supervisor(state: ShoppingState):
        return supervisor_node(state, chat_model)

    def policy_worker(state: ShoppingState):
        return worker_1_policy_node(state, chat_model, policy_store)

    def data_worker(state: ShoppingState):
        return worker_2_data_node(state, chat_model, data_tools)

    def response_worker(state: ShoppingState):
        return worker_3_response_node(state, chat_model)

    def route_after_supervisor(state: ShoppingState) -> list[str]:
        route = state.get("route", {})
        if route.get("status") == "clarification_needed":
            return ["worker_3_response"]

        next_nodes = []
        if route.get("needs_policy"):
            next_nodes.append("worker_1_policy")
        if route.get("needs_data"):
            next_nodes.append("worker_2_data")

        if not next_nodes:
            next_nodes.append("worker_3_response")

        return next_nodes

    workflow = StateGraph(ShoppingState)
    workflow.add_node("supervisor", supervisor)
    workflow.add_node("worker_1_policy", policy_worker)
    workflow.add_node("worker_2_data", data_worker)
    workflow.add_node("worker_3_response", response_worker)

    workflow.add_edge(START, "supervisor")
    
    workflow.add_conditional_edges(
        "supervisor",
        route_after_supervisor,
        ["worker_1_policy", "worker_2_data", "worker_3_response"]
    )

    workflow.add_edge("worker_1_policy", "worker_3_response")
    workflow.add_edge("worker_2_data", "worker_3_response")
    workflow.add_edge("worker_3_response", END)

    return workflow.compile()


def supervisor_node(state: ShoppingState, chat_model) -> ShoppingState:
    messages = [
        SystemMessage(content=SUPERVISOR_PROMPT),
        HumanMessage(content=state["question"])
    ]
    try:
        response = chat_model.invoke(messages)
        content = response.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        route = json.loads(content)
    except Exception as e:
        route = {"status": "ok", "needs_policy": True, "needs_data": True, "clarification_question": None}

    return {"route": route, "trace": [{"node": "supervisor", "output": route}]}


def worker_1_policy_node(state: ShoppingState, chat_model, policy_store) -> ShoppingState:
    question = state["question"]
    hits = policy_store.search(question, top_k=3)

    context = ""
    for h in hits:
        context += f"Citation: {h['citation']}\n{h['content']}\n\n"

    prompt = f"{POLICY_WORKER_PROMPT}\n\nUser Question: {question}\n\nRetrieved Policy:\n{context}"

    try:
        response = chat_model.invoke([HumanMessage(content=prompt)])
        content = response.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        res = json.loads(content)
    except Exception as e:
        res = {"status": "error", "summary": str(e), "facts": [], "citations": []}

    trace_data = {
        "node": "worker_1_policy",
        "search_hits": hits,
        "output": res
    }
    return {"policy_result": res, "trace": [trace_data]}


def worker_2_data_node(state: ShoppingState, chat_model, data_tools) -> ShoppingState:
    llm_with_tools = chat_model.bind_tools(data_tools)
    
    messages = [
        SystemMessage(content=DATA_WORKER_PROMPT),
        HumanMessage(content=state["question"])
    ]
    
    MAX_ITER = 3
    tool_by_name = {t.name: t for t in data_tools}
    trace_calls = []

    for _ in range(MAX_ITER):
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if not response.tool_calls:
            break

        for tool_call in response.tool_calls:
            name = tool_call["name"]
            args = tool_call["args"]
            trace_calls.append({"tool": name, "args": args})

            tool = tool_by_name.get(name)
            if tool:
                result = tool.invoke(args)
                messages.append(
                    {"role": "tool", "name": name, "tool_call_id": tool_call["id"], "content": str(result)}
                )
            else:
                messages.append(
                    {"role": "tool", "name": name, "tool_call_id": tool_call["id"], "content": "Tool not found"}
                )

    messages.append(HumanMessage(content="Please provide your final JSON output based on the tool results."))
    try:
        final_response = chat_model.invoke(messages)
        content = final_response.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        res = json.loads(content)
    except Exception as e:
        res = {"status": "error", "summary": str(e)}

    trace_data = {
        "node": "worker_2_data",
        "tool_calls": trace_calls,
        "output": res
    }
    return {"data_result": res, "trace": [trace_data]}


def worker_3_response_node(state: ShoppingState, chat_model) -> ShoppingState:
    context = f"Question: {state['question']}\n\n"
    context += f"Supervisor Route: {json.dumps(state.get('route', {}), ensure_ascii=False)}\n\n"
    context += f"Policy Result: {json.dumps(state.get('policy_result', {}), ensure_ascii=False)}\n\n"
    context += f"Data Result: {json.dumps(state.get('data_result', {}), ensure_ascii=False)}\n\n"

    messages = [
        SystemMessage(content=RESPONSE_WORKER_PROMPT),
        HumanMessage(content=context)
    ]

    response = chat_model.invoke(messages)
    ans = response.content.strip()

    trace_data = {
        "node": "worker_3_response",
        "output": ans
    }
    return {"final_answer": ans, "trace": [trace_data]}
