def not_a_method(arg1): ...


class NoWarnings:
    def __init__(self):
        def not_a_method_either(arg1): ...

    def __new__(cls, *args, **kwargs): ...

    def method(self, arg1, *, yeah): ...

    async def async_method(self, arg1, *, yeah): ...

    @classmethod
    def someclassmethod(cls, arg1, with_default=None): ...

    @staticmethod
    def not_a_problem(arg1): ...

    @abstractclassmethod
    def abstract_class_method(cls, arg1): ...

    @abc.abstractclassmethod
    def dotted_abstract_class_method(cls, arg1): ...

    @abstractstaticmethod
    def abstract_static_method(arg1): ...

    @abc.abstractstaticmethod
    def dotted_abstract_static_method(arg1): ...


class Warnings:
    def __init__(i_am_special): ... # B902: 17, "'i_am_special'", "instance", "self"

    def almost_a_class_method(cls, arg1): ... # B902: 30, "'cls'", "instance", "self"

    def almost_a_static_method(): ... # B902: 4, "(none)", "instance", "self"

    @classmethod
    def wat(self, i_like_confusing_people): ... # B902: 12, "'self'", "class", "cls"

    @abc.abstractclassmethod
    def abstract_wat(self): ... # B902: 21, "'self'", "class", "cls"

    def i_am_strange(*args, **kwargs): # B902: 22, "*args", "instance", "self"
        self = args[0]

    def defaults_anyone(self=None): ...

    def invalid_kwargs_only(**kwargs): ... # B902: 30, "**kwargs", "instance", "self"

    def invalid_keyword_only(*, self): ... # B902: 32, "*, self", "instance", "self"

    async def async_invalid_keyword_only(*, self): ... # B902: 44, "*, self", "instance", "self"


class Meta(type):
    def __init__(cls, name, bases, d): ...

    @classmethod
    def __prepare__(metacls, name, bases):
        return {}


class OtherMeta(type):
    def __init__(self, name, bases, d): ... # B902: 17, "'self'", "metaclass instance", "cls"

    @classmethod
    def __prepare__(cls, name, bases): # B902: 20, "'cls'", "metaclass class", "metacls"
        return {}

    @classmethod
    def first_arg_mcs_allowed(mcs, value): ...

    @classmethod
    def first_arg_mcls_allowed(mcls, value): ...

    def instance_method(mcls): ... # B902: 24, "'mcls'", "metaclass instance", "cls"


# As in `abc.ABCMeta`, `enum.EnumType` and `typing._ProtocolMeta`.
class MetaWithMcls(type):
    def __new__(mcls, name, bases, namespace, /, **kwargs): ...

    @classmethod
    def __prepare__(mcls, name, bases): ...


class NotAMetaclass:
    def __new__(mcls): ... # B902: 16, "'mcls'", "class", "cls"


def type_factory():
    return object


class CrazyBases(Warnings, type_factory(), metaclass=type):
    def __init__(self): ...


class RuntimeError("This is not a base"):
    def __init__(self): ...


class ImplicitClassMethods:
    def __new__(cls, *args, **kwargs): ...

    def __init_subclass__(cls, *args, **kwargs): ...

    def __class_getitem__(cls, key): ...


# enum calls _generate_next_value_ as a static method, with or without the decorator.
class AutoName(enum.Enum):
    def _generate_next_value_(name, start, count, last_values): ...


# A metaclass written with a dotted base (abc.ABCMeta / enum.EnumMeta) is
# still a metaclass, so cls/metacls/mcs first args are fine here.
class DottedABCMeta(abc.ABCMeta):
    def __init__(cls, name, bases, d): ...

    @classmethod
    def __prepare__(metacls, name, bases):
        return {}

    def __new__(mcs, name, bases, namespace): ...


class DottedEnumMeta(enum.EnumMeta):
    def __new__(mcs, name, bases, namespace): ...


# EnumMeta is called EnumType since Python 3.11.
class DottedEnumType(enum.EnumType):
    def __new__(mcs, name, bases, namespace): ...

    def __call__(cls, value): ...


class BareEnumType(EnumType):
    def __call__(cls, value): ...

    def __contains__(self, value): ... # B902: 21, "'self'", "metaclass instance", "cls"


# Detection stays precise: a wrong first arg on a dotted metaclass is still
# reported, as a metaclass instance method expecting cls.
class DottedMetaWarnings(abc.ABCMeta):
    def __init__(self, name, bases, d): ... # B902: 17, "'self'", "metaclass instance", "cls"


# A class inheriting from a metaclass defined in this module is a metaclass too.
class IndirectMeta(Meta):
    def __new__(mcs, name, bases, namespace): ...

    def __init__(cls, name, bases, d): ...

    @classmethod
    def __prepare__(metacls, name, bases): ...


class TwiceIndirectMeta(IndirectMeta):
    def __call__(cls, value): ...

    def __contains__(self, value): ... # B902: 21, "'self'", "metaclass instance", "cls"


class IndirectNotAMetaclass(NotAMetaclass):
    def instance_method(self): ...

    def __call__(cls): ... # B902: 17, "'cls'", "instance", "self"


