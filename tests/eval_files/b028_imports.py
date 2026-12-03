"""
Should emit:
B028 - on lines 12, 13, 14, 20, 29, 50, 56
"""

import warnings as w
from warnings import warn
from warnings import warn as _warn

from other import warn as other_warn

w.warn("test", DeprecationWarning)  # B028: 0
warn("test", DeprecationWarning)  # B028: 0
_warn("test", DeprecationWarning)  # B028: 0


def local_import():
    from warnings import warn as local_warn

    local_warn("test", DeprecationWarning)  # B028: 4


class Logger:
    def warn(self, message):
        return message


# Method in a class body does not shadow the module-level import.
warn("test", DeprecationWarning)  # B028: 0

warn("test", DeprecationWarning, stacklevel=2)
w.warn("test", DeprecationWarning, stacklevel=2)
other_warn("test", DeprecationWarning)


def shadowed_param(warn):
    warn("test", DeprecationWarning)


def shadowed_local(fn):
    warn = fn
    warn("test", DeprecationWarning)


def shadowed_kwarg(**warn):
    warn("test", DeprecationWarning)


def bare_annotation_does_not_shadow():
    warn: object
    warn("test", DeprecationWarning)  # B028: 4


def global_decl_keeps_module_binding():
    global warn
    warn("test", DeprecationWarning)  # B028: 4

