import abc
import abc as notabc
from abc import ABC, ABCMeta, abstractmethod
from abc import abstractmethod as abstract
from abc import abstractmethod as abstractaoeuaoeuaoeu
from abc import abstractmethod as notabstract

import foo

"""
Should emit:
B024 - on lines 17, 52, 58, 69, 74, 123, 129
"""


class Base_1(ABC):  # error # B024: 0, "Base_1"
    def method(self):
        foo()


class Base_2(ABC):
    @abstractmethod
    def method(self):
        foo()


class Base_3(ABC):
    @abc.abstractmethod
    def method(self):
        foo()


class Base_4(ABC): # safe
    @notabc.abstractmethod
    def method(self):
        foo()


class Base_5(ABC):
    @abstract
    def method(self):
        foo()


class Base_6(ABC):
    @abstractaoeuaoeuaoeu
    def method(self):
        foo()


class Base_7(ABC):  # safe
    @notabstract
    def method(self):
        foo()


class MetaBase_1(metaclass=ABCMeta):  # error # B024: 0, "MetaBase_1"
    def method(self):
        foo()


class MetaBase_2(metaclass=ABCMeta):
    @abstractmethod
    def method(self):
        foo()


class abc_Base_1(abc.ABC):  # error # B024: 0, "abc_Base_1"
    def method(self):
        foo()


class abc_Base_2(metaclass=abc.ABCMeta):  # error # B024: 0, "abc_Base_2"
    def method(self):
        foo()


class notabc_Base_1(notabc.ABC):  # error # B024: 0, "notabc_Base_1"
    def method(self):
        foo()


class multi_super_1(notabc.ABC, abc.ABCMeta):  # safe
    def method(cls):
        foo()


class multi_super_2(notabc.ABC, metaclass=abc.ABCMeta):  # safe
    def method(self):
        foo()


class non_keyword_abcmeta_1(ABCMeta):  # safe
    def method(cls):
        foo()


class non_keyword_abcmeta_2(abc.ABCMeta):  # safe
    def method(cls):
        foo()


# very invalid code, but that's up to mypy et al to check
class keyword_abc_1(metaclass=ABC):  # safe
    def method(self):
        foo()


class keyword_abc_2(metaclass=abc.ABC):  # safe
    def method(self):
        foo()


# safe, see https://github.com/PyCQA/flake8-bugbear/issues/293
class abc_annasign_empty_class_variable_1(ABC):
    foo: int
    def method(self):
        foo()


# *not* safe, see https://github.com/PyCQA/flake8-bugbear/issues/471
class abc_assign_class_variable(ABC): # B024: 0, "abc_assign_class_variable"
    foo = 2
    def method(self):
        foo()


class abc_annassign_class_variable(ABC):  # *not* safe, see #471 # B024: 0, "abc_annassign_class_variable"
    foo: int = 2
    def method(self):
        foo()


# this doesn't actually declare a class variable, it's just an expression
# this is now filtered out by not having a method
class abc_set_class_variable_4(ABC):
    foo


class abc_class_no_method_1(ABC):
    pass


class abc_class_no_method_2(ABC):
    foo()


# import aliases of `abc` and its names
import abc as abc_alias
from abc import ABC as Base
from abc import ABCMeta as Meta
from abc import abstractmethod as is_abstract


class alias_module(abc_alias.ABC):  # B024: 0, "alias_module"
    def method(self):
        foo()


class alias_module_metaclass(metaclass=abc_alias.ABCMeta):  # B024: 0, "alias_module_metaclass"
    def method(self):
        foo()


class alias_name(Base):  # B024: 0, "alias_name"
    def method(self):
        foo()


class alias_name_metaclass(metaclass=Meta):  # B024: 0, "alias_name_metaclass"
    def method(self):
        foo()


class alias_decorator(ABC):  # safe
    @is_abstract
    def method(self):
        foo()


class other_module(foo.ABC):  # safe
    def method(self):
        foo()


# safe, `read` is abstract whichever branch defines it
class abc_conditional_abstract_method(ABC):
    if sys.version_info >= (3, 12):
        @abstractmethod
        def read(self, size=-1, /): ...
    else:
        @abstractmethod
        def read(self, size=-1): ...

    def readall(self):
        return self.read()


# an abstract method of a nested class doesn't count
class abc_conditional_nested_class(ABC):  # B024: 0, "abc_conditional_nested_class"
    if sys.version_info >= (3, 12):
        class Nested(ABC):
            @abstractmethod
            def read(self): ...

    def readall(self):
        foo()


# an abstract member can also be assigned instead of decorated
class abc_assign_abstractproperty(ABC):  # safe
    name = abc.abstractproperty()

    def method(self):
        foo()


class abc_annassign_abstractproperty(ABC):  # safe
    name: str = abc.abstractproperty()

    def method(self):
        foo()


class abc_assign_property_of_abstractmethod(ABC):  # safe
    name = property(abc.abstractmethod(lambda self: None))

    def method(self):
        foo()


class abc_assign_property_of_alias(ABC):  # safe
    name = property(fget=is_abstract(foo))

    def method(self):
        foo()


class abc_assign_abstractmethod(ABC):  # safe
    def _read(self):
        foo()

    read = abstractmethod(_read)


class abc_conditional_assign_abstractmethod(ABC):  # safe
    if sys.version_info >= (3, 12):
        read = abstractmethod(foo)

    def method(self):
        foo()


class abc_assign_concrete_property(ABC):  # B024: 0, "abc_assign_concrete_property"
    name = property(foo)

    def method(self):
        foo()


# the abstract function is only passed on, so the attribute isn't abstract
class abc_assign_other_call(ABC):  # B024: 0, "abc_assign_other_call"
    name = foo(abstractmethod(foo))
    abstract_name = abstract_name()

    def method(self):
        foo()


import functools
from functools import partialmethod


class abc_assign_tuple(ABC):  # safe
    name, size = abc.abstractproperty(), abc.abstractproperty()

    def method(self):
        foo()


class abc_assign_tuple_partly_abstract(ABC):  # safe
    name, (size, kind) = None, [foo, property(abstractmethod(foo))]

    def method(self):
        foo()


# the attribute is a tuple, which isn't abstract
class abc_assign_one_name_to_tuple(ABC):  # B024: 0, "abc_assign_one_name_to_tuple"
    names = abc.abstractproperty(), abc.abstractproperty()

    def method(self):
        foo()


class abc_assign_partialmethod(ABC):  # safe
    read = functools.partialmethod(abstractmethod(foo), 1)

    def method(self):
        foo()


class abc_assign_property_of_partialmethod(ABC):  # safe
    name = property(partialmethod(abstractmethod(foo)))

    def method(self):
        foo()


# only the first argument of `partialmethod` makes it abstract
class abc_assign_concrete_partialmethod(ABC):  # B024: 0, "abc_assign_concrete_partialmethod"
    read = functools.partialmethod(foo, abstractmethod(foo))

    def method(self):
        foo()