def shadowed_metaclass(Meta):
    class NotTheModuleMeta(Meta):
        def instance_method(self): ...


class UnderscoreFirstArgsAllowed:
    def instance_method(_self, value): ...

    @classmethod
    def class_method(_cls, value): ...

    def __new__(_cls, *args, **kwargs): ...

    def __init_subclass__(_cls, **kwargs): ...


class MetaclassUnderscoreArg(type):
    @classmethod
    def class_method(_metacls, value): ...


class NewWithMetaclsOnRegularClass:
    def __new__(metacls, *args, **kwargs): ...


class SubclassHookSubclsArg:
    def __init_subclass__(subcls, **kwargs): ...


class SubclassHookSubmetaclsArg:
    def __init_subclass__(submetacls, **kwargs): ...


class FirstArgStillWarns:
    def instance_method_with_underscore_cls(_cls): ... # B902: 44, "'_cls'", "instance", "self"

    @classmethod
    def class_method_with_underscore_self(_self): ... # B902: 42, "'_self'", "class", "cls"

    def __new__(subself, *args, **kwargs): ... # B902: 16, "'subself'", "class", "cls"


class SubclassHookStillWarns:
    def __init_subclass__(subself, **kwargs): ... # B902: 26, "'subself'", "class", "cls"


# `name = classmethod(name)` after the function is the decorator without the `@`
class WrappedByAssignment:
    def create(cls): ...

    create = classmethod(create)

    def helper(value): ...

    helper = staticmethod(helper)

    # like `QuerySet.as_manager` in Django
    def as_manager(cls): ...

    as_manager.queryset_only = True
    as_manager = classmethod(as_manager)

    def wrong_for_a_class_method(self): ...  # B902: 33, "'self'", "class", "cls"

    wrong_for_a_class_method = classmethod(wrong_for_a_class_method)

    # another name gets the class method, `wrapped_as_other` is still a method
    def wrapped_as_other(cls): ...  # B902: 25, "'cls'", "instance", "self"

    other = classmethod(wrapped_as_other)

    # the name holds something else by then
    def replaced_before(cls): ...  # B902: 24, "'cls'", "instance", "self"

    replaced_before = None
    replaced_before = classmethod(replaced_before)

    def maybe_replaced(cls): ...  # B902: 23, "'cls'", "instance", "self"

    if not_a_method:
        maybe_replaced = None
    maybe_replaced = classmethod(maybe_replaced)

    # the plain function is kept under another name, in a default or by a call
    def kept_as_alias(cls): ...  # B902: 22, "'cls'", "instance", "self"

    alias = kept_as_alias
    kept_as_alias = classmethod(kept_as_alias)

    def kept_as_default(cls): ...  # B902: 24, "'cls'", "instance", "self"

    def uses_the_default(self, function=kept_as_default): ...

    kept_as_default = classmethod(kept_as_default)

    def kept_by_a_call(cls): ...  # B902: 23, "'cls'", "instance", "self"

    registered = register(kept_by_a_call)
    kept_by_a_call = classmethod(kept_by_a_call)

    # the name gets the plain function back
    def unwrapped(cls): ...  # B902: 18, "'cls'", "instance", "self"

    unwrapped = classmethod(unwrapped)
    unwrapped = unwrapped.__func__

    # a default or a decorator of a later function gives the name another value
    def replaced_in_a_default(self): ...

    def default_replaces(self, function=(replaced_in_a_default := other)): ...

    replaced_in_a_default = classmethod(replaced_in_a_default)

    def replaced_in_a_decorator(self): ...

    @register(replaced_in_a_decorator := other)
    def decorator_replaces(self): ...

    replaced_in_a_decorator = classmethod(replaced_in_a_decorator)

    # the expression that gives the wrapper can keep or replace a function too
    def kept_by_the_wrapper(cls): ...  # B902: 28, "'cls'", "instance", "self"

    kept_by_the_wrapper = choose(kept_by_the_wrapper).classmethod(kept_by_the_wrapper)

    def replaced_by_the_wrapper(self): ...

    def wrapped_next(cls): ...

    wrapped_next = choose(replaced_by_the_wrapper := other).classmethod(wrapped_next)
    replaced_by_the_wrapper = classmethod(replaced_by_the_wrapper)

    # an annotation without a value binds nothing
    def annotated(cls): ...

    annotated: classmethod
    annotated = classmethod(annotated)

    # calling the function does not keep it
    def make_comparer(operator): ...

    equal = make_comparer(eq)
    make_comparer = staticmethod(make_comparer)

    # the body of another method has names of its own
    def clone(cls): ...

    def copy(self, clone=None):
        clone = clone or self
        return clone

    clone = classmethod(clone)

    # not a class method wrapper
    def cached(cls): ...  # B902: 15, "'cls'", "instance", "self"

    cached = functools.cache(cached)


class MetaclassWrappedByAssignment(type):
    def create(metacls): ...

    create = classmethod(create)

    def wrong(self): ...  # B902: 14, "'self'", "metaclass class", "metacls"

    wrong = classmethod(wrong)
