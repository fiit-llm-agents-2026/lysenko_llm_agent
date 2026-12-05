import json
from collections import Counter
from contextlib import contextmanager
from uuid import NAMESPACE_URL, uuid5

from agentevals.trajectory.match import create_trajectory_match_evaluator
from langchain_core.messages import convert_to_openai_messages
from langfuse import Evaluation, get_client
from openevals.llm import create_llm_as_judge
from openevals.prompts import CORRECTNESS_PROMPT

import run


DATASET_NAME = "session-11-special-courses-v2"
THRESHOLD = 0.8
CORRECTNESS = "correctness"
TRAJECTORY_MATCH = "trajectory_strict_match"
COURSE_RUBRIC = (
    "Accept paraphrases that preserve the reference meaning. "
    "Reject an answer that reverses a yes/no claim, gives the wrong requested quantity, "
    "or adds an incorrect item to a requested list, even if it also mentions the correct facts."
)
STRICT_PROMPT = (
    "Search with one keyword or weekday before using course details or enrollment. "
    "When asked about a schedule, include the requested day, time and room. "
    "When asked about availability, give the exact number of free seats. "
    "Include all matching course titles for a list. "
    "If there is no match, say so plainly. "
    "For an explicit enrollment request, confirm the student and course after the tool succeeds."
)


def find(query, result):
    return "spec_course_find", {"query": query}, result


def info(course_id, result):
    return "spec_course_info", {"course_id": course_id}, result


def scenario(slug, question, answer, *steps):
    trajectory = [{"role": "user", "content": question}]
    for index, (name, args, result) in enumerate(steps, 1):
        call_id = f"call_{index}"
        trajectory.extend([
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": call_id, "type": "function",
                 "function": {"name": name, "arguments": json.dumps(args)}},
            ]},
            {"role": "tool", "content": result, "tool_call_id": call_id},
        ])
    trajectory.append({"role": "assistant", "content": answer})
    return {"input": question, "metadata": {"scenario": slug},
            "expected_output": {"answer": answer, "trajectory": trajectory}}


DATASET = [
    scenario(
        "chill-schedule", "When and where does the Chill Course meet?",
        "Chill Course meets Tuesday at 18:00 in Room 105.",
        find("chill", "sc-01: Chill Course; sc-04: Board Game Theory"),
        info("sc-01", "Chill Course: Tuesday 18:00, Room 105, teacher A. Petrov, 15 seats free."),
    ),
    scenario(
        "agents-instructor", "Who teaches LLM Agents, and which day does it meet?",
        "I. Smirnov teaches LLM Agents on Friday.",
        find("llm", "sc-02: LLM Agents"),
        info("sc-02", "LLM Agents: Friday 16:30, Room 412, teacher I. Smirnov, 25 seats free."),
    ),
    scenario(
        "vision-room", "Is Computer Vision held in Room 301?",
        "Yes, Computer Vision is held in Room 301.",
        find("vision", "sc-03: Computer Vision"),
        info("sc-03", "Computer Vision: Monday 14:00, Room 301, teacher E. Volkova, 20 seats free."),
    ),
    scenario(
        "games-capacity", "How many free seats does Board Game Theory have?",
        "Board Game Theory has 3 free seats.",
        find("games", "sc-04: Board Game Theory"),
        info("sc-04", "Board Game Theory: Wednesday 19:00, Student club, teacher D. Orlov, 3 seats free."),
    ),
    scenario(
        "functional-time", "What time does Functional Programming start, and on what day?",
        "Functional Programming starts at 12:00 on Thursday.",
        find("functional", "sc-05: Functional Programming"),
        info("sc-05", "Functional Programming: Thursday 12:00, Room 214, teacher M. Kuznetsova, 30 seats free."),
    ),
    scenario(
        "ai-courses", "Which special courses are tagged AI?",
        "LLM Agents and Computer Vision.",
        find("ai", "sc-02: LLM Agents; sc-03: Computer Vision"),
    ),
    scenario(
        "monday-course", "Which special course meets on Monday?",
        "Computer Vision meets on Monday.",
        find("monday", "sc-03: Computer Vision"),
    ),
    scenario(
        "math-courses", "Which special courses are tagged math?",
        "Board Game Theory and Functional Programming.",
        find("math", "sc-04: Board Game Theory; sc-05: Functional Programming"),
    ),
    scenario(
        "no-astronomy", "Do you offer a special course on astronomy?",
        "No special course on astronomy is offered.",
        find("astronomy", "No course matching 'astronomy'. Try a weekday or one topic word: "
             "agents, ai, chill, coding, cv, games, haskell, images, llm, math, relax."),
    ),
    scenario(
        "enroll", "Please enroll Mira in LLM Agents.",
        "Mira is enrolled in LLM Agents.",
        find("llm", "sc-02: LLM Agents"),
        ("spec_course_enroll", {"course_id": "sc-02", "student": "Mira"},
         "Enrolled Mira in LLM Agents. 24 seats left."),
    ),
]

