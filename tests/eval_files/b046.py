import builtins
import builtins as bi
import collections
import collections as col
from builtins import dict as D
from collections import ChainMap
from collections import ChainMap as CM
from collections import OrderedDict
from collections import OrderedDict as OD
from collections import defaultdict
from collections import defaultdict as DD

keys = ("a", "b")

# bad
dict.fromkeys(keys, [])  # B046: 20
dict.fromkeys(keys, {})  # B046: 20
dict.fromkeys(keys, {1, 2})  # B046: 20
dict.fromkeys(keys, [x for x in range(3)])  # B046: 20
dict.fromkeys(keys, {x: x for x in range(3)})  # B046: 20
dict.fromkeys(keys, {x for x in range(3)})  # B046: 20
dict.fromkeys(keys, list())  # B046: 20
dict.fromkeys(keys, dict())  # B046: 20
dict.fromkeys(keys, set())  # B046: 20
dict.fromkeys(keys, bytearray())  # B046: 20
dict.fromkeys(keys, collections.defaultdict(list))  # B046: 20
dict.fromkeys(keys, collections.Counter())  # B046: 20
OrderedDict.fromkeys(keys, [])  # B046: 27
collections.OrderedDict.fromkeys(keys, [])  # B046: 39
OrderedDict.fromkeys(keys, value=[])  # B046: 33
OrderedDict.fromkeys(keys, value=bi.bytearray(4))  # B046: 33
dict.fromkeys(["a", "b"], [])  # B046: 26
{}.fromkeys(keys, [])  # B046: 18
{k: k for k in keys}.fromkeys(keys, {})  # B046: 36
builtins.dict.fromkeys(keys, [])  # B046: 29
bi.dict.fromkeys(keys, set())  # B046: 23
D().fromkeys(keys, [])  # B046: 19

OrderedDict.fromkeys(iterable=keys, value=[])  # B046: 42
collections.OrderedDict.fromkeys(value={}, iterable=keys)  # B046: 39
col.OrderedDict.fromkeys(keys, [])  # B046: 31
OD.fromkeys(keys, value=set())  # B046: 24
OD().fromkeys(iterable=keys, value=[])  # B046: 35

# Repeating or concatenating lists still creates just one list for all keys.
dict.fromkeys(keys, [0] * width)  # B046: 20
dict.fromkeys(keys, 0 * [None])  # B046: 20
dict.fromkeys(keys, [0] * width + [1])  # B046: 20
OrderedDict.fromkeys(keys, value=[x for x in xs] + [0])  # B046: 33

# All keys share the mutable elements even when the tuple itself is immutable.
dict.fromkeys(keys, (0, []))  # B046: 20
OrderedDict.fromkeys(keys, value=(({},),))  # B046: 33

# good
dict.fromkeys(keys, (0, ("", None)))
dict.fromkeys(keys, (make_default(),))
other.fromkeys(keys, ([],))
dict.fromkeys(keys, (0,) * width)
dict.fromkeys(keys, prefix + [0])
dict.fromkeys(keys, [0] + suffix)
other.fromkeys(keys, [0] * width)
dict.fromkeys(keys)
dict.fromkeys(keys, None)
dict.fromkeys(keys, 0)
dict.fromkeys(keys, "")
dict.fromkeys(keys, ())
dict.fromkeys(keys, tuple())
dict.fromkeys(keys, frozenset())
dict.fromkeys(keys, bytes(4))
dict.fromkeys(keys, value)
dict.fromkeys(keys, make_default())
{}.fromkeys(keys, ())
bi.dict.fromkeys(keys, None)
other.dict.fromkeys(keys, [])
OrderedDict.fromkeys(keys, value=None)
{key: [] for key in keys}
other.fromkeys(keys, [])
OD.fromkeys(iterable=keys, value=())
col.OrderedDict.fromkeys(iterable=keys)
other.OrderedDict.fromkeys(keys, [])


def make_mapping(OD):
    return OD.fromkeys(keys, [])


def custom_mapping(dict, D, OrderedDict):
    dict.fromkeys(keys, [])
    D.fromkeys(keys, [])
    OrderedDict.fromkeys(keys, [])


# Import aliases still construct the same mutable default.
dict.fromkeys(keys, D())  # B046: 20
dict.fromkeys(keys, bi.list())  # B046: 20
dict.fromkeys(keys, col.deque())  # B046: 20
dict.fromkeys(keys, OD())  # B046: 20
dict.fromkeys(keys, bi.tuple())
dict.fromkeys(keys, other.list())
dict.fromkeys(keys, other.bytearray())


# ChainMap can be the shared value or the mapping created by fromkeys.
dict.fromkeys(keys, ChainMap())  # B046: 20
dict.fromkeys(keys, CM())  # B046: 20
ChainMap.fromkeys(keys, [])  # B046: 24
defaultdict.fromkeys(keys, [])  # B046: 27
col.defaultdict(list).fromkeys(keys, {})  # B046: 37
DD[str, list[int]].fromkeys(keys, [])  # B046: 34
col.ChainMap.fromkeys(keys, ())
defaultdict.fromkeys(keys, None)
other.defaultdict.fromkeys(keys, [])
dict.fromkeys(keys, other.ChainMap())


def shadowed_mappings(ChainMap, defaultdict):
    dict.fromkeys(keys, ChainMap())
    ChainMap.fromkeys(keys, [])
    defaultdict.fromkeys(keys, [])


# Type arguments do not change how many times the default is constructed.
dict.fromkeys(keys, list[int]())  # B046: 20
dict.fromkeys(keys, col.deque[int]())  # B046: 20
dict[str, list[int]].fromkeys(keys, [])  # B046: 36
OD[str, list[int]]().fromkeys(keys, value=[])  # B046: 42
dict.fromkeys(keys, tuple[int, ...]())
dict.fromkeys(keys, list[int])
dict.fromkeys(keys, factories[name]())
other[str, int].fromkeys(keys, [])


def shadowed_generics(dict, list):
    dict[str, int].fromkeys(keys, [])
    D.fromkeys(keys, list[int]())


def immutable_factory(list):
    return dict.fromkeys(keys, list())


def shadowed_bytearray(bytearray):
    return dict.fromkeys(keys, bytearray())


def shadowed_collections_factory(OD):
    return dict.fromkeys(keys, OD())
