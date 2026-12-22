"""Runs work on the host application's main thread.

RLPy is not safe to call from the HTTP server's worker threads, so every tool
call is queued here and executed by an RPyTimer callback, which the host
application fires on its main (UI) thread.
"""

import queue
import threading

import RLPy

_TICK_MS = 25
_JOBS_PER_TICK = 8

_jobs = queue.Queue()
_timer = None
_callback = None
_main_thread_id = None
_tick_hooks = []


class _Job(object):
    def __init__(self, func):
        self.func = func
        self.done = threading.Event()
        self.cancelled = False
        self.value = None
        self.error = None


class _Tick(RLPy.RPyTimerCallback):
    def __init__(self):
        RLPy.RPyTimerCallback.__init__(self)

    def Timeout(self):
        global _main_thread_id
        _main_thread_id = threading.get_ident()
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
        for hook in list(_tick_hooks):
            try:
                hook()
            except Exception as problem:
                print("nomaddevs-anim-bridge tick hook failed: %s" % problem)


def start():
    """Start the pump. Must be called on the main thread."""
    global _timer, _callback, _main_thread_id
    if _timer is not None:
        return
    _main_thread_id = threading.get_ident()
    _callback = _Tick()
    _timer = RLPy.RPyTimer()
    _timer.SetInterval(_TICK_MS)
    _timer.SetSingleShot(False)
    _timer.RegisterPyTimerCallback(_callback)
    _timer.Start()


def stop():
    global _timer, _callback
    if _timer is None:
        return
    _timer.Stop()
    _timer.UnregisterPyTimerCallback()
    _timer = None
    _callback = None
    # Release anything still waiting.
    while True:
        try:
            job = _jobs.get_nowait()
        except queue.Empty:
            break
        job.error = RuntimeError("The bridge was stopped")
        job.done.set()


def add_tick_hook(func):
    if func not in _tick_hooks:
        _tick_hooks.append(func)


def remove_tick_hook(func):
    if func in _tick_hooks:
        _tick_hooks.remove(func)


def run(func, timeout=300.0):
    """Run ``func`` on the main thread and return its result."""
    if threading.get_ident() == _main_thread_id:
        return func()
    if _timer is None:
        raise RuntimeError("The bridge is not running")
    job = _Job(func)
    _jobs.put(job)
    if not job.done.wait(timeout):
        job.cancelled = True
        raise TimeoutError("The application did not answer within %d seconds" % int(timeout))
    if job.error is not None:
        raise job.error
    return job.value
