import abc
from abc import ABC, abstractmethod
from abc import abstractmethod as notabstract

"""
Should emit:
B027 - on lines 13, 16, 19, 23, 31
"""


class AbstractClass(ABC):
    def empty_1(self):  # error # B027: 4, "empty_1"
        ...

    def empty_2(self):  # error # B027: 4, "empty_2"
        pass

    def empty_3(self):  # error # B027: 4, "empty_3"
        """docstring"""
        ...

    def empty_4(self):  # error # B027: 4, "empty_4"
        """multiple ellipsis/pass"""
        ...
        pass
        ...
        pass

    @notabstract
    def empty_5(self):  # safe
        ...

    @abstractmethod
    def abstract_1(self): ...

    @abstractmethod
    def abstract_2(self):
        pass

    @abc.abstractmethod
    def abstract_3(self): ...

    def body_1(self):
        print("foo")
        ...

    def body_2(self):
        self.body_1()


class NonAbstractClass:
    def empty_1(self):  # safe
        ...

    def empty_2(self):  # safe
        pass


# ignore @overload, fixes issue #304
# ignore overload with other imports, fixes #308
import typing
import typing as t
import typing as anything
from typing import Union, overload


class AstractClass(ABC):
    @overload
    def empty_1(self, foo: str): ...

    @typing.overload
    def empty_1(self, foo: int): ...

    @t.overload
    def empty_1(self, foo: list): ...

    @anything.overload
    def empty_1(self, foo: float): ...

    @abstractmethod
    def empty_1(self, foo: Union[str, int, list, float]): ...


# the setter/getter/deleter of an abstract property doesn't need its own
# `@abstractmethod`: the property stays abstract
class AbstractPropertyAccessors(ABC):
    @property
    @abstractmethod
    def value(self): ...

    @value.setter
    def value(self, new_value): ...

    @value.deleter
    def value(self):
        pass

    @property
    def concrete(self):
        return 1

    @concrete.setter
    def concrete(self, new_value): ...  # error # B027: 4, "concrete"

    def unrelated(self): ...  # error # B027: 4, "unrelated"


# import aliases of `abc` and its names
import abc as abc_alias
from abc import ABC as Base
from abc import abstractmethod as must_override


class ModuleAlias(abc_alias.ABC):
    def empty(self): ...  # error # B027: 4, "empty"

    @must_override
    def abstract(self): ...


class NameAlias(Base):
    def empty(self): ...  # error # B027: 4, "empty"

    @must_override
    def abstract(self): ...


class ConditionalAbstractProperty(ABC):
    if sys.version_info >= (3, 12):
        @property
        @abstractmethod
        def value(self): ...

    @value.setter
    def value(self, new_value): ...


class AssignedAbstractProperty(ABC):
    value = property(abstractmethod(lambda self: None))

    @value.setter
    def value(self, new_value): ...

    concrete = property(lambda self: None)

    @concrete.setter
    def concrete(self, new_value): ...  # error # B027: 4, "concrete"


class TupleAssignedAbstractProperty(ABC):
    value, concrete = property(abstractmethod(lambda self: None)), property(lambda self: None)

    @value.setter
    def value(self, new_value): ...

    @concrete.setter
    def concrete(self, new_value): ...  # error # B027: 4, "concrete"
