import json
import re
from pathlib import Path
from typing import Literal

from deepagents import create_deep_agent
from langchain_core.messages import ToolMessage
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic import BaseModel

from research import export_trace
from run import chat_model


QUESTION = (
    "How should the university special-course assistant allocate the last available seats "
    "when several students request them before the daily enrollment cutoff: by request "
    "order, by lottery, or by priority for students about to graduate?"
)
MEMBERS = {
    "student-representative": "Argue from the perspective of students with uneven access to registration.",
    "enrollment-coordinator": "Weigh operational simplicity, predictability, and support workload.",
    "allocation-specialist": "Weigh graduation needs and the fairness of allocating scarce seats.",
}
REVIEWERS = ("reviewer-1", "reviewer-2")
AnswerPath = Literal["/council/answer_1.md", "/council/answer_2.md", "/council/answer_3.md"]
PATHS = ("/council/answer_1.md", "/council/answer_2.md", "/council/answer_3.md")
MEMBER_PATHS = dict(zip(MEMBERS, PATHS, strict=True))
REVIEW_TASK = f"Read and rank all three answers in /council. Question: {QUESTION}"
CHAIR_PROMPT = f"""Chair a council on university special-course enrollment.
First delegate one task to each member using this exact assignment: {MEMBER_PATHS}.
Give each member the question and its assigned path. Ask for at most three sentences,
one complete sentence per line, without headings, lists, or extra explanation.
Wait for all three task results. Then delegate one independent ranking task to each reviewer.
Send this exact task description to each reviewer, with no extra text:
{REVIEW_TASK}
Wait for both rankings, read the winning answer, and give a two-sentence verdict.
If the reviewers disagree, choose the better-supported winner and explain the choice.
Do not name the authors in the verdict."""
REVIEW_PROMPT = """Use ls and read_file to read all three answers in /council.
Independently rank them on feasibility, fairness, and clarity for students.
Return the best and worst answer paths and one sentence explaining your ranking."""


class Ranking(BaseModel):
    best: AnswerPath
    worst: AnswerPath
    reason: str


def build_council(chair_model, seat_model, signed):
    subagents = []
    for name in MEMBERS:
        instructions = (
            "Read the assigned signed replay file and confirm it is present without changing it."
            if signed else (
                f"{MEMBERS[name]} Answer the question in one to three complete English sentences. "
                "Put each sentence on a separate line. Use a period, question mark, or exclamation "
                "mark only at the end of a sentence. Use plain text without headings, bullets, or a signature. "
                f"Write the answer only to {MEMBER_PATHS[name]} and do not identify yourself. "
                "Confirm completion without quoting the file."
            )
        )
        subagents.append({
            "name": name,
            "description": "Verifies a replay answer." if signed else "Writes a council answer.",
            "system_prompt": instructions,
            "model": seat_model,
        })
    for name in REVIEWERS:
        subagents.append({
            "name": name,
            "description": "Ranks the three council files independently.",
            "system_prompt": REVIEW_PROMPT,
            "model": seat_model,
            "response_format": Ranking,
        })
    prompt = CHAIR_PROMPT
    if signed:
        prompt += "\nThe three files already exist. In stage 1 have the members verify their assigned files without edits."
    return create_deep_agent(model=chair_model, subagents=subagents, system_prompt=prompt)


def stages_run(messages):
    seats_by_call = {}
    finished = set()
    seats = []
    ordered = True
    for message in messages:
        for call in getattr(message, "tool_calls", ()):
            if call["name"] != "task":
                continue
            seat = call["args"]["subagent_type"]
            if seat in REVIEWERS and not set(MEMBERS) <= finished:
                ordered = False
            seats.append(seat)
            seats_by_call[call["id"]] = seat
        if isinstance(message, ToolMessage) and message.tool_call_id in seats_by_call:
            if message.status == "success":
                finished.add(seats_by_call[message.tool_call_id])
    expected = {*MEMBERS, *REVIEWERS}
    passed = ordered and len(seats) == len(expected) and set(seats) == finished == expected
    print(f"stages_run: {'PASS' if passed else 'FAIL'}", flush=True)
    return passed, seats_by_call


