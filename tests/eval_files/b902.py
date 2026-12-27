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
