import json
from types import SimpleNamespace

import pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langfuse import Evaluation

import run
from evals.session_11 import (
    CORRECTNESS,
    DATASET,
    TRAJECTORY_MATCH,
    accuracy,
    run_scenario,
    trajectory_eval,
)


class ScriptedModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@pytest.mark.parametrize("item", DATASET, ids=[item["metadata"]["scenario"] for item in DATASET])
def test_scripted_course_trajectory(item):
    expected = item["expected_output"]
    responses = []
    for message in expected["trajectory"]:
        if message["role"] == "assistant":
            calls = [
                {"id": call["id"], "name": call["function"]["name"],
                 "args": json.loads(call["function"]["arguments"])}
                for call in message.get("tool_calls", [])
            ]
            responses.append(AIMessage(content=message["content"], tool_calls=calls))

    agent = run.build_agent(summarization=False, model=ScriptedModel(responses=responses),
                            prompt_override="Use the course tools.")
    enrollments = run.ENROLLMENTS
    enrollments_before = {key: students.copy() for key, students in enrollments.items()}
    output = run_scenario(agent, item["input"])

    assert trajectory_eval(output=output, expected_output=expected).value == 1
    assert output["answer"] == expected["answer"]
    assert [turn["content"] for turn in output["trajectory"] if turn["role"] == "tool"] == [
        turn["content"] for turn in expected["trajectory"] if turn["role"] == "tool"
    ]
    assert run.ENROLLMENTS is enrollments
    assert run.ENROLLMENTS == enrollments_before


@pytest.fixture
def experiment_results():
    return [
        SimpleNamespace(
            item=SimpleNamespace(metadata=item["metadata"]),
            evaluations=[Evaluation(name=CORRECTNESS, value=1),
                         Evaluation(name=TRAJECTORY_MATCH, value=0)],
        )
        for item in DATASET
    ]


@pytest.mark.parametrize(("correct", "verdict"), [(7, "failed"), (8, "passed")])
def test_accuracy_threshold_uses_judge_scores(experiment_results, correct, verdict):
    for item in experiment_results[correct:]:
        item.evaluations[0] = Evaluation(name=CORRECTNESS, value=0)

    summary = accuracy(item_results=experiment_results)

    assert summary.value == correct / len(DATASET)
    assert summary.comment == f"Threshold 0.80: {verdict}"


def test_accuracy_rejects_missing_scenarios(experiment_results):
    with pytest.raises(ValueError, match="expected one result per scenario"):
        accuracy(item_results=experiment_results[:8])


def test_accuracy_rejects_duplicate_scenarios(experiment_results):
    experiment_results[-1] = experiment_results[0]
    with pytest.raises(ValueError, match="expected one result per scenario"):
        accuracy(item_results=experiment_results)


@pytest.mark.parametrize("index", [0, 1], ids=["judge", "trajectory"])
def test_accuracy_rejects_missing_item_scores(experiment_results, index):
    experiment_results[0].evaluations.pop(index)
    with pytest.raises(ValueError, match="Incomplete evaluations"):
        accuracy(item_results=experiment_results)
