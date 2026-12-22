import gc
import statistics
import time
import tracemalloc


def measure(fn, arg, reps=7, warmup=1):
    samples = []
    for rep in range(warmup + reps):
        # Collect, then disable GC so it cannot run inside the timed region.
        gc.collect()
        gc.disable()
        try:
            t0 = time.perf_counter_ns()
            fn(arg)
            t1 = time.perf_counter_ns()
        finally:
            gc.enable()
        samples.append(t1 - t0)
    return samples[:warmup], samples[warmup:]


def median_ns(samples):
    return statistics.median(samples)


def peak_bytes(fn, arg):
    gc.collect()
    tracemalloc.start()
    try:
        fn(arg)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
