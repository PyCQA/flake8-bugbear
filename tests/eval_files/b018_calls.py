"""
Should emit:
B018 - on lines 11-24
"""

something()
assert issubclass(object, int)
x = sorted(foo)

# calls to be found
all()  # B018: 0, "Call"
any()  # B018: 0, "Call"
dict()  # B018: 0, "Call"
frozenset()  # B018: 0, "Call"
isinstance()  # B018: 0, "Call"
issubclass()  # B018: 0, "Call"
len()  # B018: 0, "Call"
max()  # B018: 0, "Call"
min()  # B018: 0, "Call"
repr()  # B018: 0, "Call"
set()  # B018: 0, "Call"
sorted()  # B018: 0, "Call"
str()  # B018: 0, "Call"
tuple()  # B018: 0, "Call"


def expected_to_raise(raises, obj):
    # directly in a `try` or `with` block, a call may be there only to see it raise
    with raises(TypeError):
        len(obj)
    with raises(TypeError):
        sorted([1, "a"])
    try:
        str(obj, "ascii")
    except UnicodeDecodeError:
        pass


async def expected_to_raise_async(raises, obj):
    async with raises(TypeError):
        isinstance(obj, 1)


def not_directly_in_the_block(raises, obj):
    with raises(TypeError):
        for item in obj:
            len(item)  # B018: 12, "Call"


def goes_through_a_generator_expression(handlers, items, check):
    # these builtins go through their argument and run the calls for the items
    any(handler.upload_complete() for handler in handlers)
    all(check(item) for item in items)
    tuple(item.activate(replace=False) for item in items)
    sorted((check(item) for item in items), key=str)
    max((item for item in items if check(item)), default=None)
    min((item for item in items if check(item)), default=None)
    set(pair for item in items for pair in check(item))
    frozenset(check(item) for item in items)
    tuple([check(part) for part in item] for item in items)
    dict((item, found) for item in items if (found := item))
    # the argument of a builtin that does nothing itself can still call
    all(isinstance(check(item), int) for item in items)
    all(any(check(part) for part in item) for item in items)

    # only values are compared, nothing is called for the items
    any(item == 1 for item in items)  # B018: 4, "Call"
    tuple(item for item in items)  # B018: 4, "Call"
    # a builtin that B018 reports on its own line does nothing here either
    all(isinstance(item, int) for item in items)  # B018: 4, "Call"
    tuple(map(print, item) for item in items)  # B018: 4, "Call"
    # a lambda or a generator expression made for an item isn't run
    any((lambda: check(items)) for item in items)  # B018: 4, "Call"
    any((check(part) for part in item) for item in items)  # B018: 4, "Call"
    all((part for part in check(item)) for item in items)
    any((lambda found=check(item): found) for item in items)
    # a call that a constant keeps from running
    any(False and check(item) for item in items)  # B018: 4, "Call"
    tuple(check(item) for item in items if False)  # B018: 4, "Call"
    tuple(check(item) for item in items if False and item)  # B018: 4, "Call"
    tuple(check(item) for item in items if item and not True)  # B018: 4, "Call"
    all(check(item) if False else item for item in items)  # B018: 4, "Call"
    tuple([check(part) for part in item if False] for item in items)  # B018: 4, "Call"
    tuple({part: check(part) for part in item if 0} for item in items)  # B018: 4, "Call"
    # the call runs before the constant is reached
    tuple(item for item in items if check(item) if False)
    tuple(item for item in items if check(item) and False)
    tuple(check(item) for item in items if True or item)
    # the first iterable is evaluated before the builtin runs, like any argument
    any(item for item in check(items))  # B018: 4, "Call"
    # a list is built with or without the builtin
    any([check(item) for item in items])  # B018: 4, "Call"
    # these don't go through a generator expression
    len(check(item) for item in items)  # B018: 4, "Call"
    repr(check(item) for item in items)  # B018: 4, "Call"
    str(check(item) for item in items)  # B018: 4, "Call"
    isinstance((check(item) for item in items), list)  # B018: 4, "Call"
    # two generator expressions are compared, not gone through
    max((check(item) for item in items), (item for item in items))  # B018: 4, "Call"


def a_parameter_is_not_the_builtin(items, isinstance):
    all(isinstance(item, int) for item in items)


def a_target_is_not_the_builtin(checks, items):
    tuple(isinstance(item, int) for isinstance in checks for item in items)
    tuple([len(item) for len in checks] for item in items)
    # outside of the comprehension that binds it, the name is the builtin
    tuple(len([len for len in item]) for item in items)  # B018: 4, "Call"
    all(len(item) for item in [len for len in items])  # B018: 4, "Call"


def a_generator_expression_in_a_class_body(items, isinstance):
    # it doesn't see the names of the class body
    class Count:
        len = print
        tuple(len(item) for item in items)  # B018: 8, "Call"

    class Check:
        from builtins import isinstance

        all(isinstance(item, int) for item in items)

    # the builtin that goes through it is looked up in the class body
    class Collect:
        tuple = print
        tuple(len(item) for item in items)


async def raises_for_an_asynchronous_one(items, check):
    any(check(item) async for item in items)  # B018: 4, "Call"
    any(item for item in items async for part in check(item))  # B018: 4, "Call"
    any(await check(item) for item in items)  # B018: 4, "Call"
    tuple([check(part) async for part in item] for item in items)  # B018: 4, "Call"
    # awaited before the builtin runs
    any(check(item) for item in await check(items))
    # an asynchronous generator expression made for an item is only an object
    tuple((part async for part in check(item)) for item in items)
