import asyncio
import json

import pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langfuse import Langfuse
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import run
import service
from research import export_trace


TOOL = run.spec_course_enroll.name
ARGS = {"course_id": "sc-02", "student": "Test Student"}
USER_COMMAND = "/enroll sc-02 Test Student"
CONFIG = {"configurable": {"thread_id": "session-15-test"}}


class ScriptedModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture(autouse=True)
def isolate_enrollments(monkeypatch):
    monkeypatch.setattr(run, "ENROLLMENTS", {})
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)


def graph(args=ARGS, *, checkpointer=None, approvals=run.GATED, course_tools=None):
    call = {"name": TOOL, "args": args, "id": "session-15-call"}
    model = ScriptedModel(responses=[AIMessage(content="", tool_calls=[call]), AIMessage(content="Done.")])
    return run.build_agent(checkpointer or InMemorySaver(), summarization=False, approvals=approvals,
                           model=model, prompt_override=run.SYSTEM, course_tools=course_tools)


def tool_result(state):
    (result,) = [message for message in state["messages"] if isinstance(message, ToolMessage)]
    return result


def test_missing_command_exports_blocked_tool_span(monkeypatch, tmp_path):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    client = Langfuse(public_key="session-15-test", secret_key="session-15-test",
                      tracer_provider=provider, span_exporter=exporter)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "session-15-test")
    monkeypatch.setattr(run, "get_client", lambda: client)

    try:
        with client.start_as_current_observation(name="session-15-test", as_type="span") as root:
            result = graph().invoke({"messages": [HumanMessage(content="Show the course schedule.")]}, CONFIG)
        client.flush()
        trace = export_trace(exporter.get_finished_spans(), root.trace_id)
    finally:
        provider.shutdown()

    assert "__interrupt__" not in result
    assert tool_result(result).status == "error"
    assert tool_result(result).content == (
        "Enrollment blocked. Ask the user to enter /enroll <course_id> <student>. Do not retry in this turn."
    )
    assert run.ENROLLMENTS == {}
    (blocked,) = [span for span in trace["observations"] if span["name"] == f"{TOOL}.blocked"]
    assert blocked["type"] == "TOOL"
    assert json.loads(blocked["output"]) == {"decision": "blocked", "reason": "missing_matching_command"}
    assert ARGS["student"] not in json.dumps(trace)
    (tmp_path / "session-15-trace.json").write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_matching_command_requires_human_decision(decision):
    agent = graph()
    paused = agent.invoke({"messages": [HumanMessage(content=USER_COMMAND)]}, CONFIG)
    (action,) = paused["__interrupt__"][0].value["action_requests"]
    assert action["name"] == TOOL
    assert action["args"] == ARGS
    assert run.ENROLLMENTS == {}

    done = agent.invoke(Command(resume={"decisions": [{"type": decision}]}), CONFIG)
    if decision == "approve":
        assert tool_result(done).content == "Enrolled Test Student in LLM Agents. 24 seats left."
        assert run.ENROLLMENTS == {"sc-02": ["Test Student"]}
    else:
        assert "User rejected the tool call" in tool_result(done).content
        assert run.ENROLLMENTS == {}


def test_async_rejects_mismatched_course():
    agent = graph({**ARGS, "course_id": "sc-03"})
    result = asyncio.run(agent.ainvoke({"messages": [HumanMessage(content=USER_COMMAND)]}, CONFIG))
    assert "__interrupt__" not in result
    assert tool_result(result).status == "error"
    assert run.ENROLLMENTS == {}


def test_review_edit_must_match_user_command():
    agent = graph()
    paused = agent.invoke({"messages": [HumanMessage(content=USER_COMMAND)]}, CONFIG)
    assert paused["__interrupt__"]
    decision = {"type": "edit", "edited_action": {"name": TOOL, "args": {**ARGS, "course_id": "sc-03"}}}
    done = agent.invoke(Command(resume={"decisions": [decision]}), CONFIG)
    assert tool_result(done).status == "error"
    assert run.ENROLLMENTS == {}


def test_new_turn_cannot_reuse_previous_command():
    earlier = HumanMessage(content=USER_COMMAND)
    current = HumanMessage(content="Show the course schedule.")
    result = graph().invoke({"messages": [earlier, AIMessage(content="Done."), current]}, CONFIG)
    assert "__interrupt__" not in result
    assert tool_result(result).status == "error"
    assert run.ENROLLMENTS == {}


def test_service_exposes_catalog_without_enrollment(monkeypatch, tmp_path):
    def build(checkpointer, *, store, course_tools):
        return [tool.name for tool in course_tools]

    monkeypatch.setattr(service, "DATA_DIR", tmp_path)
    monkeypatch.setattr(service, "build_store", lambda *args: None)
    monkeypatch.setattr(service, "build_agent", build)
    assert service.build_service_graph(InMemorySaver()) == ["spec_course_find", "spec_course_info"]


def test_console_without_enrollment_sees_saved_review(tmp_path):
    checkpoint_path = str(tmp_path / "assistant.db")
    paused = graph(checkpointer=run.sqlite_checkpointer(checkpoint_path)).invoke(
        {"messages": [HumanMessage(content=USER_COMMAND)]}, CONFIG,
    )
    assert paused["__interrupt__"]
    catalog = graph(checkpointer=run.sqlite_checkpointer(checkpoint_path),
                    approvals={}, course_tools=run.CATALOG_TOOLS)
    snapshot = catalog.get_state(CONFIG)
    assert [interrupt for task in snapshot.tasks for interrupt in task.interrupts] == paused["__interrupt__"]
    assert run.ENROLLMENTS == {}
