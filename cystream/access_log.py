"""Compressed access logging scoped to the streaming web router."""

import gzip
import logging
import zlib
from contextlib import contextmanager


class GzipAccessHandler(logging.StreamHandler):
    def __init__(self, path):
        super().__init__(gzip.open(path, "at", encoding="utf-8"))
        self.setFormatter(logging.Formatter("%(asctime)s %(message)s"))

    def flush(self):
        super().flush()
        self.stream.buffer.flush(zlib_mode=zlib.Z_SYNC_FLUSH)

    def close(self):
        super().close()
        self.stream.close()


@contextmanager
def access_log(drive):
    access = logging.getLogger("uvicorn.access")
    previous = access.level, access.propagate
    handler = None
    try:
        access.setLevel(logging.INFO)
        access.propagate = False
        path = drive.path("uvicorn_access.log.gz") if drive is not None else None
        if path is not None:
            handler = GzipAccessHandler(path)
            access.addHandler(handler)
        yield
    finally:
        if handler is not None:
            access.removeHandler(handler)
            handler.close()
        access.setLevel(previous[0])
        access.propagate = previous[1]
