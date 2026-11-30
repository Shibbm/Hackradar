"""Standalone scheduler worker: `python -m app.worker`."""
import logging
import signal
import time

from app.scheduler import build_scheduler, job_refresh_statuses

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

if __name__ == "__main__":
    job_refresh_statuses()
    sched = build_scheduler()
    sched.start()
    running = True

    def stop(*_):
        global running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    while running:
        time.sleep(1)
    sched.shutdown(wait=False)