match_trajectory = create_trajectory_match_evaluator(
    trajectory_match_mode="strict", tool_args_match_mode="exact",
)


@contextmanager
def isolated_enrollments():
    original = run.ENROLLMENTS
    run.ENROLLMENTS = {}
    try:
        yield
    finally:
        run.ENROLLMENTS = original


def run_scenario(agent, question, callbacks=()):
    with isolated_enrollments():
        result = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": 16, "callbacks": list(callbacks)},
        )
    messages = result["messages"]
    return {"answer": messages[-1].text, "trajectory": convert_to_openai_messages(messages)}


def make_judge_evaluator(model):
    judge = create_llm_as_judge(
        prompt=f"{CORRECTNESS_PROMPT}\n{COURSE_RUBRIC}", judge=model,
        feedback_key=CORRECTNESS,
    )

    def judge_eval(*, input, output, expected_output, **kwargs):
        grade = judge(inputs=input, outputs=output["answer"],
                      reference_outputs=expected_output["answer"])
        return Evaluation(name=grade["key"], value=float(grade["score"]), comment=grade["comment"])

    return judge_eval


def trajectory_eval(*, output, expected_output, **kwargs):
    result = match_trajectory(outputs=output["trajectory"],
                              reference_outputs=expected_output["trajectory"])
    return Evaluation(name=result["key"], value=float(result["score"]), comment=result["comment"])


def accuracy(*, item_results, **kwargs):
    expected_scenarios = Counter(item["metadata"]["scenario"] for item in DATASET)
    actual_scenarios = Counter(item.item.metadata["scenario"] for item in item_results)
    if actual_scenarios != expected_scenarios:
        raise ValueError("Incomplete experiment: expected one result per scenario")

    scores = []
    for item in item_results:
        values = {score.name: score.value for score in item.evaluations}
        if (len(item.evaluations) != 2 or values.keys() != {CORRECTNESS, TRAJECTORY_MATCH}
                or any(value not in (0, 1) for value in values.values())):
            raise ValueError(f"Incomplete evaluations for {item.item.metadata['scenario']}")
        scores.append(values[CORRECTNESS])

    value = sum(scores) / len(scores)
    verdict = "passed" if value >= THRESHOLD else "failed"
    return Evaluation(name="accuracy", value=value, comment=f"Threshold {THRESHOLD:.2f}: {verdict}")


def upload_dataset(client):
    client.create_dataset(name=DATASET_NAME)
    return [
        client.create_dataset_item(
            dataset_name=DATASET_NAME,
            id=str(uuid5(NAMESPACE_URL, f"{DATASET_NAME}/{item['metadata']['scenario']}")),
            **item,
        )
        for item in DATASET
    ]


def main():
    client = get_client()
    if not client.auth_check():
        raise RuntimeError("Langfuse authentication failed")

    judge_eval = make_judge_evaluator(run.chat_model("strong"))
    dataset = upload_dataset(client)
    model = run.cheap_model()
    callback = run.new_trace_handler()
    prompts = {"baseline": run.SYSTEM, "strict": f"{run.SYSTEM}\n{STRICT_PROMPT}"}
    for variant, name in [("baseline", "baseline"), ("strict", "strict"), ("strict", "strict-repeat")]:
        agent = run.build_agent(summarization=False, model=model, prompt_override=prompts[variant])

        def task(*, item, **kwargs):
            return run_scenario(agent, item.input, [callback] if callback is not None else [])

        result = client.run_experiment(
            name=f"session-11-{name}", data=dataset, task=task,
            evaluators=[trajectory_eval, judge_eval],
            run_evaluators=[accuracy], max_concurrency=1,
            metadata={"accuracy_threshold": THRESHOLD, "prompt_variant": variant},
        )
        client.flush()
        if not result.run_evaluations:
            raise RuntimeError(f"Incomplete experiment: {name}")
        print(result.format(), flush=True)
        for item in result.item_results:
            row = {
                "scenario": item.item.metadata["scenario"],
                "answer": item.output["answer"],
                "scores": {score.name: score.value for score in item.evaluations},
                "judge_comment": next((score.comment for score in item.evaluations
                                       if score.name == CORRECTNESS), None),
                "trace_id": item.trace_id,
            }
            print(json.dumps(row, ensure_ascii=False), flush=True)
        if name == "strict":
            trace_id = result.item_results[0].trace_id
            print(f"Trace to export: {trace_id}", flush=True)


if __name__ == "__main__":
    main()
