"""
Should emit:
B022 - on line 23
B028 - on line 21
B034 - on line 26
"""

# warnings.warn, contextlib.suppress and re.sub assigned to another name at
# module level are still the originals.
import contextlib
import re
import warnings

import mylib

w = warnings.warn
sup = contextlib.suppress
rs = re.sub
mw = mylib.warn

w("test", DeprecationWarning)  # B028: 0
mw("test", DeprecationWarning)
with sup():  # B022: 0
    pass

rs("a", "b", "c", 1)  # B034: 18, "sub", "count"
w("test", DeprecationWarning, stacklevel=2)
