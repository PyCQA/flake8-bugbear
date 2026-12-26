haystack = "hello world"
needle = "world"


# Bad: the index is used directly as a boolean.
if haystack.find(needle):  # B048: 3
    pass

if not haystack.find(needle):  # B048: 7
    pass

while haystack.find(needle):  # B048: 6
    pass

assert haystack.find(needle)  # B048: 7

found = "yes" if haystack.find(needle) else "no"  # B048: 17

if haystack.find(needle) and needle:  # B048: 3
    pass

if needle or haystack.find(needle):  # B048: 13
    pass

if not (haystack.find(needle) or needle):  # B048: 8
    pass

matches = [c for c in haystack if haystack.find(c)]  # B048: 34

if haystack.rfind(needle):  # B048: 3
    pass

if b"data".find(b"a"):  # B048: 3
    pass


if (pos := haystack.find(needle)):  # B048: 11
    pass

while (pos := haystack.rfind(needle)):  # B048: 14
    pass

fallback = haystack.find(needle) or -1  # B048: 11

negated = not haystack.find(needle)  # B048: 14

if haystack.find(sub=needle):  # B048: 3
    pass

if needle and haystack.find(needle):  # B048: 14
    pass


match needle:
    case str() if haystack.find(needle):  # B048: 18
        pass
    case _ if haystack.rfind(needle) != -1:
        pass

if haystack.find(needle) if needle else 0:  # B048: 3
    pass

if haystack.find(needle, 1):  # B048: 3
    pass

if haystack.find(f"{needle}", None, 5):  # B048: 3
    pass

if haystack.find(*arguments):  # B048: 3
    pass

if haystack.find(needle, **bounds):  # B048: 3
    pass

# OK: both branches supply an index, not a condition.
index = haystack.find(needle) if needle else haystack.rfind(needle)

# OK: the returned index is compared explicitly.
if haystack.find(needle) == 0:
    pass

if haystack.find(needle) != -1:
    pass

if haystack.find(needle) >= 0:
    pass

if (pos := haystack.find(needle)) != -1:
    pass

if bool(haystack.find(needle)):
    pass

# The last `and`/`or` operand is returned, not tested, outside a condition.
index_or_none = needle and haystack.find(needle)


# Out of scope: B048 only checks the `.find()`/`.rfind()` call itself.
# Testing a variable that holds the index is the same truthiness pitfall,
# but the call is no longer visible at the test, so it is not reported.
index = haystack.find(needle)
if index:
    pass


def get_index():
    return haystack.find(needle)


haystack.find(needle)
print(haystack.find(needle))

# OK: `.index()` raises instead of returning -1, and unrelated `.find()` users
# such as BeautifulSoup are not our concern here, but a plain attribute is.
if haystack.index(needle):
    pass

# OK: `str.find()` doesn't take these arguments, so this isn't a search in a string.
if soup.find("div", class_="price"):
    pass

if not soup.find(id="price"):
    pass

if soup.find("div", {"class": "price"}):
    pass

if soup.find("div", "price"):
    pass

if soup.find("div", f"price-{needle}"):
    pass

if soup.find(["h1", "h2"]):
    pass

if soup.find(lambda tag: tag.name == "div"):
    pass

if collection.find({"name": needle}):
    pass

if expression.find((Column, Identifier)):
    pass

if expression.find(Column, Identifier, Placeholder, Parameter):
    pass

# OK: a class isn't a string, so this searches something like a syntax tree.
if tree.find(Table):
    pass

if not tree.find(exp.Table):
    pass

if tree.find(exp.Table, exp.Subquery):
    pass

if tree.find(_Table):
    pass

# A constant can be a string.
if haystack.find(NEEDLE):  # B048: 3
    pass

if haystack.find(constants.NEEDLE_2):  # B048: 3
    pass
