"""Run ScoutSignal monitoring independently of the HTTP server."""

import json
import logging
import multiprocessing
import os
import signal
from threading import Event, Timer

from scoutsignal.config import Settings
from scoutsignal.database import make_engine, make_sessions
from scoutsignal.domain import WorkflowError
from scoutsignal.scheduling import claim, finish
from scoutsignal.workflows import Workflows

logger = logging.getLogger(__name__)


def execute(settings, page_id, execution_id, result):
    deadline = Timer(settings.worker_timeout_seconds, os._exit, args=(124,))
    deadline.daemon = True
    deadline.start()

    from scoutsignal.api import build_providers

    engine = make_engine(settings.database_url)
    clients = []
    try:
        monitor, analyst, clients = build_providers(settings)
        Workflows(make_sessions(engine), monitor, analyst, settings).monitor_page(
            page_id, execution_id
        )
        result.send((None, False))
    except WorkflowError as error:
        if str(error) in (
            "Register the page before retrieving changes.",
            "This page was registered with a different monitoring mode.",
        ):
            result.send(("configuration: " + str(error), False))
        else:
            result.send(("workflow: monitoring or analysis could not complete", True))
    except Exception:
        result.send(("internal: execution failed", True))
    finally:
        for client in clients:
            client.close()
        engine.dispose()
        result.close()
        deadline.cancel()


def run_job(settings, page_id, execution_id):
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(
        target=execute, args=(settings, page_id, execution_id, sender), daemon=True
    )
    with receiver, sender:
        process.start()
        sender.close()
        process.join(settings.worker_timeout_seconds)
        try:
            if process.is_alive():
                process.kill()
                process.join()
                return "timeout: execution deadline exceeded", True
            if process.exitcode == 124:
                return "timeout: execution deadline exceeded", True
            if receiver.poll():
                try:
                    return receiver.recv()
                except EOFError:
                    pass
            return "interrupted: worker subprocess exited", True
        finally:
            process.close()


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    settings = Settings()
    engine = make_engine(settings.database_url)
    sessions = make_sessions(engine)
    stop = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())
    try:
        while not stop.is_set():
            try:
                job = claim(
                    sessions,
                    300 + settings.worker_timeout_seconds + 10,
                    settings.worker_max_attempts,
                    settings.auth_mode,
                )
                if job:
                    error, retryable = run_job(settings, job[1], job[0])
                    finish(sessions, job, error, retryable, settings.worker_max_attempts)
                    logger.info(
                        json.dumps(
                            {
                                "event": "monitoring_attempt",
                                "execution_id": job[0],
                                "page_id": job[1],
                                "attempt": job[2],
                                "error": error,
                            }
                        )
                    )
                    continue
            except Exception as error:
                logger.error(json.dumps({"event": "worker_error", "type": type(error).__name__}))
            stop.wait(settings.worker_poll_seconds)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
