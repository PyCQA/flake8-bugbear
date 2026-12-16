"""
Should emit:
B022 - on line 18
"""

import contextlib
from contextlib import suppress


@contextlib.contextmanager
def suppress():
    yield


with suppress():
    pass

with contextlib.suppress():  # B022: 0
    pass
