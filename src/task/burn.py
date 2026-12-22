import json
import multiprocessing as mp
import os
import sys
import time


def spin(deadline_ns, queue):
    start = time.time_ns()
    ops = 0
    x = 1.0
    # Burn until the booked finish; a late start shortens the run, never moves the finish.
    while time.time_ns() < deadline_ns:
        for _ in range(5000):
            x = (x * 1.000001 + 1.0) % 1000.0
        ops += 5000
    queue.put((start, time.time_ns(), ops))


def main():
    deadline_ns = int(os.environ["DEADLINE_NS"])
    workers = len(os.sched_getaffinity(0))
    ctx = mp.get_context("fork")
    queue = ctx.Queue()
    procs = [ctx.Process(target=spin, args=(deadline_ns, queue)) for _ in range(workers)]
    for p in procs:
        p.start()
    results = [queue.get() for _ in procs]
    for p in procs:
        p.join()
    print(json.dumps({
        "start_ns": min(r[0] for r in results),
        "stop_ns": max(r[1] for r in results),
        "ops": sum(r[2] for r in results),
        "workers": workers,
        "deadline_ns": deadline_ns,
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
