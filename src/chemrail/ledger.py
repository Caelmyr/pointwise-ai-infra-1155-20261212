from contextlib import contextmanager
import sqlite3

from .bench import api as bench
from .draws import api as draws
from .recipe import api as recipe
from .sampling import api as sampling
from .stock import api as stock


@contextmanager
def connect(path):
    handle = sqlite3.connect(path, isolation_level=None, timeout=5)
    try:
        handle.row_factory = sqlite3.Row
        handle.execute('PRAGMA foreign_keys = ON')
        for module in (stock, sampling, recipe, bench, draws):
            handle.executescript(module.DDL)
        yield handle
    finally:
        handle.close()
