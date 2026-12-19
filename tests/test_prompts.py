"""Tests of the prompt files in `prompts/` (D-043). No network calls."""

from app.core.prompts import PROMPTS_DIR
from app.functions.answering.answer_prompt import ANSWER_INSTRUCTIONS
from offline.evaluation.criteria import JUDGE_CRITERIA
from offline.evaluation.judge import JUDGE_INSTRUCTIONS


def test_prompt_files_are_loaded() -> None:
    # Importing the modules reads the files; each prompt must have text.
    assert ANSWER_INSTRUCTIONS
    assert all(JUDGE_CRITERIA.values())
    # The judge instructions must say where the criterion goes, exactly once.
    assert JUDGE_INSTRUCTIONS.count("{criterion}") == 1


def test_every_criterion_file_is_used() -> None:
    # A criterion file with a misspelled name would never reach the judge.
    file_names = {path.stem for path in (PROMPTS_DIR / "judge" / "criteria").glob("*.txt")}
    assert file_names == set(JUDGE_CRITERIA)
