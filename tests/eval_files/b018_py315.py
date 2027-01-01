# Python 3.15 allows dict unpacking in dict comprehensions, so
# `ast.DictComp.value` may be None. B018 must not crash on it.

# only values are unpacked, nothing is called for the rows
tuple({**row for row in rows} for rows in tables)  # B018: 0, "Call"
# the call runs for each row
tuple({**load(row) for row in rows} for rows in tables)
