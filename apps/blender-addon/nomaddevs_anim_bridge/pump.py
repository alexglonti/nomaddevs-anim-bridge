"""Runs work on Blender's main thread.

bpy is not safe to call from the HTTP server's worker threads, so every tool
call is queued here and executed by a bpy.app.timers callback, which Blender
fires on its main thread.
"""

import queue
import threading

import bpy

_INTERVAL = 0.025
_JOBS_PER_TICK = 8

_jobs = queue.Queue()
_state = {"running": False, "main_thread": None}


class _Job(object):
    def __init__(self, func):
        self.func = func
        self.done = threading.Event()
        self.cancelled = False
        self.value = None
        self.error = None


def _tick():
    if not _state["running"]:
        return None  # ends the timer
    _state["main_thread"] = threading.get_ident()
    for _ in range(_JOBS_PER_TICK):
        try:
            job = _jobs.get_nowait()
        except queue.Empty:
            break
        if job.cancelled:
            continue
        try:
            job.value = job.func()
        except BaseException as problem:  # hand every failure back to the caller
            job.error = problem
        job.done.set()
    return _INTERVAL


def start():
    """Start the pump. Must be called on the main thread."""
    if _state["running"]:
        return
    _state["running"] = True
    _state["main_thread"] = threading.get_ident()
    bpy.app.timers.register(_tick, first_interval=_INTERVAL, persistent=True)


def stop():
    _state["running"] = False
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    # Release anything still waiting.
    while True:
        try:
            job = _jobs.get_nowait()
        except queue.Empty:
            break
        job.error = RuntimeError("The bridge was stopped")
        job.done.set()


def run(func, timeout=900.0):
    """Run ``func`` on the main thread and return its result."""
    if threading.get_ident() == _state["main_thread"]:
        return func()
    if not _state["running"]:
        raise RuntimeError("The bridge is not running")
    job = _Job(func)
    _jobs.put(job)
    if not job.done.wait(timeout):
        job.cancelled = True
        raise TimeoutError("Blender did not answer within %d seconds" % int(timeout))
    if job.error is not None:
        raise job.error
    return job.value
