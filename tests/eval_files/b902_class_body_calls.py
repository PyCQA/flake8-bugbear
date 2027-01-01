import functools
import operator


# A function that the class body calls itself is a helper of that body. It
# gets its arguments from the call there, so its first one is not `self`.
class Fraction:
    def _operator_fallbacks(monomorphic_operator, fallback_operator):
        def forward(self, other):
            return monomorphic_operator(self, other)

        def reverse(self, other):
            return fallback_operator(other, self)

        return forward, reverse

    # only passed on, so it can still be called as a method
    def _add(a, b): ...  # B902: 13, "'a'", "instance", "self"

    __add__, __radd__ = _operator_fallbacks(_add, operator.add)


class ConnectionRouter:
    def _router_func(action):
        def _route_db(self, model, **hints): ...

        return _route_db

    db_for_read = _router_func("db_for_read")
    db_for_write = _router_func("db_for_write")


class Decorators:
    def _logged(func):
        @functools.wraps(func)
        def wrapper(self, *args):
            return func(self, *args)

        return wrapper

    def _retried(times):
        def decorate(func):
            return func

        return decorate

    @_logged
    def method(self): ...

    @_retried(3)
    async def async_method(self): ...

    @_logged
    class Inner: ...


class PropertyFromLocals:
    def value():
        def fget(self): ...

        return locals()

    value = property(**value())


class RunsInTheClassBody:
    def default(n): ...

    def base(n): ...

    def items(n): ...

    def looped(n): ...

    def method(self, x=default(1)): ...  # B008: 23

    class Inner(base(1)): ...

    numbers = [number for number in items(3)]

    for number in range(2):
        looped(number)

    if numbers:

        def conditional(n): ...

        conditional(1)


class Meta(type):
    def _make(name):
        def method(cls): ...

        return method

    # an annotation without a value binds nothing
    _make: object
    first = _make("first")
    second = True and _make("second")
    third = _make("third") if True else None


class StillWarnings:
    # the name isn't bound yet where it is called
    early = called_early(1)

    def called_early(x): ...  # B902: 21, "'x'", "instance", "self"

    # in a method the name is not the function of the class
    def called_in_method(x): ...  # B902: 25, "'x'", "instance", "self"

    def method(self):
        return called_in_method(1)

    # and neither is it in a lambda, a nested class or a comprehension
    def called_in_lambda(x): ...  # B902: 25, "'x'", "instance", "self"

    function = lambda: called_in_lambda(1)

    def called_in_nested_class(x): ...  # B902: 31, "'x'", "instance", "self"

    class Inner:
        value = called_in_nested_class(1)

    def called_in_comprehension(x): ...  # B902: 32, "'x'", "instance", "self"

    values = [called_in_comprehension(i) for i in range(3)]

    # an attribute of something else
    def called_as_attribute(x): ...  # B902: 28, "'x'", "instance", "self"

    other = StillWarnings.called_as_attribute(1)

    def no_arguments(): ...  # B902: 4, "(none)", "instance", "self"

    @classmethod
    def class_method(self): ...  # B902: 21, "'self'", "class", "cls"


class BoundToSomethingElse:
    # the calls below reach another object, not these functions
    def redefined(x): ...  # B902: 18, "'x'", "instance", "self"

    original = redefined

    def redefined(value): ...

    result = redefined(3)

    def reassigned(x): ...  # B902: 19, "'x'", "instance", "self"

    reassigned = len
    size = reassigned("abc")

    def replaced_decorator(x): ...  # B902: 27, "'x'", "instance", "self"

    replaced_decorator = property

    @replaced_decorator
    def method(self): ...


class NotOnlyAHelper:
    # the class also uses it as a method
    def read(wrong):  # B902: 13, "'wrong'", "instance", "self"
        return wrong.value

    default = read(Fraction())

    def doubled(self):
        return self.read() * 2

    # the class also keeps it under another name
    def kept(x): ...  # B902: 13, "'x'", "instance", "self"

    first = kept(1)
    alias = kept


class NotSureWhatIsCalled:
    # only one of the branches runs, so this call never reaches the function
    if NotOnlyAHelper:

        def other_branch(x): ...  # B902: 25, "'x'", "instance", "self"

    else:
        other_branch(1)

    # and after them the name may hold either function
    try:

        def either(x): ...  # B902: 19, "'x'", "instance", "self"

    except ImportError:

        def either(y): ...  # B902: 19, "'y'", "instance", "self"

    value = either(1)

    def maybe_replaced(x): ...  # B902: 23, "'x'", "instance", "self"

    if value:
        maybe_replaced = len
    size = maybe_replaced("abc")

    # it is still a method when the branch doesn't run
    def read(wrong):  # B902: 13, "'wrong'", "instance", "self"
        return wrong.value

    default = read(Fraction())

    if value:
        read = None

    def doubled(self):
        return type(self).read(self) * 2

    def kept_by_a_loop(x): ...  # B902: 23, "'x'", "instance", "self"

    count = kept_by_a_loop(1)
    for kept_by_a_loop in ():  # B007: 8, "kept_by_a_loop"
        pass

    def length(self):
        return self.kept_by_a_loop()


class NotEvaluated:
    # an annotation may never be evaluated
    def in_annotation(x): ...  # B902: 22, "'x'", "instance", "self"

    field: in_annotation(1)

    # and neither is a branch that a constant rules out
    def in_dead_branch(x): ...  # B902: 23, "'x'", "instance", "self"

    if False:
        in_dead_branch(1)

    def in_dead_else(x): ...  # B902: 21, "'x'", "instance", "self"

    if True:
        pass
    else:
        in_dead_else(1)

    def in_loop_else(x): ...  # B902: 21, "'x'", "instance", "self"

    while True:
        break
    else:
        in_loop_else(1)

    # and neither is what follows a `break`, a `continue` or a `raise`
    def after_break(x): ...  # B902: 20, "'x'", "instance", "self"

    for number in ():
        break
        after_break(number)

    def after_continue(x): ...  # B902: 23, "'x'", "instance", "self"

    for number in ():
        continue
        after_continue(number)

    def after_raise(x): ...  # B902: 20, "'x'", "instance", "self"

    try:
        raise ValueError
        after_raise(1)
    except ValueError:
        pass

    # or an operand that a constant rules out
    def short_circuited(x): ...  # B902: 24, "'x'", "instance", "self"

    result = False and short_circuited(1)
    result = True or short_circuited(1)

    def in_dead_operand(x): ...  # B902: 24, "'x'", "instance", "self"

    result = in_dead_operand(1) if False else 0
