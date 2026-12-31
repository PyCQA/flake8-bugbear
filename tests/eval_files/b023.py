"""
Should emit:
B023 - on lines 12, 13, 16, 28, 29, 30, 31, 40, 42, 50, 51, 52, 53, 61, 68.
"""

from functools import reduce

functions = []
z = 0
for x in range(3):
    y = x + 1
    # Subject to late-binding problems
    functions.append(lambda: x)  # B023: 29, "x"
    functions.append(lambda: y)  # not just the loop var  # B023: 29, "y"

    def f_bad_1():
        return x  # B023: 15, "x"

    # Actually OK
    functions.append(lambda x: x * 2)
    functions.append(lambda x=x: x)
    functions.append(lambda: z)  # OK because not assigned in the loop

    def f_ok_1(x):
        return x * 2


def check_inside_functions_too():
    ls = [lambda: x for x in range(2)]  # error  # B023: 18, "x"
    st = {lambda: x for x in range(2)}  # error  # B023: 18, "x"
    gn = (lambda: x for x in range(2))  # error  # B023: 18, "x"
    dt = {x: lambda: x for x in range(2)}  # error  # B023: 21, "x"


async def pointless_async_iterable():
    yield 1


async def container_for_problems():
    async for x in pointless_async_iterable():
        functions.append(lambda: x)  # error  # B023: 33, "x"

    [lambda: x async for x in pointless_async_iterable()]  # error  # B023: 13, "x"


a = 10
b = 0
while True:
    a = a_ = a - 1
    b += 1
    functions.append(lambda: a)  # error  # B023: 29, "a"
    functions.append(lambda: a_)  # error  # B023: 29, "a_"
    functions.append(lambda: b)  # error  # B023: 29, "b"
    functions.append(lambda: c)  # error, but not a name error due to late binding  # B023: 29, "c"
    c: bool = a > 3
    if not c:
        break

# Assignment expressions can rebind a captured name on every iteration.
while chunk := stream.read(1024):
    functions.append(lambda: chunk)  # B023: 29, "chunk"
    functions.append(lambda chunk=chunk: chunk)

for line in lines:
    if match := pattern.search(line):
        functions.append(lambda: match.group())  # B023: 33, "match"
        functions.append(lambda match=match: match.group())

# The iterable is evaluated only once, before the loop starts.
for _ in (items := get_items()):
    functions.append(lambda: items)

# A walrus in a nested function or class binds its own local.
local = None
label = None
for _ in range(2):
    functions.append(lambda: (local := get_item()))
    functions.append(lambda: local)

    class Row:
        value = (label := get_label())

    functions.append(lambda: label)

# Nested loops should not duplicate reports
for j in range(2):
    for k in range(3):
        lambda: j * k  # error  # B018: 8, "Lambda"  # B023: 16, "j"  # B023: 20, "k"


for j, k, l in [(1, 2, 3)]:

    def f():
        j = None  # OK because it's an assignment
        [l for k in range(2)]  # error for l, not for k  # B023: 9, "l"

        assert a and functions

    a.attribute = 1  # modifying an attribute doesn't make it a loop variable
    functions[0] = lambda: None  # same for an element

for var in range(2):

    def explicit_capture(captured=var):
        return captured


# `query` is defined in the function, so also defining it in the loop should be OK.
for name in ["a", "b"]:
    query = name

    def myfunc(x):
        query = x
        query_post = x
        _ = query
        _ = query_post

    query_post = name  # in case iteration order matters


# Bug here because two dict comprehensions reference `name`, one of which is inside
# the lambda.  This should be totally fine, of course.
_ = {
    k: v
    for k, v in reduce(
        lambda data, event: merge_mappings(
            [data, {name: f(caches, data, event) for name, f in xx}]
        ),
        events,
        {name: getattr(group, name) for name in yy},
    ).items()
    if k in backfill_fields
}


