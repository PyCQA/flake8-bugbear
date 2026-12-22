from builtins import zip as pair
from itertools import count

_ = pair(xs, ys)  # B905: 4
_ = pair(xs, ys, strict=True)
_ = pair(xs, count())


def use_custom_pair(pair):
    return pair(xs, ys)
