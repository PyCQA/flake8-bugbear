a = 1
test = {'yes': 1, 'yes': 1} # B041: 18
test = {'yes': 1, 'yes': 1, 'no': 2, 'no': 2} # B041: 18 # B041: 37
test = {'yes': 1, 'yes': 1, 'yes': 1} # B041: 18 # B041: 28
test = {1: 1, 1.0: 1} # B041: 14
test = {True: 1, True: 1} # B041: 17
test = {None: 1, None: 1} # B041: 17
test = {a: a, a: a} # B041: 14

# no error if either keys or values are different
test = {'yes': 1, 'yes': 2}
test = {1: 1, 2: 1}
test = {(0, 1): 1, (0, 2): 1}
test = {(0, 1): 1, (0, 1): 2}
b = 1
test = {a: a, b: a}
test = {a: a, a: b}
class TestClass:
    pass
f = TestClass()
f.a = 1
test = {f.a: 1, f.a: 1}


# Signed numeric literals fold to constants, including inside tuple keys.
test = {
    -1: "same",
    -1: "same",  # B041: 4
}
test = {
    (-1,): -2.5,
    (-1,): -2.5,  # B041: 4
}
test = {
    +1: -3j,
    1.0: -3j,  # B041: 4
}
test = {
    1: -2,
    1: +2,
}
test = {
    -1: same(),
    -1: same(),
}

# An unpacking can replace the earlier value while preserving its key order.
def settings(overrides):
    return {"mode": "json", **overrides, "mode": "json"}


# Once explicitly restored, the immediately redundant assignment is reported.
def redundant_settings(overrides):
    return {
        "mode": "json",
        **overrides,
        "mode": "json",
        "mode": "json",  # B041: 8
    }


# Compare with the effective value, not an older value that was overwritten.
test = {
    "mode": "json",
    "mode": "text",
    "mode": "json",
    "theme": "dark",
    "mode": "json",  # B041: 4
}

# A real part and an imaginary part form a BinOp, on either side of the colon.
test = {
    -1 + 2j: "same",
    -1.0 + 2j: "same",  # B041: 4
}
test = {
    "origin": (a, 1 - 2j),
    "origin": (a, 1.0 - 2j),  # B041: 4
}
test = {1 + 2j: 1, 1 - 2j: 1}
test = {a + 2j: 1, a + 2j: 1}
test = {"origin": 1 + 2j, "origin": 1 - 2j}

# A complex key with no imaginary part can overwrite the corresponding real key.
test = {1: "first", 1 + 0j: "other", 1: "first"}

# Overwriting a value with an equal number can still change its type.
test = {
    "enabled": 1,
    "enabled": True,
    "enabled": 1,
    "enabled": 1,  # B041: 4
}
test = {"count": -1, "count": -1.0, "count": -1 + 0j}

# Tuple keys follow dict equality, but nested values retain their types.
test = {
    (True,): (a, (1,)),
    (1,): (a, (1.0,)),
    (1 + 0j,): (a, (1.0,)),  # B041: 4
}
