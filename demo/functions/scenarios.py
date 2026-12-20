"""Load the preset scenarios of the demo and link them to the test set and the latest milestone.

`demo/content/scenarios.json` says what each scenario shows. A scenario linked to a
test-set case takes its question from `eval/test_set.json`, so the demo asks
exactly what the evaluation measured, and gets the result of that case in the
latest milestone, so the page can replay it without calling OpenAI.
"""

import json
from pathlib import Path

from demo.functions.evaluation_view import describe_prompt_versions, load_milestone_runs
from demo.models.demo_models import RecordedResult, Scenario
from offline.evaluation.cases import TEST_SET_PATH, load_test_set
from offline.evaluation.milestones import MILESTONES_DIR
from offline.evaluation.scoring import CaseResult

SCENARIOS_PATH = Path(__file__).parent.parent / "content" / "scenarios.json"


def build_recorded_result(milestone: str, prompt_version: str, case: CaseResult) -> RecordedResult:
    """Keep what the page shows of one case of a milestone run."""
    return RecordedResult(
        milestone=milestone,
        prompt_version=prompt_version,
        passed=all(criterion.passed for criterion in case.criteria),
        outcome=case.outcome,
        answer_text=case.answer_text,
        source_urls=case.source_urls,
        retrieved=[item.model_dump() for item in case.retrieved],
        criteria=[criterion.model_dump() for criterion in case.criteria],
    )


def load_scenarios(
    scenarios_path: Path = SCENARIOS_PATH,
    test_set_path: Path = TEST_SET_PATH,
    milestones_dir: Path = MILESTONES_DIR,
) -> list[Scenario]:
    """Read the scenarios and fill in the question and the recorded result of each case.

    Args:
        scenarios_path: The scenarios file.
        test_set_path: The test set.
        milestones_dir: Directory of the milestone runs; the newest is used.

    Returns:
        The scenarios, in the order of the file.

    Raises:
        ValueError: If a scenario points to a case that is not in the test set, or
            has neither a case nor a question.
    """
    cases = {case.id: case for case in load_test_set(test_set_path).cases}
    runs = load_milestone_runs(milestones_dir)
    latest_cases: dict[str, CaseResult] = {}
    latest_name = ""
    if runs:
        latest_name, latest_run = runs[0]
        latest_cases = {case.case_id: case for case in latest_run.cases}

    scenarios = []
    for item in json.loads(scenarios_path.read_text(encoding="utf-8")):
        scenario = Scenario.model_validate(item)
        if scenario.case_id is not None:
            if scenario.case_id not in cases:
                raise ValueError(f"Scenario {scenario.id}: case {scenario.case_id} is not in the test set.")
            scenario.question = cases[scenario.case_id].question
            scenario.history = cases[scenario.case_id].history
            # A simulated failure was never evaluated: its recorded answer would mislead.
            if scenario.case_id in latest_cases and scenario.simulate is None:
                scenario.recorded = build_recorded_result(
                    latest_name, describe_prompt_versions(latest_run), latest_cases[scenario.case_id]
                )
        elif not scenario.question:
            raise ValueError(f"Scenario {scenario.id}: it needs a case_id or a question.")
        scenarios.append(scenario)
    return scenarios