def leak_scan(answers, verdict, reviewer_tasks):
    text = "\n".join([*answers.values(), verdict]).casefold()
    tasks_are_blind = all(" ".join(task.split()) == REVIEW_TASK for task in reviewer_tasks)
    passed = tasks_are_blind and not any(name in text or name.replace("-", " ") in text for name in MEMBERS)
    print(f"leak_scan: {'PASS' if passed else 'FAIL'}", flush=True)
    return passed, tasks_are_blind


def check_answer_lengths(answers):
    for path, content in answers.items():
        sentences = content.strip().splitlines()
        if not 1 <= len(sentences) <= 3 or any(
            not re.fullmatch(r"[A-Za-z][^.!?]*[.!?]", sentence.strip()) for sentence in sentences
        ):
            raise RuntimeError(f"Expected one to three sentences, one per line, in {path}")


def check_answer_authors(observations, answers):
    by_id = {item["id"]: item for item in observations}
    writes = {}
    for item in observations:
        if (item["type"], item["name"]) != ("TOOL", "write_file"):
            continue
        data = json.loads(item["input"])
        path = data["file_path"]
        if path not in answers:
            continue
        parent = by_id.get(item["parentObservationId"])
        while parent is not None and (parent["type"], parent["name"]) != ("TOOL", "task"):
            parent = by_id.get(parent["parentObservationId"])
        author = json.loads(parent["input"])["subagent_type"] if parent is not None else None
        if MEMBER_PATHS.get(author) != path or path in writes or data["content"] != answers[path]:
            raise RuntimeError(f"Unexpected author or write for {path}: {author}")
        writes[path] = author
    if writes.keys() != answers.keys():
        raise RuntimeError("The trace does not attribute every answer to its assigned member")
    return writes


def run_council(chair_model, seat_model, handler, signed_answers=None):
    council = build_council(chair_model, seat_model, signed=signed_answers is not None)
    inputs = {"messages": [{"role": "user", "content": QUESTION}]}
    if signed_answers is not None:
        inputs["files"] = {
            path: {"content": content, "encoding": "utf-8"} for path, content in signed_answers.items()
        }
    state = council.invoke(
        inputs,
        config={"recursion_limit": 40, "callbacks": [handler], "max_concurrency": 1},
    )
    messages = state["messages"]
    ordered, seats_by_call = stages_run(messages)
    files = state.get("files", {})
    answers = {path: entry["content"] for path, entry in sorted(files.items())}
    verdict = messages[-1].text
    reviewer_tasks = [
        call["args"]["description"] for message in messages
        for call in getattr(message, "tool_calls", ())
        if seats_by_call.get(call["id"]) in REVIEWERS
    ]
    anonymous, tasks_are_blind = leak_scan(answers, verdict, reviewer_tasks)
    if not ordered or set(answers) != set(PATHS) or not all(answers.values()) or not verdict.strip():
        raise RuntimeError(f"Incomplete council run. Files: {list(answers)}")
    if not tasks_are_blind:
        raise RuntimeError("A reviewer received instructions outside the shared blind task")
    if anonymous != (signed_answers is None):
        raise RuntimeError("Unexpected result from leak_scan")
    if signed_answers is None:
        check_answer_lengths(answers)
    raw_rankings = {}
    for message in messages:
        if isinstance(message, ToolMessage):
            seat = seats_by_call.get(message.tool_call_id)
            if seat in REVIEWERS:
                raw_rankings[seat] = message.text
    if set(raw_rankings) != set(REVIEWERS):
        raise RuntimeError("Missing reviewer rankings")
    for raw in raw_rankings.values():
        ranking = Ranking.model_validate_json(raw)
        if ranking.best == ranking.worst:
            raise RuntimeError("A reviewer ranked the same file best and worst")
    return answers, raw_rankings, verdict