# OK to define lambdas if they're immediately consumed, typically as the `key=`
# argument or in a consumed `filter()` (even if a comprehension is better style)
for x in range(2):
    # It's not a complete get-out-of-linting-free construct - these should fail:
    _ = min([None, lambda: x], key=repr)  # B023: 27, "x"
    _ = sorted([None, lambda: x], key=repr)  # B023: 30, "x"
    _ = any(filter(bool, [None, lambda: x]))  # B023: 40, "x"
    _ = list(filter(bool, [None, lambda: x]))  # B023: 41, "x"
    _ = all(reduce(bool, [None, lambda: x]))  # B023: 40, "x"

    # But all these ones should be OK:
    _ = min(range(3), key=lambda y: x * y)
    _ = max(range(3), key=lambda y: x * y)
    _ = sorted(range(3), key=lambda y: x * y)

    _ = any(map(lambda y: x < y, range(3)))
    _ = all(map(lambda y: x < y, range(3)))
    _ = set(map(lambda y: x < y, range(3)))
    _ = list(map(lambda y: x < y, range(3)))
    _ = tuple(map(lambda y: x < y, range(3)))
    _ = sorted(map(lambda y: x < y, range(3)))
    _ = frozenset(map(lambda y: x < y, range(3)))

    _ = any(filter(lambda y: x < y, range(3)))
    _ = all(filter(lambda y: x < y, range(3)))
    _ = set(filter(lambda y: x < y, range(3)))
    _ = list(filter(lambda y: x < y, range(3)))
    _ = tuple(filter(lambda y: x < y, range(3)))
    _ = sorted(filter(lambda y: x < y, range(3)))
    _ = frozenset(filter(lambda y: x < y, range(3)))

    _ = any(reduce(lambda y: x | y, range(3)))
    _ = all(reduce(lambda y: x | y, range(3)))
    _ = set(reduce(lambda y: x | y, range(3)))
    _ = list(reduce(lambda y: x | y, range(3)))
    _ = tuple(reduce(lambda y: x | y, range(3)))
    _ = sorted(reduce(lambda y: x | y, range(3)))
    _ = frozenset(reduce(lambda y: x | y, range(3)))

    import functools

    _ = any(functools.reduce(lambda y: x | y, range(3)))
    _ = all(functools.reduce(lambda y: x | y, range(3)))
    _ = set(functools.reduce(lambda y: x | y, range(3)))
    _ = list(functools.reduce(lambda y: x | y, range(3)))
    _ = tuple(functools.reduce(lambda y: x | y, range(3)))
    _ = sorted(functools.reduce(lambda y: x | y, range(3)))
    _ = frozenset(functools.reduce(lambda y: x | y, range(3)))


# OK because the lambda which references a loop variable is defined in a `return`
# statement, and after we return the loop variable can't be redefined.
# In principle we could do something fancy with `break`, but it's not worth it.
def iter_f(names):
    for name in names:
        if exists(name):
            return lambda: name if exists(name) else None

        if foo(name):
            return [lambda: name]  # known false alarm  # B023: 28, "name"

        if False:
            return [lambda: i for i in range(3)]  # error  # B023: 28, "i"

# OK because the function is only ever *called* inside the loop body, so it can
# never outlive the iteration in which its free variables were assigned.
# https://github.com/PyCQA/flake8-bugbear/issues/468
for _ in range(10):
    foo = []

    def immediately_called():
        foo.append(42)

    immediately_called()


# still an error: the function escapes the iteration even though it is also called
for _ in range(10):
    bar = []

    def called_and_escapes():
        bar.append(42)  # B023: 8, "bar"

    called_and_escapes()
    functions.append(called_and_escapes)


# still an error: a decorator can stash the original function somewhere
for _ in range(10):
    baz = []

    @some_decorator
    def decorated():
        baz.append(42)  # B023: 8, "baz"

    decorated()


# still an error: the call happens whenever the *outer* function runs, which may
# be long after the loop finished
for _ in range(10):
    qux = []

    def target():
        qux.append(42)  # B023: 8, "qux"

    # (`target` itself is not reported: `_get_assigned_names` does not treat a
    # `def` as an assignment -- pre-existing behaviour, unrelated to this fix)
    def wrapper():
        target()

    functions.append(wrapper)


# still an error: the function is also called after the loop, so the binding it
# closes over is whatever the last iteration left behind
for _ in range(10):
    quux = []

    def called_after_the_loop():
        quux.append(42)  # B023: 8, "quux"

    called_after_the_loop()

called_after_the_loop()

# still an error: calling an `async def` only builds a coroutine, so the body --
# and with it the read of the loop variable -- runs whenever it is awaited
for _ in range(10):
    corge = []

    async def awaited_later():
        corge.append(42)  # B023: 8, "corge"

    awaited_later()


# still an error: calling a generator function only builds a generator
for _ in range(10):
    grault = []

    def iterated_later():
        yield grault  # B023: 14, "grault"

    iterated_later()


