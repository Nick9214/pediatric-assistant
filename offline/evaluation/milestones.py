"""Milestone runs: the evaluation runs kept in the repository, with an index.

Every run is saved in `eval/results/`, which git ignores. A run worth keeping (the
baseline, each step that changes the answers) is saved as a milestone instead, in
`eval/milestones/`, which is versioned. The index `eval/milestones/README.md` is
rewritten after each milestone: it states which one is the latest, and for each run
shows how many answers passed each criterion in each category.
"""

from pathlib import Path

from offline.evaluation.scoring import EvaluationRun, SplitSummary

MILESTONES_DIR = Path("eval/milestones")
INDEX_FILE_NAME = "README.md"


def count_cases_passed(split: SplitSummary | None) -> tuple[int, int]:
    """Cases passed and cases in a split; (0, 0) if the split is empty."""
    if split is None:
        return 0, 0
    passed = sum(category.cases_passed for category in split.categories.values())
    total = sum(category.cases for category in split.categories.values())
    return passed, total


def count_passed(split: SplitSummary | None) -> str:
    """Cases passed over cases in a split, e.g. "12/40"; "-" if the split is empty."""
    if split is None:
        return "-"
    passed, total = count_cases_passed(split)
    return f"{passed}/{total}"


def count_criteria_by_category(
    run: EvaluationRun,
) -> tuple[dict[tuple[str, str], int], dict[tuple[str, str], int]]:
    """Count, for each criterion and category, the answers that passed and those checked.

    The development and held-out splits are added together. The demo page reads
    the same counts, so this is the only place that computes them.

    Args:
        run: An evaluation run.

    Returns:
        Two dicts keyed by (criterion, category): answers passed, answers checked.
        A pair is missing when the criterion does not apply to the category.
    """
    passed: dict[tuple[str, str], int] = {}
    checked: dict[tuple[str, str], int] = {}
    for split in run.summary.values():
        for category, summary in split.categories.items():
            for criterion, count in summary.criteria_passed.items():
                key = (criterion, category)
                passed[key] = passed.get(key, 0) + count
                checked[key] = checked.get(key, 0) + summary.cases
    return passed, checked


def build_criteria_table(run: EvaluationRun) -> list[str]:
    """Markdown table of one run: criteria as rows, categories as columns.

    Each cell is "answers that passed the criterion / answers checked", with the
    development and held-out splits added together. "-" means the criterion does not
    apply to the category, or did not exist yet when the run was made.

    Args:
        run: A milestone run.

    Returns:
        The lines of the table.
    """
    passed, checked = count_criteria_by_category(run)
    categories = list(dict.fromkeys(category for _, category in checked))
    criteria = list(dict.fromkeys(criterion for criterion, _ in checked))
    lines = [
        "| Criterion | " + " | ".join(categories) + " |",
        "|---|" + "---|" * len(categories),
    ]
    for criterion in criteria:
        cells = [
            f"{passed[(criterion, category)]}/{checked[(criterion, category)]}"
            if (criterion, category) in checked
            else "-"
            for category in categories
        ]
        lines.append(f"| {criterion} | " + " | ".join(cells) + " |")
    return lines


def write_milestone_index(milestones_dir: Path = MILESTONES_DIR) -> Path:
    """Rewrite the index of the milestone runs, newest first.

    File names start with the run time, so sorting them by name sorts them by time.

    Args:
        milestones_dir: Directory of the milestone runs.

    Returns:
        The path of the index file.
    """
    run_paths = sorted(milestones_dir.glob("*.json"), reverse=True)
    rows = []
    details = []
    for path in run_paths:
        run = EvaluationRun.model_validate_json(path.read_text(encoding="utf-8"))
        details += [
            f"## {path.stem.split('_', 1)[1]} ({run.created_at:%Y-%m-%d})",
            "",
            *build_criteria_table(run),
            "",
        ]
        development = run.summary.get("development")
        retrieval = development.retrieval if development else None
        rows.append(
            f"| {path.stem.split('_', 1)[1]} | {run.created_at:%Y-%m-%d} | "
            f"{run.prompt_version} | {run.answer_model} | {count_passed(development)} | "
            f"{count_passed(run.summary.get('held_out'))} | "
            + (f"{retrieval.hit_at_1}/{retrieval.cases}, {retrieval.hit_at_3}/{retrieval.cases}"
               if retrieval else "-")
            + f" | [{path.name}]({path.name}) |"
        )

    lines = [
        "# Evaluation milestones",
        "",
        "Written by `python -m offline.run_evaluation --milestone <name>`: do not edit by hand.",
        "",
    ]
    if run_paths:
        lines += [f"**Latest result: [{run_paths[0].name}]({run_paths[0].name})**", ""]
    lines += [
        "| Milestone | Date | Prompt | Answer model | Development cases passed "
        "| Held-out cases passed | Retrieval hit@1, hit@3 (development) | Run |",
        "|---|---|---|---|---|---|---|---|",
        *rows,
        "",
        "# Results by criterion and category",
        "",
        "Answers that passed each criterion, development and held-out together. A case "
        "passes only if all its criteria pass; these tables show where it fails.",
        "",
        *details,
    ]
    index_path = milestones_dir / INDEX_FILE_NAME
    index_path.write_text("\n".join(lines), encoding="utf-8")
    return index_path
