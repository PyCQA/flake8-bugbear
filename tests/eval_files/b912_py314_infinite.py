import itertools
from itertools import count, repeat

# infinite iterators, `strict=True` would always raise
_ = map(pow, xs, itertools.count())
_ = map(pow, itertools.cycle("ab"), xs)
_ = map(pow, xs, count(1))
_ = map(pow, xs, repeat(2))
_ = map(pow, xs, itertools.repeat(2, times=None))
_ = map(pow, xs, itertools.repeat(2, 5))  # B912: 4
_ = map(pow, xs, itertools.repeat(*args))  # B912: 4
_ = map(itertools.count(), xs, ys)  # B912: 4
