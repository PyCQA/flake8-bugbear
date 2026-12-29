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

# An expression made of constants and outer names is just as static.
attribute_key = {config.name: i for i in range(3)}  # B035: 17, "config.name"
nested_attribute = {a.b.c: i for i in range(3)}  # B035: 20, "a.b.c"
item_key = {row["id"]: i for i in range(3)}  # B035: 12, "row['id']"
slice_key = {CONST_KEY_VAR[1:]: i for i in range(3)}  # B035: 13, "CONST_KEY_VAR[1:]"
sum_key = {CONST_KEY_VAR + "_x": i for i in range(3)}  # B035: 11, "CONST_KEY_VAR + '_x'"
negated_name = {-v3: i for i in range(3)}  # B035: 16, "-v3"
default_key = {config.name or "x": i for i in range(3)}  # B035: 15, "config.name or 'x'"
f_string_key = {f"{v3}_x": i for i in range(3)}  # B035: 16, "f'{v3}_x'"
outer_tuple_key = {(CONST_KEY_VAR, 1): i for i in range(3)}  # B035: 19, "(CONST_KEY_VAR, 1)"
wrong_owner = {row.id: r for r in rows}  # B035: 15, "row.id"
other_attribute = {config.name: i for i in config.items}  # B035: 19, "config.name"


class Table:
    def by_name(self, columns):
        return {self.name: column for column in columns}  # B035: 16, "self.name"


# The inner key only depends on the outer loop variable.
inner_key = {r.id: {r.id: c for c in r.cells} for r in rows}  # B035: 20, "r.id"

# OK - some part of the key comes from the comprehension
varying_attribute = {r.id: r for r in rows}
varying_item = {row[i]: i for i in range(3)}
varying_slice = {CONST_KEY_VAR[i:]: i for i in range(3)}
varying_f_string = {f"{CONST_KEY_VAR}_{i}": i for i in range(3)}
varying_format = {f"{v3:{i}}": i for i in range(3)}
walrus_in_value = {(last, 1): (last := i) for i in range(3)}
walrus_in_key = {(row := i).real: i for i in range(3)}

# OK - a call can return something new each time
call_key = {make_key(): i for i in range(3)}
call_attribute_key = {uuid4().hex: i for i in range(3)}
method_key = {config.next_name(): i for i in range(3)}

# OK - the object changes while the comprehension runs
line_numbers = {reader.line_num: line for line in reader}
attribute_iterated = {self.reader.line_num: line for line in self.reader}
enumerated = {reader.line_num: line for _, line in enumerate(reader)}
index_of_nditer = {it.multi_index: float(value) for value in it}
moved_by_iterable = {cursor.position: item for item in cursor.walk()}
moved_by_condition = {cursor.position: i for i in range(3) if advance(cursor)}
moved_by_value = {cursor.position: cursor.read(i) for i in range(3)}
read_in_value = {reader.line_num: [line for line in reader] for _ in range(3)}
popped = {stack[-1]: stack.pop() for _ in range(3)}
