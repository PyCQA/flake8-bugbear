import itertools

# A starred argument may unpack to multiple iterables.
_ = map(pow, *rows)  # B912: 4
_ = map(pow, xs, *others)  # B912: 4
_ = map(*args)  # B912: 4
_ = map(pow, *[xs, ys])  # B912: 4

# Explicit strict= and a single ordinary iterable still do not warn.
_ = map(pow, *rows, strict=True)
_ = map(pow, xs, *others, strict=False)
_ = map(*args, **{"strict": True})
_ = map(str, xs)
_ = map(str, *[xs])
_ = map(*[str, xs])
_ = map(str, xs, *())
_ = map(pow, *[xs, itertools.count()])
_ = map(pow, *rows, itertools.count())
