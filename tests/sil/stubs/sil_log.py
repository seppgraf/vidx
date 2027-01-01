import json
import os
import time


def log(kind, **data):
    """Append one record. A single write in append mode is safe across both processes."""
    line = json.dumps({"kind": kind, "time": time.monotonic(), **data}) + "\n"
    fd = os.open(os.environ["VIDX_SIL_LOG"], os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    try:
        os.write(fd, line.encode())
    finally:
        os.close(fd)