# Calling the function now doesn't run the generator it returns (#844).
def saved_generators(rates, values):
    batches = []
    filtered = {}
    for rate in rates:

        def convert(values):
            return (rate * x for x in values)  # B023: 20, "rate"

        batches.append(convert(values))

        def inner_loop():
            return (rate * x for x in values)  # B023: 20, "rate"

        for _ in values:
            batches.append(inner_loop())
            break  # only leaves the inner loop

        def above_rate():
            return (x for x in values if x > rate)  # B023: 45, "rate"

        batches.append(list(above_rate()))
        filtered[rate] = above_rate()
        if rate > 0:
            continue
        else:
            break

    return batches, filtered


def eager_or_bound_generators(rates, values):
    batches = []
    for rate in rates:

        def consumed():
            return (rate * x for x in values)

        batches.append(list(consumed()))
        batches.extend(consumed())
        batches[:] = consumed()

        def bound(rate=rate):
            return (rate * x for x in values)

        batches.append(bound())

        # The first iterable is evaluated when the generator is created.
        def first_iterable():
            return (x for x in range(rate))

        batches.append(first_iterable())

    return batches


# The same goes for a lambda that the function returns.
def saved_lambdas(rates):
    scales, by_rate = [], {}
    for rate in rates:

        def scale():
            return lambda x: rate * x  # B023: 29, "rate"

        scales.append(scale())

        def negative():
            return lambda x: -rate * x  # B023: 30, "rate"

        by_rate[rate] = negative()

        if rate > 1:

            def nested():
                return lambda: rate  # B023: 31, "rate"

            scales.append(nested())

    return scales, by_rate


def called_or_bound_lambdas(rates):
    scales = []
    for rate in rates:

        def called():
            return lambda x: rate * x

        scales.append(called()(2))
        double = called()
        print(double(2))

        def bound(rate=rate):
            return lambda x: rate * x

        scales.append(bound())

        def lambda_default():
            return lambda x, rate=rate: rate * x

        scales.append(lambda_default())

        in_this_iteration = []

        def read_now():
            return lambda x: rate * x

        in_this_iteration.append(read_now())
        print([scale(2) for scale in in_this_iteration])

    for limit in rates:

        def before_break():
            return lambda x: x < limit

        scales.append(before_break())
        break

    return scales


# These loops cannot rebind their variables after the generator is saved.
def stop_after_saving(rates, values, done):
    batches = []
    for rate in rates:

        def before_break():
            return (x * rate for x in values)

        batches.append(before_break())
        break

    for factor in rates:

        def before_either_exit():
            return (x * factor for x in values)

        if factor < 0:
            batches.append(before_either_exit())
            break
        if factor == 0:
            batches.append(before_either_exit())
            return batches

        batches.append(before_either_exit())
        if done:
            break
        else:
            return batches

    for limit in rates:

        def before_return():
            return (x * limit for x in values)

        batches.append(before_return())
        return batches


# Both containers are read before the next iteration rebinds the variable.
def read_in_the_same_iteration(rates, values):
    totals = []
    for rate in rates:
        row = []
        by_rate = {}

        def convert():
            return (rate * x for x in values)

        row.append(convert())
        by_rate[rate] = convert()
        totals.append([sum(batch) for batch in row])
        totals.append(sum(by_rate[rate]))
    return totals


# The loop still ends when the store isn't right above the exit.
def exit_further_down(rates, values):
    first, second = [], []
    for rate in rates:

        def convert():
            return (rate * x for x in values)

        first.append(convert())
        if values:
            second.append(convert())
        print("done")
        break
    return first, second


def continue_between_stores(rates, values):
    out = []
    for rate in rates:

        def before_continue():
            # The generator's target doesn't rebind the outer container.
            return (rate * out for out in values)  # B023: 20, "rate"

        def after_continue():
            return (rate * x for x in values)

        out.append(before_continue())
        if not rate:
            continue
        out.append(after_continue())
        break
    return out


# still an error: a call above the `def` invokes the binding the previous
# iteration left behind
for _ in range(10):
    waldo = []

    called_above_the_def()

    def called_above_the_def():
        waldo.append(42)  # B023: 8, "waldo"


# still an error: the `else` suite runs once the loop is over
for _ in range(10):
    garply = []

    def called_in_the_else_suite():
        garply.append(42)  # B023: 8, "garply"
else:
    called_in_the_else_suite()


