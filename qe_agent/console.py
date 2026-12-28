"""Plain-ASCII console output (safe for Windows terminals)."""


def info(msg=""):
    print(msg, flush=True)


def step(n, total, title):
    print(f"\n[{n}/{total}] {title}", flush=True)


def ok(msg):
    print(f"   OK  {msg}", flush=True)


def warn(msg):
    print(f"   !!  {msg}", flush=True)


def fail(msg):
    print(f"   XX  {msg}", flush=True)
