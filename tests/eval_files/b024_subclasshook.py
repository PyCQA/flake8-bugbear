"""
Should emit:
B024 - on lines 34, 43
"""

import abc
from abc import ABC, ABCMeta


# An ABC with only `__subclasshook__` is meant for isinstance() checks, as in
# rich's RichRenderable. The hook must not be abstract, so there is nothing to
# add @abstractmethod to.
class Renderable(ABC):
    @classmethod
    def __subclasshook__(cls, other):
        return hasattr(other, "__rich__")


class Sized(metaclass=ABCMeta):
    @classmethod
    def __subclasshook__(cls, other):
        return hasattr(other, "__len__") or NotImplemented


class Closable(abc.ABC):
    """Docstring."""

    @classmethod
    def __subclasshook__(cls, other):
        return callable(getattr(other, "close", None))


# Other methods may still be missing @abstractmethod
class Readable(ABC):  # B024: 0, "Readable"
    @classmethod
    def __subclasshook__(cls, other):
        return hasattr(other, "read")

    def read(self):
        raise NotImplementedError


class Plain(ABC):  # B024: 0, "Plain"
    def method(self):
        return 1
