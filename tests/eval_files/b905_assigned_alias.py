"""
Should emit:
B905 - on lines 21, 22
"""

# count(), cycle() and repeat() assigned to another name at module level are
# infinite.
import itertools

import mylib

c = itertools.count
cyc = itertools.cycle
rep: object = itertools.repeat
mc = mylib.count

_ = zip([1, 2, 3], c())
_ = zip([1, 2, 3], cyc("ABCDEF"))
_ = zip([1, 2, 3], rep(1))

_ = zip([1, 2, 3], rep(1, 1))  # B905: 4
_ = zip([1, 2, 3], mc())  # B905: 4