# an immediately-invoked lambda finishes before the iteration does
for _ in range(10):
    hoge = []
    (lambda: hoge.append(42))()


# still an error: calling a lambda that yields only builds a generator
for _ in range(10):
    piyo = []
    (lambda: (yield piyo))()  # B023: 20, "piyo"


# still an error: the generator expression runs after the lambda returns
for _ in range(10):
    fuga = []
    (lambda: (fuga for _ in range(2)))()  # B023: 14, "fuga"


# still an error: the returned lambda outlives the iteration
for _ in range(10):
    bar = []
    (lambda: (lambda: bar))()  # B023: 22, "bar"


# a nested function sees the enclosing function's parameter or local, not the loop's
for name in ["a", "b"]:
    original = getattr(object, name)

    def make_patched(original):
        def patched(*args):
            return original(*args)

        return patched

    def make_logged(label):
        prefix = label.upper()

        def logged():
            print(prefix)

        return logged

    def make_lambda(original):
        return [lambda: original]

    setattr(object, name, make_patched(original))

hashers = {name: (lambda name: lambda data: name + data)(name) for name in ["a", "b"]}


# still an error: the enclosing function doesn't bind the loop variable
for name in ["a", "b"]:
    original = getattr(object, name)

    def make_wrapper(func):
        def wrapper(*args):
            return func(original, *args)  # B023: 24, "original"

        return wrapper


# still an error: a local of a sibling function doesn't bind the loop variable
for x in range(3):

    def outer():
        def helper():
            x = 1
            return x

        def inner():
            return x  # B023: 19, "x"

        return inner


# still an error: a comprehension target doesn't bind it in the enclosing function
for x in range(3):

    def outer_comp():
        squares = [x * x for x in range(2)]

        def inner():
            return x, squares  # B023: 19, "x"

        return inner


# a parameter of a function nested in the loop's function is not the loop variable
for x in range(3):

    def make_identity():
        return lambda x: x

    def make_inner():
        def inner(x):
            return x

        return inner

    def make_variadic():
        return lambda *x, **kw: (x, kw)

    def make_keyword_only():
        return lambda a, *, x: (a, x)

    def make_comprehension():
        return [lambda x: x for _ in range(2)]


# still an error: only the nested function's own body sees its parameters
for x in range(3):

    def make_default():
        return lambda a=x: a  # B023: 24, "x"

    def make_other():
        return lambda y: x + y  # B023: 25, "x"

    def make_outside():
        inner = lambda x: x
        return inner, x  # B023: 22, "x"


def unpacked_comprehensions(rows):
    [lambda: k for [k, v] in rows]  # B023: 13, "k"
    [lambda: rest for k, *rest in rows]  # B023: 13, "rest"
    [lambda k=k: k for [k, v] in rows]


# names bound by `with ... as` are rebound on each iteration
for path in ():
    with open(path) as handle:
        functions.append(lambda: handle)  # B023: 33, "handle"

    with open(path) as (first, second):
        functions.append(lambda: first + second)  # B023: 33, "first"# B023: 41, "second"


async def async_with_in_loop(paths):
    for path in paths:
        async with open(path) as stream:
            functions.append(lambda: stream)  # B023: 37, "stream"

        async with open(path) as stream:

            def read_stream():
                return stream

            read_stream()


# names captured by match patterns are rebound on each iteration
for value in ():
    match value:
        case [head, *tail]:
            functions.append(lambda: head)  # B023: 37, "head"
            functions.append(lambda: tail)  # B023: 37, "tail"
        case {"k": 1, **others}:
            functions.append(lambda: others)  # B023: 37, "others"
        case int() as number:
            functions.append(lambda: number)  # B023: 37, "number"
            functions.append(lambda number=number: number)


# a capture inside the nested function is local to it
for value in ():
    match value:
        case [item]:
            pass

    def capture_again(other):
        match other:
            case [item]:
                return item

    def capture_outer(other):
        match other:
            case [item]:
                functions.append(lambda: item)

    functions.append(capture_again)
    functions.append(capture_outer)


# a function that is only called inside the `with` block cannot escape
for path in ():
    with open(path) as handle:

        def read_handle():
            return handle

        read_handle()

    with open(path) as outer:
        with open(path) as inner_handle:

            def read_both():
                return outer, inner_handle

            read_both()


