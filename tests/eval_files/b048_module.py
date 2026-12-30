import findpython
import findpython as finder
import package.search
from package import constant

try:
    import optional
except ImportError:
    optional = "not installed"

# A module isn't a string, so its `find()` doesn't return an index.
if findpython.find("python"):
    pass

if not finder.find("python", 3):
    pass

if python := findpython.find(name):
    pass

if package.find("python"):
    pass


def local_import():
    import findspark

    return not findspark.find("spark")


class Python:
    def get(self):
        if python := findpython.find(self.name):
            return python


# An imported name or a module attribute can be a string.
if constant.find("python"):  # B048: 3
    pass

if findpython.version.find("3"):  # B048: 3
    pass

# These names may not be the module.
if optional.find("python"):  # B048: 3
    pass


def parameter(findpython):
    if findpython.find("python"):  # B048: 7
        pass


def assigned():
    finder = "python3"
    if finder.find("python"):  # B048: 7
        pass


matches = [finder for finder in names if finder.find("python")]  # B048: 41
is_later = lambda finder: not finder.find("python")  # B048: 30
