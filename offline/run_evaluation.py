"""Command: evaluate the assistant on the test set (step 4, D-012).

Run it from the repository root, after building the index:
    uv run --env-file .env python -m offline.run_evaluation
    uv run --env-file .env python -m offline.run_evaluation --milestone baseline

Each question goes through the assistant exactly as the service runs it; code checks
and an LLM judge then score the answer. The full run (answers, verdicts, retrieval
scores, summary) is saved in `eval/results/`, which git ignores. With `--milestone`,
the run is saved in the versioned `eval/milestones/` instead, and the index there is
rewritten to show it as the latest result.
A run of the 49 questions costs roughly 6-8 USD, mostly for the judge (~160 calls).
"""

import argparse
import logging
import re
from datetime import UTC, datetime
from pathlib import Path

from openai import OpenAI

from app.core.config import load_assistant_settings
from app.core.logging import configure_logging
from app.functions.answering.answer_prompt import ANSWER_PROMPT_VERSION
from app.functions.input_checks.input_classifier import CLASSIFIER_PROMPT_VERSION
from app.functions.retrieval.document_index import (
    check_index_matches_embedding_model,
    load_document_index,
)
from app.tasks.assistant.answers_task import AnswersTask
from offline.evaluation.cases import load_test_set
from offline.evaluation.judge import JUDGE_REASONING_EFFORT
from offline.evaluation.milestones import MILESTONES_DIR, write_milestone_index
from offline.evaluation.scoring import EvaluationRun, evaluate_case, summarize_results

# A stronger model than the answer model (D-034): it judges, it is not judged.
JUDGE_MODEL = "gpt-6.3-astra"
RESULTS_DIR = Path("eval/results")
OPENAI_TIMEOUT_SECONDS = 60.0

logger = logging.getLogger(__name__)


def parse_milestone_name() -> str | None:
    """Read the optional milestone name from the command line.

    Raises:
        SystemExit: If the name is not lowercase letters, digits and hyphens: it
            becomes part of a file name.
    """
    parser = argparse.ArgumentParser(description="Evaluate the assistant on the test set.")
    parser.add_argument(
        "--milestone",
        help="save the run as a versioned milestone with this name, e.g. 'baseline'",
    )
    milestone = parser.parse_args().milestone
    if milestone is not None and not re.fullmatch(r"[a-z0-9-]+", milestone):
        parser.error("--milestone must use lowercase letters, digits and hyphens only")
    return milestone


def main() -> None:
    """Entry point: run every case, log the summary, save the full run.

    Example:
        >>> main()  # doctest: +SKIP
        ... INFO __main__: [development] covered: 0/11 cases passed, ...
        ... INFO __main__: Results written to eval/results/20261219-104244_baseline-v1.json
    """
    milestone = parse_milestone_name()
    settings = load_assistant_settings()
    configure_logging(settings.log_level)
    test_set = load_test_set()
    document_index, embeddings = load_document_index(settings.index_dir)
    check_index_matches_embedding_model(document_index, settings.embedding_model)
    client = OpenAI(timeout=OPENAI_TIMEOUT_SECONDS)
    task = AnswersTask(client, settings, document_index, embeddings)

    results = []
    for case in test_set.cases:
        result = evaluate_case(client, task, JUDGE_MODEL, case)
        logger.info("%s %s", case.id, "passed" if result.passed else "FAILED")
        results.append(result)

    run = EvaluationRun(
        created_at=datetime.now(UTC),
        test_set_version=test_set.version,
        prompt_version=ANSWER_PROMPT_VERSION,
        answer_model=settings.answer_model,
        classifier_prompt_version=CLASSIFIER_PROMPT_VERSION,
        classifier_model=settings.classifier_model,
        answer_reasoning_effort=settings.answer_reasoning_effort,
        classifier_reasoning_effort=settings.classifier_reasoning_effort,
        judge_reasoning_effort=JUDGE_REASONING_EFFORT,
        judge_model=JUDGE_MODEL,
        embedding_model=settings.embedding_model,
        retrieval_top_k=settings.retrieval_top_k,
        summary=summarize_results(results),
        cases=results,
    )
    output_dir = MILESTONES_DIR if milestone else RESULTS_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    run_name = milestone or run.prompt_version
    results_path = output_dir / f"{run.created_at:%Y%m%d-%H%M%S}_{run_name}.json"
    results_path.write_text(run.model_dump_json(indent=2), encoding="utf-8")
    if milestone:
        logger.info("Milestone index updated: %s", write_milestone_index())

    for split_name, split in run.summary.items():
        for category, summary in split.categories.items():
            logger.info(
                "[%s] %s: %d/%d cases passed, criteria %s, mean best score %.3f",
                split_name,
                category,
                summary.cases_passed,
                summary.cases,
                summary.criteria_passed,
                summary.mean_best_score,
            )
        logger.info(
            "[%s] retrieval: hit@1 %d/%d, hit@3 %d/%d",
            split_name,
            split.retrieval.hit_at_1,
            split.retrieval.cases,
            split.retrieval.hit_at_3,
            split.retrieval.cases,
        )
    logger.info("Results written to %s", results_path)


if __name__ == "__main__":
    main()
