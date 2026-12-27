# OK - consts in regular dict
regular_dict = {"a": 1, "b": 2}
regular_nested_dict = {"a": 1, "nested": {"b": 2, "c": "three"}}

# bad - const key in dict comprehension
bad_const_key_str = {"a": i for i in range(3)} # B035: 21, "a"
bad_const_key_int = {1: i for i in range(3)} # B035: 21, 1

# A leading sign does not make the key depend on the loop variable.
negative = {-1: i for i in range(3)}  # B035: 12, -1
positive = {+1: i for i in range(3)}  # B035: 12, 1
fraction = {-0.5: i for i in range(3)}  # B035: 12, -0.5
imaginary = {-1j: i for i in range(3)}  # B035: 13, -1j
varying = {-i: i for i in range(3)}
expression = {+(i + 1): i for i in range(3)}

# OK - const value in dict comp
const_val = {i: "a" for i in range(3)}

# OK - expression with const in dict comp
key_expr_with_const = {i * i: i for i in range(3)}
key_expr_with_const2 = {"a" * i: i for i in range(3)}

# nested
nested_bad_and_good = {
    "good": {"a": 1, "b": 2},
    "bad": {"a": i for i in range(3)}, # B035: 12, "a"
}

CONST_KEY_VAR = "KEY"

# bad
bad_const_key_var = {CONST_KEY_VAR: i for i in range(3)} # B035: 21, "CONST_KEY_VAR"

# OK - variable from tuple
var_from_tuple = {k: v for k, v in {}.items()}

# OK - variable from nested tuple
var_from_nested_tuple = {v2: k for k, (v1, v2) in {"a": (1, 2)}.items()}

# bad - variabe not from generator
v3 = 1
bad_var_not_from_nested_tuple = {v3: k for k, (v1, v2) in {"a": (1, 2)}.items()} # B035: 33, "v3"

# OK - variable from named expression
var_from_named_expr = {
    k: v
    for v in {"key": "foo", "data": {}}
    if (k := v.get("key")) is not None
}

# nested generators with named expressions
var_from_named_expr_nested = {
    k: v
    for v in {"keys": [{"key": "foo"}], "data": {}}
    if (keys := v.get("keys")) is not None
    for item in keys
    if (k := item.get("key")) is not None
}

# List targets bind names just as tuple targets do.
list_target = {key: value for [key, value] in rows}
nested_list_target = {key: value for _, [key, value] in rows}
unbound_key = {v3: value for [key, value] in rows}  # B035: 15, "v3"

# A tuple of constants is just as static as a bare constant key.
tuple_key = {(1, "a"): i for i in range(3)}  # B035: 13, (1, "a")
empty_tuple_key = {(): i for i in range(3)}  # B035: 19, ()
nested_tuple_key = {(-1, (2, 3)): i for i in range(3)}  # B035: 20, (-1, (2, 3))
single_tuple_key = {(1,): i for i in range(3)}  # B035: 20, (1,)

# OK - a tuple key that varies with the loop variable
varying_tuple_key = {(i, "a"): i for i in range(3)}
named_tuple_key = {(CONST_KEY_VAR, i): i for i in range(3)}

# Complex literals are represented as addition or subtraction.
complex_key = {1 + 2j: i for i in range(3)}  # B035: 15, 1 + 2j
complex_tuple = {(-1 - 2j,): i for i in range(3)}  # B035: 17, (-1 - 2j,)
varying_real = {i + 2j: i for i in range(3)}
varying_imag = {1 + i * 2j: i for i in range(3)}
