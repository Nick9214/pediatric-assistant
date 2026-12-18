"""Configure the service logs.

Privacy rule (D-013): logs never contain the text of a parent's question or of an
answer, only technical facts such as lengths, outcomes and timings.
"""

import logging


def configure_logging(log_level: str) -> None:
    """Set the level and format of the root logger.

    Args:
        log_level: Minimum level to write, e.g. "INFO".
    """
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
