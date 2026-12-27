"""Background jobs. Postgres is the queue, so a job and its document commit together.

Run with: python -m app.worker
"""

import logging
import uuid

import procrastinate
import procrastinate.jobs
from sqlalchemy.orm import Session

from app import index
from app.config import get_settings
from app.db import new_session
from app.ingest.pipeline import ingest
from app.ingest.validate import RejectedFile
from app.models import DocumentVersion, Status

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
WORKER_SILENT_S = 60


def _conninfo() -> str:
    return get_settings().database_url.replace("postgresql+psycopg://", "postgresql://")


jobs = procrastinate.App(connector=procrastinate.PsycopgConnector(conninfo=_conninfo()))


@jobs.task(
    name="ingest_version",
    pass_context=True,
    retry=procrastinate.RetryStrategy(max_attempts=MAX_ATTEMPTS, exponential_wait=5),
)
def ingest_version(context: procrastinate.JobContext, version_id: str) -> None:
    with new_session() as db:
        try:
            ingest(db, uuid.UUID(version_id))
        except RejectedFile as error:
            _fail(db, version_id, str(error))  # Trying again would not help.
        except Exception:
            if context.job.attempts + 1 >= MAX_ATTEMPTS:
                _fail(db, version_id, "Something went wrong while processing this file.")
            raise


@jobs.periodic(cron="* * * * *")
@jobs.task(
    name="recover_stuck",
    pass_context=True,
    queueing_lock="recover_stuck",  # Never more than one waiting.
    priority=10,
)
async def recover_stuck(context: procrastinate.JobContext, timestamp: int) -> None:
    """Pick up files whose worker died half-way, for example when the computer restarted.

    A running worker reports that it is alive every few seconds, even during a long file.
    """
    manager = context.app.job_manager
    stuck = await manager.get_stalled_jobs(
        task_name="ingest_version", seconds_since_heartbeat=WORKER_SILENT_S
    )
    for job in stuck:
        if job.attempts + 1 < MAX_ATTEMPTS:
            log.warning("Job %s lost its worker, trying again", job.id)
            await manager.retry_job(job)
            continue
        # A file that keeps taking the worker down must not do so for ever.
        with new_session() as db:
            _fail(db, str(job.task_kwargs["version_id"]), "This file could not be processed.")
        await manager.finish_job(job, procrastinate.jobs.Status.FAILED, delete_job=False)


def _fail(db: Session, version_id: str, message: str) -> None:
    db.rollback()
    if version := db.get(DocumentVersion, uuid.UUID(version_id)):
        version.status = Status.FAILED
        version.error = message
        db.commit()


def enqueue(db: Session, version_id: uuid.UUID) -> None:
    """Queue inside the caller's transaction: no job without a document, or the reverse."""
    connection = db.connection().connection.driver_connection
    ingest_version.configure(connection=connection).defer(version_id=str(version_id))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    index.ensure_collection()
    # One at a time: PDF parsing is the heaviest thing this app does.
    jobs.run_worker(concurrency=1, stalled_worker_timeout=WORKER_SILENT_S, delete_jobs="successful")
