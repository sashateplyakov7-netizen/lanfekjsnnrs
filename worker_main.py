"""Entry point for the arq worker process.

Usage:
    arq musicbot.workers.tasks.WorkerSettings
or:
    python -m musicbot.worker_main
"""

from arq import run_worker

from musicbot.workers.tasks import WorkerSettings


def main() -> None:
    run_worker(WorkerSettings)


if __name__ == "__main__":
    main()
