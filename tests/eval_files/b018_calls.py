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
