import builtins
from builtins import getattr as get


def this_is_a_bug():
    o = object()
    if hasattr(o, "__call__"):  # B004: 7
        print("Ooh, callable! Or is it?")
    if getattr(o, "__call__", False):  # B004: 7
        print("Ooh, callable! Or is it?")


def this_is_fine():
    o = object()
    if callable(o):
        print("Ooh, this is actually callable.")


def this_is_a_bug_too(o, objects):
    if getattr(o, "__call__", None) is not None:  # B004: 7
        print("Ooh, callable! Or is it?")
    if not getattr(o, "__call__", None):  # B004: 11
        print("Not callable! Or is it?")
    missing = object()
    is_callable = getattr(o, "__call__", None) != None  # B004: 18
    is_callable = getattr(o, "__call__", missing) is not missing  # B004: 18
    is_callable = getattr(o, "__call__", None) is not None in [None]  # B004: 18
    is_callable = hasattr(o, "__call__")  # B004: 18
    is_callable = bool(getattr(o, "__call__", None))  # B004: 23
    any_callable = any(getattr(x, "__call__", None) for x in objects)  # B004: 23
    all_callable = all([getattr(o, "__call__", None), is_callable])  # B004: 24
    while getattr(o, "__call__", None):  # B004: 10
        o = o()
    assert getattr(o, "__call__", False)  # B004: 11
    kind = "callable" if getattr(o, "__call__", None) else "value"  # B004: 25
    if getattr(o, "__call__", None) and objects:  # B004: 7
        return kind
    if getattr(o, "__call__", None) or objects:  # B004: 7
        return any_callable and all_callable
    # the truth of the whole expression is all that is used
    is_callable = bool(getattr(o, "__call__", None) and True)  # B004: 23
    is_callable = bool(getattr(o, "__call__", None) or False)  # B004: 23
    is_callable = not (getattr(o, "__call__", None) or objects)  # B004: 23
    any_callable = any(getattr(x, "__call__", None) if x else None for x in objects)  # B004: 23
    # a default is evaluated before the function has its parameter `bool`
    def default(bool=bool(getattr(o, "__call__", None))): ...  # B008: 21  # B004: 26  # B008: 26

    def nested(bool=lambda x=bool(getattr(o, "__call__", None)): x): ...  # B008: 29  # B004: 34  # B008: 34

    # the `any` of the comprehension is not the one that is called
    any_callable = any(getattr(any, "__call__", None) for any in objects)  # B004: 23
    return [x for x in objects if getattr(x, "__call__", None)], is_callable  # B004: 34


def the_method_is_used(o, objects, handler, iscoroutinefunction, signature):
    # The `__call__` method itself is wanted here, which `callable(o)` can't
    # give, so these don't ask whether `o` is callable.
    func = getattr(o, "__call__", o)
    call = getattr(o, "__call__", None)
    if call and not isinstance(o, type):
        signature(call)
    if iscoroutinefunction(getattr(o, "__call__", o)):
        return getattr(o, "__call__", None)
    # the method is the result when it is found
    method = getattr(o, "__call__", None) or o
    # and here it is the result when it is false, which a callable can be
    result = getattr(o, "__call__", None) and 1
    if method := getattr(o, "__call__", None):
        signature(method)
    # the method is compared with something else
    assert getattr(o, "__call__", None) == o.__call__
    assert getattr(o, "__call__", None) is not handler
    assert handler is getattr(o, "__call__", None) is not None
    # `any` iterates over the method and `bool` tests the list or the generator
    assert any(getattr(o, "__call__", ()))
    assert bool([getattr(o, "__call__", None)])
    assert bool(getattr(x, "__call__", None) for x in objects)
    # not the builtin `bool`
    bool = signature
    return func, result, bool(getattr(o, "__call__", None)), [
        getattr(x, "__call__", None) for x in objects
    ]


def the_builtin_is_looked_up_outside(o, objects, register):
    # the first iterable of a comprehension runs outside of it
    values = [bool for bool in [bool(getattr(o, "__call__", None))]]  # B004: 37

    # and so do a decorator, an annotation and a base class
    @register(bool(getattr(o, "__call__", None)))  # B004: 19
    def decorated(bool): ...

    def annotated(bool) -> bool(getattr(o, "__call__", None)): ...  # B004: 32

    class Base(register(bool(getattr(o, "__call__", None)))):  # B004: 29
        bool = register

    # a lambda in a default or a comprehension in a decorator doesn't see the
    # parameters either
    def f1(bool=lambda: bool(getattr(o, "__call__", None))): ...  # B004: 29

    @register([bool(getattr(x, "__call__", None)) for x in o])  # B004: 20
    def f2(bool): ...

    values = [bool for bool in (bool(getattr(x, "__call__", None)) for x in o)]  # B004: 37

    # here `bool` is a parameter of the lambda or of the function around it
    def f3(x=lambda bool: bool(getattr(o, "__call__", None))): ...

    @register([bool(getattr(o, "__call__", None)) for bool in objects])
    def f4(x): ...

    def f5(bool):
        def inner(x=lambda: bool(getattr(o, "__call__", None))): ...

    # here `bool` is the variable of the comprehension
    values = [bool(getattr(o, "__call__", None)) for bool in objects]
    return [x for bool in objects for x in [bool(getattr(o, "__call__", None))]]


class NotTheBuiltin:
    # `any` is `list` in this class, which keeps the methods
    any = list
    methods = any(getattr(x, "__call__", None) for x in [print])
    # the first iterable of a comprehension runs in the class too
    more = [x for x in any([getattr(print, "__call__", None)])]


class StillTheBuiltin:
    # the decorator runs before the class gives `bool` another value
    @register(bool(getattr(print, "__call__", None)))  # B004: 19
    def method(self): ...

    bool = str


class NotTheBuiltinAnymore:
    bool = str

    # here `bool` is `str`, which keeps the text of the method
    @register(bool(getattr(print, "__call__", None)))
    def method(self): ...


def under_another_name(o):
    # the method is used
    call = get(o, "__call__", o)
    call = builtins.getattr(o, "__call__", call)
    # only its truth is used
    if builtins.getattr(o, "__call__", None):  # B004: 7
        return call
    return bool(get(o, "__call__", None))  # B004: 16
