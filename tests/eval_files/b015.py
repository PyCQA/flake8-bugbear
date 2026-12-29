"""
Unused comparisons are flagged except inside exception/warning assertions.
Expected diagnostics are marked inline.
"""

import contextlib
from contextlib import suppress
from contextlib import suppress as skip_errors

assert 1 == 1

1 == 1  # B015: 0

assert 1 in (1, 2)

1 in (1, 2)  # B015: 0


if 1 == 2:
    pass


def test():
    assert 1 in (1, 2)

    1 in (1, 2)  # B015: 4


data = [x for x in [1, 2, 3] if x in (1, 2)]


class TestClass:
    1 == 1  # B015: 4


# Comparisons can intentionally raise or warn through overloaded operators.
with pytest.raises(TypeError):
    a == b

with raises(TypeError):
    a != b

with self.assertRaises(TypeError):
    a < b

with self.assertRaisesRegex(TypeError, "unsupported"):
    a in b

with self.assertRaisesRegexp(TypeError, "unsupported"):
    a not in b

with pytest.warns(UserWarning):
    a == b

with self.assertWarns(UserWarning):
    a == b

with self.assertWarnsRegex(UserWarning, "deprecated"):
    a == b

with warns(UserWarning):
    a == b

# Check all context managers and nested control flow.
with unrelated(), pytest.raises(TypeError):
    a == b

with pytest.raises(TypeError):
    if condition:
        a == b

# Defining a function does not execute the comparison inside it.
with pytest.raises(TypeError):

    def nested():
        a == b  # B015: 8


with pytest.raises(TypeError):

    async def nested_async():
        a == b  # B015: 8


# Do not suppress unrelated context managers or comparisons after the block.
with unrelated():
    a == b  # B015: 4

with other.raises(TypeError):
    a == b  # B015: 4

with pytest.fixture():
    a == b  # B015: 4

with raises:
    a == b  # B015: 4

a == b  # B015: 0

# An ordering or membership test may be run only to see it raise.
try:
    a < b
except TypeError:
    pass

try:
    a not in b
except TypeError:
    pass

try:
    a == b < c
except TypeError:
    pass

# An equality test there is more likely to be a mistyped assignment.
try:
    a == int(b)  # B015: 4
except ValueError:
    pass

# Nothing catches the error here, or the comparison isn't directly in the body.
try:
    a < b  # B015: 4
finally:
    pass

try:
    if condition:
        a < b  # B015: 8
except TypeError:
    a < b  # B015: 4
else:
    a < b  # B015: 4
finally:
    a < b  # B015: 4

# contextlib.suppress() is a shorter way to write such a try.
with contextlib.suppress(TypeError):
    a < b

with suppress(TypeError, ValueError):
    a not in b

with unrelated(), skip_errors(TypeError):
    a == b < c


def is_orderable(value):
    with suppress(TypeError):
        value < value
        return True
    return False


with suppress(TypeError):
    a == b  # B015: 4

with suppress():  # B022: 0
    a < b  # B015: 4

with suppress(TypeError):
    if condition:
        a < b  # B015: 8

with other.suppress(TypeError):
    a < b  # B015: 4

with suppress:
    a < b  # B015: 4


def suppress_is_a_parameter(suppress):
    with suppress(TypeError):
        a < b  # B015: 8
