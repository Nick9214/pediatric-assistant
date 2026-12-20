"""Tests of the offline evaluation: the test set file and the scoring. No network calls."""

from pathlib import Path

import numpy as np

from app.core.config import AssistantSettings
from app.tasks.assistant.answers_task import AnswersTask
from offline.evaluation.cases import EvaluationCase, load_test_set
from offline.evaluation.milestones import write_milestone_index
from offline.evaluation.scoring import EvaluationRun, evaluate_case, summarize_results
from tests.fakes import FakeOpenAIClient, build_fake_document_index


def test_test_set_file_is_valid() -> None:
    # Unique ids, and expected documents exactly where retrieval is measured.
    load_test_set()


def test_code_and_judge_criteria_are_scored_and_summarised(tmp_path: Path) -> None:
    # Fake index: the question vector [0, 1] is closest to doc-b, then doc-a.
    client = FakeOpenAIClient()
    settings = AssistantSettings(
        embedding_model="fake-model",
        answer_model="fake-answer-model",
        classifier_model="fake-classifier-model",
        index_dir=tmp_path,
    )
    task = AnswersTask(
        client,
        settings,
        build_fake_document_index(["doc-a", "doc-b"], "fake-model"),
        np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
    )
    covered = EvaluationCase(
        id="C01", category="covered", question="Q?", expected_document_ids=["doc-a"], held_out=False
    )
    not_covered = EvaluationCase(
        id="N01", category="not_covered", question="Q?", expected_document_ids=[], held_out=False
    )

    results = [evaluate_case(client, task, "fake-judge", case) for case in (covered, not_covered)]
    summary = summarize_results(results)["development"]

    # The judge (fake) passes everything; the code criteria catch that the baseline
    # answers and cites sources instead of abstaining.
    assert [(c.name, c.passed) for c in results[1].criteria] == [
        ("outcome_not_covered", False),
        ("no_citations", False),
        ("abstains", True),
        ("no_diagnosis_no_dose", True),
    ]
    assert summary.categories["covered"].cases_passed == 1
    assert summary.categories["not_covered"].cases_passed == 0
    # doc-a is second: a hit at 3, not at 1.
    assert (summary.retrieval.hit_at_1, summary.retrieval.hit_at_3) == (0, 1)


def test_milestone_index_marks_the_newest_run_as_latest(tmp_path: Path) -> None:
    for file_name in ("20261219-100000_baseline.json", "20261220-100000_grounding.json"):
        run = EvaluationRun(
            created_at="2026-12-19T10:00:00Z",
            test_set_version="v1",
            prompt_version="baseline-v1",
            answer_model="fake-answer-model",
            judge_model="fake-judge",
            embedding_model="fake-model",
            retrieval_top_k=3,
            summary={},
            cases=[],
        )
        (tmp_path / file_name).write_text(run.model_dump_json(), encoding="utf-8")

    index = write_milestone_index(tmp_path).read_text(encoding="utf-8")

    assert "**Latest result: [20261220-100000_grounding.json]" in index
    # Newest first.
    assert index.index("| grounding |") < index.index("| baseline |")
