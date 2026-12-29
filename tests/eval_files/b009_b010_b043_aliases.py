import builtins
import builtins as bi
from builtins import delattr as delete
from builtins import getattr as get
from builtins import hasattr as has
from builtins import setattr as put

get(foo, "bar")  # B009: 0
bi.getattr(foo, "bar")  # B009: 0
builtins.getattr(foo, "bar")  # B009: 0
put(foo, "bar", None)  # B010: 0
bi.setattr(foo, "bar", None)  # B010: 0
delete(foo, "bar")  # B043: 0
bi.delattr(foo, "bar")  # B043: 0

if has(foo, "__call__"):  # B004: 3
    pass
if get(foo, "__call__"):  # B004: 3  # B009: 3
    pass
if bi.hasattr(foo, "__call__"):  # B004: 3
    pass

# Assigned aliases of the builtins count too.
getter = builtins.getattr
getter(foo, "bar")  # B009: 0

# A default still means this is not a plain attribute read.
get(foo, "bar", None)
bi.getattr(foo, "123abc")
get(foo, "except")

# Another module's getattr is a different function.
other.getattr(foo, "bar")
other.setattr(foo, "bar", None)
other.delattr(foo, "bar")


def shadowed(get, put, delete, has):
    get(foo, "bar")
    put(foo, "bar", None)
    delete(foo, "bar")
    if has(foo, "__call__"):
        pass


def local_getattr():
    def getattr(obj, name):
        return name

    getattr(foo, "bar")
