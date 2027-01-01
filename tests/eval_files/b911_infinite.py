import itertools
from itertools import batched, count, repeat

# every batch of an infinite iterator is complete, `strict=` makes no difference
batched(count(), 2)
batched(iterable=count(1), n=2)
itertools.batched(itertools.cycle("abc"), 2)
itertools.batched(itertools.repeat(1), n=2)
itertools.batched(n=2, iterable=repeat(1, times=None))

itertools.batched(itertools.repeat(1, 5), 2)  # B911: 0
itertools.batched(iterable=repeat(1, times=5), n=2)  # B911: 0
batched(range(3), n=count())  # B911: 0
batched(*count())  # B911: 0
batched(repeat(*args), 2)  # B911: 0
