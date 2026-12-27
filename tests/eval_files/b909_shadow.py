# A later binding does not affect an earlier call at module scope.
for item in items:
    items = set(items)
    items.remove(item)

set = lambda values: values

# A function with a builtin's name may return the original iterable.
list = lambda values: values

for item in items:
    items = list(items)
    items.remove(item)  # B909: 4

from builtins import list


def shadowed_parameter(items, sorted):
    for item in items:
        items = sorted(items)
        items.remove(item)  # B909: 8


def restored_builtin(items):
    from builtins import set

    for item in items:
        items = set(items)
        items.remove(item)


iter = list
for item in iter(items):
    items.remove(item)

from builtins import iter

enumerate = lambda values: list(values)
for item in iter(enumerate(items)):
    items.remove(item)

from builtins import enumerate
