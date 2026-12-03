"""
Should emit:
B022 - on lines 12, 15, 18, 25, 34
"""

import contextlib as cl
from contextlib import suppress
from contextlib import suppress as sup

from other import suppress as other_sup

with cl.suppress():  # B022: 0
    pass

with suppress():  # B022: 0
    pass

with sup():  # B022: 0
    pass


def local_import():
    from contextlib import suppress as local_sup

    with local_sup():  # B022: 4
        pass


class Container:
    def suppress(self):
        return cl.suppress(ValueError)


with suppress():  # B022: 0
    pass

with suppress(ValueError):
    pass

with cl.suppress(ValueError):
    pass

with other_sup():
    pass


def shadowed_param(suppress):
    with suppress():
        pass


def shadowed_local(cm):
    suppress = cm
    with suppress():
        pass


def shadowed_vararg(*suppress):
    with suppress():
        pass


class DirectClassScope:
    suppress = other_sup
    with suppress():
        pass

