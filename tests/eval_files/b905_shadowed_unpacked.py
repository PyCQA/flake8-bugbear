"""
Should emit:
B910 - on line 18
"""

# zip and map bound by unpacking at module level are not the builtins.
import builtins
import functools
from collections import defaultdict

zip, map = functools.partial(builtins.zip, strict=True), functools.partial(
    builtins.map, strict=True
)
_ = zip("a", "bc")
_ = map(max, "a", "bc")

# defaultdict() is still collections.defaultdict
_ = defaultdict(int)  # B910: 4
