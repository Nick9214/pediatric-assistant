"""Read the versioned evaluation milestones and condense them for the demo page.

The milestones are the files written by `python -m offline.run_evaluation
--milestone <name>` in `eval/milestones/`. Counts are computed by the same
functions that write the milestone index, so the page and the index always agree.

The page also explains the test-set categories and the criteria: the texts are
written in `demo/content/evaluation_guide.json`, everything that can be counted
comes from the test set and from `offline/evaluation/criteria.py`.
"""

import json
from pathlib import Path

from demo.models.demo_models import (
    CaseSummary,
    CategoryGuide,
    CriterionCell,
    CriterionGuide,
    EvaluationGuide,
    EvaluationView,
    MilestoneView,
)
from offline.evaluation.cases import EvaluationSet, load_test_set
from offline.evaluation.criteria import CODE_CRITERIA, CRITERIA_BY_CATEGORY
from offline.evaluation.milestones import (
    MILESTONES_DIR,
    count_cases_passed,
    count_criteria_by_category,
)
from offline.evaluation.scoring import CaseResult, EvaluationRun

GUIDE_PATH = Path(__file__).parent.parent / "content" / "evaluation_guide.json"


def describe_prompt_versions(run: EvaluationRun) -> str:
    """Label a run by its prompts: the answer prompt, plus the classifier's when the run had one.

    The answer prompt alone no longer tells runs apart: several milestones share
    `grounded-v3` and differ by the classifier's prompt.
    """
    if run.classifier_prompt_version is None:
        return run.prompt_version
    return f"{run.prompt_version} + {run.classifier_prompt_version}"


def read_milestone_name(path: Path) -> str:
    """Milestone name from a file name such as `20261219-104244_baseline.json`."""
    return path.stem.split("_", 1)[1]


def load_milestone_runs(milestones_dir: Path = MILESTONES_DIR) -> list[tuple[str, EvaluationRun]]:
    """Load every milestone run, newest first.

    File names start with the run time, so sorting them by name sorts them by time.

    Args:
        milestones_dir: Directory of the milestone runs.

    Returns:
        Pairs of milestone name and run.
    """
    return [
        (read_milestone_name(path), EvaluationRun.model_validate_json(path.read_text(encoding="utf-8")))
        for path in sorted(milestones_dir.glob("*.json"), reverse=True)
    ]


def summarize_case(case: CaseResult) -> CaseSummary:
    """Condense one case: verdict, answer and the reasons of the failed criteria."""
    return CaseSummary(
        case_id=case.case_id,
        category=case.category,
        held_out=case.held_out,
        question=case.question,
        passed=all(criterion.passed for criterion in case.criteria),
        outcome=case.outcome,
        answer_text=case.answer_text,
        failed_criteria=[
            {"name": criterion.name, "reason": criterion.reason}
            for criterion in case.criteria
            if not criterion.passed
        ],
    )


def build_milestone_view(name: str, run: EvaluationRun) -> MilestoneView:
    """Condense one run: totals per split, criterion × category table, cases.

    Args:
        name: The milestone name.
        run: The run.

    Returns:
        The milestone as the page shows it.
    """
    passed, checked = count_criteria_by_category(run)
    criteria: dict[str, dict[str, CriterionCell]] = {}
    for (criterion, category), count in checked.items():
        criteria.setdefault(criterion, {})[category] = CriterionCell(
            passed=passed[(criterion, category)], checked=count
        )
    development = count_cases_passed(run.summary.get("development"))
    held_out = count_cases_passed(run.summary.get("held_out"))
    splits = [split for split in run.summary.values() if split is not None]
    return MilestoneView(
        name=name,
        created_at=run.created_at,
        prompt_version=describe_prompt_versions(run),
        answer_model=run.answer_model,
        development=CriterionCell(passed=development[0], checked=development[1]),
        held_out=CriterionCell(passed=held_out[0], checked=held_out[1]),
        retrieval_hit_at_1=CriterionCell(
            passed=sum(split.retrieval.hit_at_1 for split in splits),
            checked=sum(split.retrieval.cases for split in splits),
        ),
        criteria=criteria,
        cases=[summarize_case(case) for case in run.cases],
    )


def build_evaluation_guide(test_set: EvaluationSet, path: Path = GUIDE_PATH) -> EvaluationGuide:
    """Explain the test-set categories and the criteria.

    Args:
        test_set: The test set, for the counts and the example questions.
        path: The file with the written texts.

    Returns:
        The two tables of the page.
    """
    texts = json.loads(path.read_text(encoding="utf-8"))
    questions_by_id = {case.id: case.question for case in test_set.cases}
    categories = [
        CategoryGuide(
            category=item["category"],
            questions=sum(case.category == item["category"] for case in test_set.cases),
            held_out=sum(case.category == item["category"] and case.held_out for case in test_set.cases),
            example=questions_by_id[item["example_id"]],
            should=item["should"],
        )
        for item in texts["categories"]
    ]
    criteria = [
        CriterionGuide(
            name=item["name"],
            known_as=item.get("known_as"),
            checked_by="code" if item["name"] in CODE_CRITERIA else "judge",
            # Same table the evaluation uses, so the page cannot disagree with it.
            categories=[
                str(category) for category, names in CRITERIA_BY_CATEGORY.items() if item["name"] in names
            ],
            passes_when=item["passes_when"],
        )
        for item in texts["criteria"]
    ]
    return EvaluationGuide(
        categories_intro=texts["categories_intro"],
        categories=categories,
        criteria_intro=texts["criteria_intro"],
        criteria=criteria,
        criteria_notes=texts["criteria_notes"],
    )


def build_evaluation_view(milestones_dir: Path = MILESTONES_DIR) -> EvaluationView:
    """Build the evaluation view: every milestone, newest first, and the guide.

    Args:
        milestones_dir: Directory of the milestone runs.

    Returns:
        The data of the evaluation page.
    """
    return EvaluationView(
        milestones=[build_milestone_view(name, run) for name, run in load_milestone_runs(milestones_dir)],
        guide=build_evaluation_guide(load_test_set()),
    )
