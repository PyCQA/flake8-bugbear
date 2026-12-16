"""
Should emit:
B028 - on line 16
"""

import warnings
from warnings import warn


def warn(message, category=UserWarning):
    warnings.warn(message, category, stacklevel=2)


warn("test", DeprecationWarning)

warnings.warn("test", DeprecationWarning)  # B028: 0
