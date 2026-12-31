import operator as op
import re as _re
import re as rebound_re
import types as t
from operator import add as plus
from operator import itemgetter as ig
from re import compile as rc
from types import MappingProxyType as MPT

import itemgetter as getter
import regex as other_re
import tuple as factory

rebound_re = other_re


def this_is_okay_module_alias(pattern=_re.compile("a"), key=op.itemgetter(1)): ...


def this_is_okay_imported_alias(pattern=rc("a"), key=ig(1)): ...


def this_is_okay_mapping_proxy(first=t.MappingProxyType({}), second=MPT({})): ...


class Escaper:
    def this_is_okay_method(self, pattern=_re.compile("a")): ...


# the alias of another module
def other_module(pattern=other_re.compile("a")): ...  # B008: 25


# another function of the same module
def other_function(value=op.add(1, 2)): ...  # B008: 25


def other_imported_function(value=plus(1, 2)): ...  # B008: 34


# a module which only has the name of a builtin or of an accepted function
def module_named_tuple(value=factory()): ...  # B008: 29


def module_named_itemgetter(key=getter(1)): ...  # B008: 32


# the alias no longer names the module
def rebound_alias(pattern=rebound_re.compile("a")): ...  # B008: 26
