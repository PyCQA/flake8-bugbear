import functools
from functools import lru_cache as lru


class Service:
    @functools.lru_cache(maxsize=0, typed=True)
    def lookup(self, key): ...

    @lru(0)
    def data(self): ...

    # functools treats a negative maxsize as zero.
    @lru(maxsize=-1)
    def items(self): ...

    @lru(1)  # B019: 5
    def latest(self): ...

    @lru(maxsize=None)  # B019: 5
    def everything(self): ...

    @lru(maxsize=limit)  # B019: 5
    def configurable(self): ...

    @lru(0)
    @functools.cache  # B019: 5
    def stacked(self): ...