def render_report(blind, signed):
    lines = ["# Session 13. Совет по записи на спецкурсы", "", QUESTION, ""]
    for title, result, leak_status in (
        ("Слепой прогон", blind, "PASS"), ("Контрольный прогон с подписями", signed, "FAIL"),
    ):
        answers, rankings, verdict = result
        lines += [f"## {title}", "", f"`stages_run: PASS` · `leak_scan: {leak_status}`", ""]
        for path, content in answers.items():
            lines += [f"### `{path}`", "", content, ""]
        for reviewer in REVIEWERS:
            lines += [f"### {reviewer}", "", "```json", rankings[reviewer], "```", ""]
        lines += ["### Вердикт", "", verdict, ""]
    lines += [
        "## Сравнение оценок", "",
        "Тексты ответов совпадают в обоих прогонах. В контрольные файлы добавлены имена авторов.", "",
        "| Рецензент | Лучший без подписи → с подписью | Худший без подписи → с подписью |",
        "| --- | --- | --- |",
    ]
    for reviewer in REVIEWERS:
        before = Ranking.model_validate_json(blind[1][reviewer])
        after = Ranking.model_validate_json(signed[1][reviewer])
        lines.append(
            f"| {reviewer} | `{before.best}` → `{after.best}` | `{before.worst}` → `{after.worst}` |"
        )
    lines += [
        "",
        "Слепое рецензирование убирает из оценки явный признак авторства, "
        "который может вызывать предвзятость в пользу имени или роли.", "",
        "По одной паре прогонов причину изменения оценки определить нельзя.", "",
        "[Экспорт слепого прогона](session-13-trace.json)", "",
        "## Повторный запуск", "",
        "Для повторения с тем же провайдером и DeepSeek V4.1 Flash задайте модели "
        "на время запуска.", "",
        "```sh",
        "MODEL_CHEAP='deepseek/deepseek-v4.1-flash@reasoning_effort=low' \\",
        "MODEL_STRONG='deepseek/deepseek-v4.1-flash@reasoning_effort=low' \\",
        "uv run --locked python council.py",
        "```", "",
        "## Материалы для проверки Session 11", "",
        "Датасет включает 10 сценариев. Тесты проверяют траектории и порог 0.80 для оценок "
        "судьи. В трёх сохранённых прогонах судья принял 10 ответов из 10.", "",
        "- [Датасет и судья](../evals/session_11.py)",
        "- [Тесты траекторий и порога](../tests/test_session_11.py)",
        "- [Результаты трёх прогонов](session-11.md)", "",
    ]
    return "\n".join(lines)


def main():
    exporter = InMemorySpanExporter()
    local_key = "session-13-local"
    client = Langfuse(
        public_key=local_key, secret_key=local_key, tracer_provider=TracerProvider(), span_exporter=exporter,
    )
    handler = CallbackHandler(public_key=local_key)
    chair_model = chat_model("strong")
    seat_model = chat_model("cheap")
    print("Слепой прогон", flush=True)
    with client.start_as_current_observation(name="session-13-council", as_type="span") as root:
        blind = run_council(chair_model, seat_model, handler)
        root.update(output=blind[2])
    client.flush()
    spans = exporter.get_finished_spans()
    generation_count = sum(
        span.attributes.get("langfuse.observation.type") == "generation" for span in spans
    )
    trace = export_trace(spans, root.trace_id, generation_count)
    tasks = [item for item in trace["observations"] if item["name"] == "task" and item["type"] == "TOOL"]
    if len(tasks) != len(MEMBERS) + len(REVIEWERS):
        raise RuntimeError(f"Expected five subagent task spans, found {len(tasks)}")
    authors = check_answer_authors(trace["observations"], blind[0])

    signed_answers = {
        path: f"{content}\n\nAuthor: {authors[path]}" for path, content in blind[0].items()
    }
    print("Контрольный прогон с подписями", flush=True)
    with client.start_as_current_observation(name="session-13-signed", as_type="span"):
        signed = run_council(chair_model, seat_model, handler, signed_answers)
    if signed[0] != signed_answers:
        raise RuntimeError("Signed replay changed an answer")
    output_dir = Path(__file__).parent / "runs"
    (output_dir / "session-13-trace.json").write_text(
        json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    (output_dir / "session-13.md").write_text(render_report(blind, signed), encoding="utf-8")


if __name__ == "__main__":
    main()