# still an error: the function in the `with` block escapes the iteration
for path in ():
    with open(path) as handle:

        def read_later():
            return handle  # B023: 19, "handle"

        functions.append(read_later)


# `re.sub` and `re.subn` call the replacement before they return
import re
import re as regex
from re import sub as re_sub

for value in ():
    re.sub("a", lambda match: value, "abc")
    re.subn("a", repl=lambda match: value, string="abc")
    regex.sub("a", lambda match: value, "abc")
    re_sub("a", lambda match: value, "abc")

    # still errors: not a function from `re`, or the lambda is not called here
    registry.sub("a", lambda match: value)  # B023: 36, "value"

    def replace_later(text):
        return re.sub("a", lambda match: value, text)  # B023: 41, "value"

    functions.append(replace_later)


def itertools_consumed_in_the_iteration(limits, values, handlers):
    import itertools
    from itertools import dropwhile

    for limit in limits:
        print(list(itertools.takewhile(lambda v: v < limit, values)))
        print(next(dropwhile(lambda v: v < limit, values), None))
        print(sum(itertools.starmap(lambda a, b: a * b * limit, values)))
        print(max(itertools.accumulate(values, func=lambda a, b: a + b * limit)))

        print(list(itertools.groupby(values, lambda v: v // limit)))

        # the group that next() returns calls the key function when it is read
        handlers.append(next(itertools.groupby(values, lambda v: v // limit)))  # B023: 70, "limit"
        # the iterator can outlive the iteration
        handlers.append(itertools.takewhile(lambda v: v < limit, values))  # B023: 58, "limit"
        handlers.append(list(map(str, [lambda: limit])))  # B023: 47, "limit"
        # the lambda itself is an item of the list
        print(list(itertools.chain([lambda: limit])))  # B023: 44, "limit"


def iterator_read_by_an_inner_loop(paths, limits, values, digest):
    import itertools
    from itertools import takewhile

    for path in paths:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                digest.update(chunk)

    for limit in limits:
        for v in takewhile(lambda v: v < limit, values):
            print(v)
        print([v for v in takewhile(lambda v: v < limit, values)])
        print({v for v in itertools.dropwhile(lambda v: v < limit, values)})


def iterator_that_sees_another_value(limits, values, handlers):
    import itertools
    from itertools import takewhile

    for limit in limits:
        # the inner loop changes what the lambda reads
        for v in takewhile(lambda v: v < limit, values):  # B023: 41, "limit"
            limit = v + 1
        print([(limit := v) for v in takewhile(lambda v: v < limit, values)])  # B023: 61, "limit"

        # a generator expression runs later
        handlers.append(v for v in takewhile(lambda v: v < limit, values))  # B023: 59, "limit"
        handlers.append([v for v in takewhile(lambda v: v < limit, w)] for w in values)  # B023: 60, "limit"

        # what the iterator returns still reads the variable
        for v in itertools.starmap(lambda *a: (limit + b for b in a), values):  # B023: 47, "limit"
            handlers.append(v)
        for v in iter(lambda: lambda: limit, None):  # B023: 38, "limit"
            handlers.append(v)
        for _, group in itertools.groupby(values, lambda v: v // limit):  # B023: 65, "limit"
            handlers.append(group)

        # the iterator can outlive the iteration
        handlers.append(iter(lambda: limit, None))  # B023: 37, "limit"
        for v in (kept := takewhile(lambda v: v < limit, values)):  # B023: 50, "limit"
            print(v)
            handlers.append(kept)

        # the loop runs when the function is called
        def show():
            for v in takewhile(lambda v: v < limit, values):  # B023: 45, "limit"
                print(v)

        handlers.append(show)


def lambda_returns_a_lazy_iterator(limits, values, handlers):
    import itertools
    from itertools import starmap

    for limit in limits:
        for v in starmap(lambda *a: map(lambda b: b + limit, a), values):  # B023: 54, "limit"
            handlers.append(v)
        handlers += [v for v in starmap(lambda *a: enumerate(map(lambda b: b + limit, a)), values)]  # B023: 79, "limit"
        handlers += list(starmap(lambda *a: filter(lambda b: b < limit, a), values))  # B023: 65, "limit"
        handlers += list(starmap(lambda *a: (b + limit for b in a), values))  # B023: 49, "limit"
        handlers.append(next(starmap(lambda *a: (len(a), (b for b in a if b < limit)), values)))  # B023: 78, "limit"
        handlers.append((lambda: map(lambda b: b + limit, values))())  # B023: 51, "limit"

        # only the second one is looked up later
        handlers += list(starmap(lambda *a: (limit, map(lambda b: b + limit, a)), values))  # B023: 70, "limit"

        # these are used up, or don't use the variable later
        print(list(starmap(lambda *a: sum(map(lambda b: b + limit, a)), values)))
        print(list(starmap(lambda *a: any(b < limit for b in a), values)))
        print(list(starmap(lambda *a: map(str, [limit, *a]), values)))
        print(list(starmap(lambda *a: (b for b in a[limit]), values)))
        print(list(starmap(lambda limit, *a: map(lambda b: b + limit, a), values)))
        print(list(itertools.takewhile(lambda a: list(map(lambda b: b < limit, a)), values)))
        if limit > 3:
            # the loop is over
            return list(starmap(lambda *a: map(lambda b: b + limit, a), values))

        def nested():
            return list(starmap(lambda *a: map(lambda b: b + limit, a), values))  # B023: 61, "limit"

        handlers += nested()


def itertools_consumer_is_not_the_builtin(limits, values, list):
    import itertools

    for limit in limits:
        list(itertools.takewhile(lambda v: v < limit, values))  # B023: 47, "limit"


def raises_calls_the_function_in_the_iteration(self, values):
    import pytest
    from pytest import raises as pytest_raises

    for value in values:
        self.assertRaises(ValueError, lambda: int(value))
        self.assertRaisesRegex(ValueError, "invalid", lambda: int(value))
        self.assertWarns(UserWarning, lambda: int(value))
        self.assertWarnsRegex(UserWarning, "invalid", lambda: int(value))
        pytest.raises(ValueError, lambda: int(value))
        pytest_raises(ValueError, lambda: int(value))

        # still errors: this lambda is an argument of the function that is called,
        # or it is kept by that function
        self.assertRaises(ValueError, functions.append, lambda: value)  # B023: 64, "value"
        self.assertRaises(ValueError, lambda: functions.append(lambda: value))  # B023: 71, "value"
        # the result of the function is returned
        functions.append(pytest.warns(UserWarning, lambda: lambda: value))  # B023: 67, "value"
        # not a function from pytest
        self.raises(ValueError, lambda: int(value))  # B023: 44, "value"


def reduce_under_another_name(factors, values):
    import functools as ft
    from functools import reduce as fold

    for factor in factors:
        print(ft.reduce(lambda total, v: total + v * factor, values))
        print(fold(lambda total, v: total + v * factor, values))

        # still errors: this lambda is an item that reduce() returns
        functions.append(ft.reduce(max, [lambda: factor]))  # B023: 49, "factor"


def reduce_of_another_module(factors, values):
    import other

    for factor in factors:
        print(other.reduce(lambda total, v: total + v * factor, values))  # B023: 56, "factor"
def names_bound_by_statements_in_the_function(values):
    for value in values:

        def imports():
            import value

            return value

        def imports_from():
            from module import other as value

            return value

        def catches():
            try:
                pass
            except ValueError as value:
                print(value)

        def defines_function():
            def value(): ...

            return value

        def defines_class():
            class value: ...

            return value

        def binds_in_a_nested_function():
            def inner():
                import value

                return value

            return inner, value  # B023: 26, "value"

        functions.extend(
            [
                imports,
                imports_from,
                catches,
                defines_function,
                defines_class,
                binds_in_a_nested_function,
            ]
        )


# OK because every call is in the block of the definition and runs after it
def called_in_the_block_of_the_definition(rows, columns, handlers):
    for row in rows:
        if row:

            def in_if():
                return row

            print(in_if())
        else:

            def in_if():
                return [row]

            print(in_if())

        try:

            def in_try():
                return row

            in_try()
        except ValueError as e:

            def in_except(message):
                print(message, row)

            in_except(str(e))
        finally:

            def in_finally():
                print(row)

            in_finally()

        match row:
            case [_]:

                def in_case():
                    return row

                in_case()

        for column in columns:

            def in_inner_loop():
                return row, column

            while in_inner_loop():
                print([in_inner_loop() for _ in range(2)])

        # a second definition doesn't change that both are only called here
        def redefined():
            return row

        if row:

            def redefined():
                return -row

        redefined()


# still errors: the call can reach a function that an earlier iteration defined
def called_outside_the_block_of_the_definition(rows, columns, handlers):
    for row in rows:
        if row:

            def called_after_if():
                return row  # B023: 23, "row"

        called_after_if()

        try:

            def called_in_except():
                return row  # B023: 23, "row"

            print(row)
        except ValueError:
            called_in_except()

        for column in columns:

            def called_after_inner_loop():
                return row, column  # B023: 23, "row"  # B023: 28, "column"

        called_after_inner_loop()

        if row:

            def escapes_from_if():
                return row  # B023: 23, "row"

            handlers.append(escapes_from_if)

        for column in columns:

            def called_in_inner_else():
                return row, column  # B023: 23, "row"  # B023: 28, "column"

        else:
            called_in_inner_else()


# OK because a recursive call only runs during a call in the loop body
def recursive_functions(trees, handlers):
    for tree in trees:

        def walk(node):
            print(node, tree)
            for child in node.children:
                walk(child)
            return [walk(child) for child in node.children]

        walk(tree.root)

        # still errors: the function escapes, is never called in the loop body,
        # or a recursive call can run later
        def escapes(node):
            escapes(node.parent)
            return tree  # B023: 19, "tree"

        escapes(tree.root)
        handlers.append(escapes)

        def only_calls_itself(node):
            only_calls_itself(node.parent)
            return tree  # B023: 19, "tree"

        def recursive_later(node):
            handlers.append(lambda: recursive_later(node.parent))
            return tree  # B023: 19, "tree"

        recursive_later(tree.root)

        def recursive_generator(node):
            print(tree)  # B023: 18, "tree"
            return (recursive_generator(child) for child in node.children)

        recursive_generator(tree.root)

        # the default calls the function of the previous iteration
        def called_in_default(node=called_in_default(None)):  # B008: 35
            return tree  # B023: 19, "tree"

        called_in_default()


# A lambda with a name is no different from a `def`.
def only_called_lambdas(rates, values):
    for rate in rates:
        scale = lambda x: x * rate
        print(scale(1), [scale(value) for value in values])

        if rate > 1:
            negative: object = lambda x: -x * rate
            print(negative(1))


def escaping_lambdas(rates, values):
    saved = []
    for rate in rates:
        appended = lambda x: x * rate  # B023: 33, "rate"
        print(appended(1))
        saved.append(appended)

        generator = lambda: (x * rate for x in values)  # B023: 33, "rate"
        saved.append(generator())
        lazy_map = lambda: map(lambda x: x * rate, values)  # B023: 45, "rate"
        saved.append(lazy_map())
        in_dict = lambda: {"x": map(lambda x: x * rate, values)}  # B023: 50, "rate"
        saved.append(in_dict())
        in_call = lambda: dict(x=map(lambda x: x * rate, values))  # B023: 51, "rate"
        saved.append(in_call())
        in_or = lambda: values and map(lambda x: x * rate, values)  # B023: 53, "rate"
        saved.append(in_or())
        returned = lambda: lambda x: x * rate  # B023: 41, "rate"
        saved.append(returned())

        if rate > 1:
            from_earlier_iteration = lambda: rate  # B023: 45, "rate"
        print(from_earlier_iteration())

        rebound = lambda: rate  # B023: 26, "rate"
        print(rebound())
        rebound = None

        after_the_loop = lambda: rate  # B023: 33, "rate"
        print(after_the_loop())

    print(after_the_loop())
    return saved


def functions_passed_to_a_call_that_is_done_with_them(rows, saved):
    for order in rows:

        def position(item):
            return order.index(item)

        print(sorted(order, key=position), min(order, key=position))
        order.sort(key=position)
        heapq.nsmallest(2, order, key=position)
        position(order[0])

        by_order = lambda item: order.index(item)
        print(max(order, key=by_order))

        def replace(match):
            return order[match[0]]

        re.sub("a", replace, "abc")
        re.subn("a", repl=replace, string="abc")

        def convert(item):
            return str(order.index(item))

        print(list(map(convert, order)), ", ".join(map(convert, order)))
        if any(filter(convert, order)):
            print(functools.reduce(convert, order))

        def fail(*args):
            return order[args]

        pytest.raises(KeyError, fail, 1)
        self.assertRaises(KeyError, fail)
        self.assertRaisesRegex(KeyError, "1", fail)


def functions_passed_to_a_call_that_can_keep_them(rows, saved):
    for order in rows:

        def lazy(item):
            return order.index(item)  # B023: 19, "order"

        saved.append(map(lazy, order))

        def group(item):
            return order.index(item)  # B023: 19, "order"

        saved.append(itertools.groupby(order, key=group))

        def kept(item):
            return order.index(item)  # B023: 19, "order"

        print(sorted(order, key=kept))
        saved.append(kept)

        def as_item(item):
            return order.index(item)  # B023: 19, "order"

        saved.append(sorted([as_item], key=repr))
        saved.append(re.sub(as_item, "", "abc"))
        saved.append(list(map(repr, as_item)))

        def other_key(item):
            return order.index(item)  # B023: 19, "order"

        saved.append(Column(key=other_key))

        def passed_later(item):
            return order.index(item)  # B023: 19, "order"

        saved.append(lambda: sorted(rows, key=passed_later))

        def returns_a_lambda(item):
            return lambda: order  # B023: 27, "order"

        saved.append(list(map(returns_a_lambda, order)))

        def returns_a_map(item):
            return map(lambda x: x in order, item)  # B023: 38, "order"

        saved.append(list(map(returns_a_map, order)))

        # either definition may be the one that is passed
        def defined_twice(item):
            return order.index(item)  # B023: 19, "order"

        print(list(map(defined_twice, order)))

        def defined_twice(item):
            return map(lambda x: x in order, item)  # B023: 38, "order"

        saved.append(list(map(defined_twice, order)))

    def shadowed(sorted):
        for order in rows:

            def position(item):
                return order.index(item)  # B023: 23, "order"

            print(sorted(order, key=position))


# OK because the function is only returned, and that ends the loop, so the loop
# variable can't be redefined
def returned_function(names):
    for name in names:
        if not exists(name):
            continue

        def callback():
            return name

        return callback


def returned_with_other_values(names):
    for name in names:
        mtime = getmtime(name)

        def is_current():
            return getmtime(name) == mtime

        if is_current():
            return name, is_current


def returned_from_an_if(names):
    for name in names:
        if exists(name):

            def callback():
                return name

            return decorate(callback)


def returned_from_an_inner_loop(names, suffixes):
    for name in names:
        for suffix in suffixes:

            def callback():
                return name + suffix

            if exists(name + suffix):
                return callback


# still errors: the function is also kept, or a later iteration returns it
def returned_and_kept(names):
    for name in names:

        def callback():
            return name  # B023: 19, "name"

        callbacks.append(callback)
        if exists(name):
            return callback


def returned_by_a_later_iteration(names):
    for name in names:
        if exists(name):

            def callback():
                return name  # B023: 23, "name"

        else:
            return callback


def returned_above_the_def(names):
    callback = None
    for name in names:
        if callback:
            return callback

        def callback():
            return name  # B023: 19, "name"


def returned_after_the_loop(names):
    for name in names:

        def callback():
            return name  # B023: 19, "name"

    return callback


def yielded(names):
    for name in names:

        def callback():
            return name  # B023: 19, "name"

        yield callback


def called_by_a_returned_function(names):
    for name in names:

        def callback():
            return name  # B023: 19, "name"

        return lambda: callback()


# OK, like the function
def returned_lambda_with_a_name(names):
    for name in names:
        callback = lambda: name
        if exists(name):
            return callback


# still errors: the call can keep the function and raise, and then the loop goes on
def returned_from_a_try(hosts, closers):
    for host in hosts:

        def close():
            return host  # B023: 19, "host"

        try:
            return connect(host, closers, close)
        except OSError:
            continue


def returned_from_a_with(hosts, closers):
    for host in hosts:

        def close():
            return host  # B023: 19, "host"

        with suppress(OSError):
            return connect(host, closers, close)


# OK because nothing in these can keep the function and then continue the loop
def returned_from_a_try_without_a_call(hosts):
    for host in hosts:

        def close():
            return host

        try:
            check(host)
            return host, close
        except OSError:
            continue


def returned_from_a_with_without_a_call(hosts):
    for host in hosts:

        def close():
            return host

        with suppress(OSError):
            check(host)
            return host, close


def returned_from_an_else(hosts, closers):
    for host in hosts:

        def close():
            return host

        try:
            check(host)
        except OSError:
            continue
        else:
            return connect(host, closers, close)


# still errors: the lambda is also kept
def returned_and_kept_lambda(names):
    for name in names:
        callback = lambda: name  # B023: 27, "name"
        callbacks.append(callback)
        if exists(name):
            return callback
