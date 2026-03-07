from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

def start_scheduler() -> None:
    logger.info("Background scheduler: no tasks configured.")

def stop_scheduler() -> None:
    pass
