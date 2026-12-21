import functools as ft
from functools import cache as memoize
from functools import lru_cache as lru

import async_lru as al
from async_lru import alru_cache as async_memoize


class Service:
    @ft.cache  # B019: 5
    def data(self): ...

    @lru(maxsize=32)  # B019: 5
    def lookup(self, key): ...

    @al.alru_cache()  # B019: 5
    async def fetch(self, url): ...

    @async_memoize  # B019: 5
    async def items(self): ...

    @memoize  # B019: 5
    def process(self, memoize): ...

    @staticmethod
    @memoize
    def shared(): ...


def build(cache):
    class Custom:
        @cache
        def data(self): ...

    return Custom
