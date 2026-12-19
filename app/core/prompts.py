"""Load the prompts, kept as text files in `prompts/` at the repository root (D-043).

The prompts are read once, when the module that uses them is imported: a missing
file stops the service at startup instead of sending a request without instructions.
"""

from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


def load_prompt(relative_path: str) -> str:
    """Read a prompt file.

    Args:
        relative_path: Path of the file inside `prompts/`, e.g.
            "answering/answer_instructions.txt".

    Returns:
        The text of the file, without leading or trailing blank space, so an editor
        adding or removing the final newline does not change the prompt.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    return (PROMPTS_DIR / relative_path).read_text(encoding="utf-8").strip()
