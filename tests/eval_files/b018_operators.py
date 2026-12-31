"""
Should emit:
B018 - on lines 10-21, 60-65
"""


def arithmetic(a, b, c, d):
    # meant as the continuation of the line above (#452)
    result = a * b
    +c * d  # B018: 4, "BinOp"
    a + 1  # B018: 4, "BinOp"
    a - b  # B018: 4, "BinOp"
    a / b  # B018: 4, "BinOp"
    a // b  # B018: 4, "BinOp"
    a % b  # B018: 4, "BinOp"
    a**b  # B018: 4, "BinOp"
    -1  # B018: 4, "UnaryOp"
    -a  # B018: 4, "UnaryOp"
    +a  # B018: 4, "UnaryOp"
    ~a  # B018: 4, "UnaryOp"
    not a  # B018: 4, "UnaryOp"
    return result


def overloaded_operators(task1, task2, matrix):
    # shifts, bitwise operators and `@` are overloaded for their side effects,
    # e.g. Airflow's `task1 >> task2`
    task1 >> task2
    task1 << task2
    task1 | task2
    task1 & task2
    task1 ^ task2
    matrix @ matrix
    task1 + (task2 >> task1)


def side_effects(a, f):
    # an operand that calls, yields or assigns is not useless
    f() + 1
    -f()
    (x := a) + 1
    (yield a) + 1


async def awaits(a):
    (await a) + 1


def expected_to_raise(a, raises):
    # directly in a `try` or `with` block, an operation may be run to see it raise
    with raises(TypeError):
        a + "x"
    try:
        -a
    except TypeError:
        pass


def boolean_operations(a, b, c, d):
    a and b  # B018: 4, "BoolOp"
    a == b and c == d  # B018: 4, "BoolOp"
    a or b == 1 or None  # B018: 4, "BoolOp"
    a.x == b and a["y"] == c  # B018: 4, "BoolOp"
    not a and b  # B018: 4, "BoolOp"
    (a or b) and not (c and d)  # B018: 4, "BoolOp"


def boolean_side_effects(a, b, c, f):
    a and f()
    a or f()
    a and (x := b)
    a or (yield b)
    a and (b >> c)
    a and b == f()


def conditional_access(debug, cache, obj):
    # an attribute or item may run a getter, as in `obj.attr` on its own
    debug and obj.attr
    obj.attr and debug
    cache or obj["key"]
    debug and (cache or obj.attr)
    (cache and obj["key"]) or debug
    debug and not (cache or obj["key"])
    debug and not obj.attr
    debug and (obj.attr or cache)
    debug and (obj.attr if cache else None)
    debug and (obj["key"],)
    debug and +obj.attr
    debug and (obj["key"] + 0)
    # a comprehension runs its loop, and a generator expression calls `iter()`
    debug and [item for item in obj]
    debug and (item for item in obj)
    debug and [item for item in obj] != []


async def boolean_awaits(a, b):
    a and (await b)


def boolean_expected_to_raise(a, b, raises):
    with raises(TypeError):
        a and b < "x"
    try:
        a or b < "x"
    except TypeError:
        pass
