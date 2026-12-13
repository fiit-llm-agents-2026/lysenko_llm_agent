import asyncio
import json
import os
import sys
from pathlib import Path

from langchain_core.messages import ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from mcp_courses import DESCRIPTION
from research import export_trace
from run import build_agent, chat_model


ROOT = Path(__file__).resolve().parent
COURSE_TOOL = "spec_course_find"
CONTEXT7_TOOL = "resolve-library-id"
DISCOVERY_URL = "https://registry.modelcontextprotocol.io/?q=io.github.upstash%2Fcontext7"
PROMPTS = {
    COURSE_TOOL: "Use spec_course_find with query 'friday'. Report the matching course IDs and titles.",
    CONTEXT7_TOOL: "Use resolve-library-id for LangChain with query 'Python agent API'. "
                   "Report the Context7 library ID for the Python documentation.",
}


async def discover_tools():
    command = {"transport": "stdio", "command": sys.executable}
    server = str(ROOT / "mcp_courses.py")
    client = MultiServerMCPClient({
        "catalog": {**command, "args": [server]},
        "reworded": {**command, "args": [server, "--reworded"]},
        "context7": {"transport": "http", "url": "https://mcp.context7.com/mcp"},
    })
    catalog, reworded, external = await asyncio.gather(
        client.get_tools(server_name="catalog"),
        client.get_tools(server_name="reworded"),
        client.get_tools(server_name="context7"),
    )
    (course,) = catalog
    (changed,) = reworded
    if course.name != COURSE_TOOL or course.description != DESCRIPTION:
        raise RuntimeError("The catalog tool does not match the reviewed description")
    if changed.name != course.name or changed.description == course.description:
        raise RuntimeError("The reworded description was not visible during discovery")
    context7 = next(tool for tool in external if tool.name == CONTEXT7_TOOL)
    return course, context7, changed.description


async def invoke_tools(tools, handler):
    model = chat_model()
    transcript = {}
    for tool in tools:
        agent = build_agent(
            summarization=False, model=model, course_tools=[tool],
            prompt_override="Follow the user's read-only request and report results from the available tool.",
        )
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": PROMPTS[tool.name]}]},
            config={"callbacks": [handler], "recursion_limit": 8},
        )
        calls = [
            {"args": call["args"], "id": call["id"]}
            for message in result["messages"] for call in getattr(message, "tool_calls", [])
            if call["name"] == tool.name
        ]
        replies = {
            message.tool_call_id: message.content for message in result["messages"]
            if isinstance(message, ToolMessage) and message.status == "success"
        }
        expected = "sc-02: LLM Agents" if tool.name == COURSE_TOOL else "/websites/langchain_oss_python_langchain"
        if not any(expected in str(replies.get(call["id"])) for call in calls):
            raise RuntimeError(f"No successful MCP result for {tool.name}")
        transcript[tool.name] = {
            "prompt": PROMPTS[tool.name],
            "calls": [{"args": call["args"], "result": replies.get(call["id"])} for call in calls],
            "answer": result["messages"][-1].text,
        }
    return transcript


async def main():
    course, context7, changed_description = await discover_tools()
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    client = Langfuse(tracer_provider=provider)
    handler = CallbackHandler(public_key=os.environ["LANGFUSE_PUBLIC_KEY"])
    with client.start_as_current_observation(name="session-14-mcp", as_type="span") as root:
        transcript = await invoke_tools((course, context7), handler)
    client.flush()
    trace = export_trace(exporter.get_finished_spans(), root.trace_id)
    traced_tools = {item["name"] for item in trace["observations"] if item["type"] == "TOOL"}
    if not {COURSE_TOOL, CONTEXT7_TOOL} <= traced_tools:
        raise RuntimeError(f"Missing MCP spans in Langfuse: {traced_tools}")

    trace_path = ROOT / "runs" / f"session-14-trace-{root.trace_id}.json"
    with trace_path.open("x", encoding="utf-8") as file:
        json.dump(trace, file, indent=2, ensure_ascii=False)
        file.write("\n")

    record = {
        "registry": DISCOVERY_URL,
        "discovery": {"name": course.name, "description": course.description, "schema": course.args_schema},
        "reworded_description": changed_description,
        "transcript": transcript,
        "trace_id": root.trace_id,
        "trace_file": trace_path.relative_to(ROOT).as_posix(),
    }
    print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
