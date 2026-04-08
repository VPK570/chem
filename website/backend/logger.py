import logging
import asyncio
from database import SessionLocal
from models import Log


class DatabaseLogHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.setLevel(logging.WARNING)
        self._loop = None
        self._task = None

    def emit(self, record):
        try:
            msg = self.format(record)
            level = record.levelname
            asyncio.create_task(_write_log(level, "server", msg))
        except Exception:
            self.handleError(record)


async def _write_log(level: str, source: str, message: str):
    try:
        async with SessionLocal() as db:
            log_entry = Log(level=level, source=source, message=message)
            db.add(log_entry)
            await db.commit()
    except Exception:
        pass


async def log_to_db(level: str, source: str, message: str):
    await _write_log(level, source, message)


def setup_logging():
    db_handler = DatabaseLogHandler()
    db_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(db_handler)
