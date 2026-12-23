"""
Should emit:
B020 - on lines 8, 21, 36, 58, 75, 103, 108, 125, 160, 165, 170, 175, 182, 215, 222, 227, 232, 237, 243, 248, 253, and 308
"""

items = [1, 2, 3]

for items in items:  # B020: 4, "items"
    print(items)

items = [1, 2, 3]

for item in items:
    print(item)

values = {"secret": 123}

for key, value in values.items():
    print(f"{key}, {value}")

for key, values in values.items():  # B020: 9, "values"
    print(f"{key}, {values}")

# Variables defined in a comprehension are local in scope
# to that comprehension and are therefore allowed.
for var in [var for var in range(10)]:
    print(var)

for var in (var for var in range(10)):
    print(var)

for k, v in {k: v for k, v in zip(range(10), range(10, 20))}.items():  # B905: 30
    print(k, v)

# However we still call out reassigning the iterable in the comprehension.
for vars in [i for i in vars]:  # B020: 4, "vars"
    print(vars)

for var in sorted(range(10), key=lambda var: var.real):
    print(var)


# `for self.a.b in self.c` rebinds an attribute, not the name `self`: two
# different attributes of the same object are two different bindings.
# https://github.com/PyCQA/flake8-bugbear/issues/248
class AttributeTargets:
    test_suite = [1, 2, 3]

    def ok_sibling_attributes(self):
        for self.model_instance.value in self.test_suite:
            print(self.model_instance.value)

    def ok_plain_attribute(self):
        for self.value in self.test_suite:
            print(self.value)

    def still_an_error(self):
        for self.test_suite in self.test_suite:  # B020: 12, "self.test_suite"
            print(self.test_suite)

# the `obj` a comprehension binds is not the `obj` the loop rebinds
def ok_comprehension_scope(obj, objects):
    for obj.value in [obj.value for obj in objects]:
        print(obj.value)


# nor is the `obj` a lambda binds
def ok_lambda_scope(obj, objects):
    for obj.value in map(lambda obj: obj.value, objects):
        print(obj.value)


# the same path on both sides is still an error
def still_an_error_at_module_level(obj):
    for obj.value in obj.value:  # B020: 8, "obj.value"
        print(obj.value)


# a name bound inside a nested destructuring pattern is not what the loop
# rebinds: the iterable expression reads the outer value once, before any
# iteration, so there is no self-referential loop.
# https://github.com/PyCQA/flake8-bugbear/issues/521
def ok_nested_unpacking(axs, series, xlim):
    for i, (ax, (series, def_name)) in enumerate(zip(axs, series, strict=True)):
        if def_name == "residual":
            ax.plot(series)
        ax.set_title(series.name if i == 0 else def_name)
        ax.set_xlim(xlim)


def ok_one_level_unpacking(items, value):
    for key, (a, value) in items:
        print(key, a, value)


def ok_starred_nested_unpacking(items, value):
    for key, [a, *value] in items:
        print(key, a, value)


# the top-level bindings of an unpacking target are still checked
def still_an_error_top_level_of_tuple(items):
    for key, items in list(items):  # B020: 13, "items"
        print(key, items)


async def async_for_loops(items):
    async for items in items:  # B020: 14, "items"
        print(items)

    async for item in items:
        print(item)


# set comprehensions have their own scope too
for var in {var for var in range(10)}:
    print(var)


def ok_set_comprehension_scope(obj, objects):
    for obj.value in {obj.value for obj in objects}:
        print(obj.value)


for vars in {i for i in vars}:  # B020: 4, "vars"
    print(vars)


# Only the first iterable of a comprehension is evaluated in the enclosing
# scope. The later ones run in the comprehension's own scope, where a name
# bound by one of its targets is not the name the loop rebinds.
def ok_later_iterable_reads_comprehension_target(nodes):
    for node in [child for node in nodes for child in node.children]:
        print(node)


def ok_later_iterable_in_generator_expression(nodes):
    for node in (child for node in nodes for child in node.children):
        print(node)


def ok_later_iterable_in_dict_comprehension(rows):
    for row in {cell: row for row in rows for cell in row}:
        print(row)


def ok_later_iterable_in_nested_comprehension(rows):
    for row in [cell for row in rows for cell in [c for c in row if c]]:
        print(row)


def ok_later_iterable_attribute_target(obj, objects):
    for obj.value in [v for obj in objects for v in obj.value]:
        print(obj.value)


# the first iterable, and a later one that reads a name none of the
# comprehension's targets bind, still read the name the loop rebinds
def still_an_error_first_iterable(x):
    for x in [b for x in x for b in x]:  # B020: 8, "x"
        print(x)


def still_an_error_unbound_in_later_iterable(row, rows):
    for row in [cell for r in rows for cell in row]:  # B020: 8, "row"
        print(row)


def still_an_error_unbound_in_nested_comprehension(row, rows):
    for row in [cell for r in rows for cell in [c for c in row]]:  # B020: 8, "row"
        print(row)


def still_an_error_attribute_in_later_iterable(obj, objects):
    for obj.value in [v for o in objects for v in obj.value]:  # B020: 8, "obj.value"
        print(obj.value)


# a lambda parameter in a later iterable doesn't hide the outer name that the
# first iterable reads
def still_an_error_lambda_in_later_iterable(x):
    for x in [b for a in x for b in sorted(a, key=lambda x: x)]:  # B020: 8, "x"
        print(x)


# a name bound by any `for` clause, not only the first, belongs to the
# comprehension in the iterables after it
def ok_later_iterable_reads_later_target(rows):
    for cell in [x for row in rows for cell in row for x in cell]:
        print(cell)


# unpacking targets bind their names in the comprehension's scope too
def ok_later_iterable_reads_unpacked_target(mapping):
    for values in [v for key, values in mapping.items() for v in values]:
        print(values)


def ok_later_iterable_reads_starred_target(rows):
    for rest in [x for first, *rest in rows for x in rest]:
        print(rest)


def ok_later_iterable_in_set_comprehension(nodes):
    for node in {child for node in nodes for child in node.children}:
        print(node)


def ok_later_iterable_deep_attribute_path(obj, objects):
    for obj.a.b in [v for obj in objects for v in obj.a.b]:
        print(obj.a.b)


def still_an_error_unbound_in_third_iterable(row, rows):
    for row in [x for r in rows for c in r for x in row]:  # B020: 8, "row"
        print(row)


# a lambda parameter hides the outer name in the lambda's body only, not in the
# rest of the iterable
def still_an_error_outer_read_before_lambda(x):
    for x in sorted(x, key=lambda x: x):  # B020: 8, "x"
        print(x)


def still_an_error_lambda_in_first_iterable(x):
    for x in [b for b in sorted(x, key=lambda x: x)]:  # B020: 8, "x"
        print(x)


def still_an_error_attribute_read_before_lambda(obj):
    for obj.value in max(obj.value, key=lambda obj: obj.id):  # B020: 8, "obj.value"
        print(obj.value)


def still_an_error_outer_read_before_nested_lambda(x, rows):
    for x in map(lambda r: max(x, key=lambda x: x), rows):  # B020: 8, "x"
        print(x)


# the default values of a lambda are evaluated in the enclosing scope
def still_an_error_lambda_default(x, rows):
    for x in map(lambda r, x=x: r + x, rows):  # B020: 8, "x"
        print(x)


def still_an_error_lambda_keyword_only_default(x):
    for x in (lambda *, a, b=x: [a, b])(a=1):  # B020: 8, "x"
        print(x)


def still_an_error_attribute_in_lambda_default(obj, rows):
    for obj.value in map(lambda r, v=obj.value: r + v, rows):  # B020: 8, "obj.value"
        print(obj.value)


# every kind of parameter belongs to the lambda
def ok_lambda_parameter_kinds(rows):
    for x in map(lambda x, /: x, rows):
        print(x)

    for x in map(lambda *x: x, rows):
        print(x)

    for x in map(lambda r, *, x=1: r + x, rows):
        print(x)

    for x in (lambda **x: x)(a=1):
        print(x)


def ok_lambda_positional_only_attribute(obj, objects):
    for obj.value in map(lambda obj, /: obj.value, objects):
        print(obj.value)


# a nested lambda, or its default value, can read the outer lambda's parameter
def ok_nested_lambda_reads_outer_parameter(rows):
    for x in map(lambda x: (lambda r: r + x), rows):
        print(x)

    for x in map(lambda x: (lambda r=x: r), rows):
        print(x)


def ok_lambda_default_reads_comprehension_target(rows):
    for x in [v for x in rows for v in map(lambda r, y=x: r + y, x)]:
        print(x)


# a name the body assigns with `:=` is local to the lambda as well
def ok_lambda_assignment_expression(rows):
    for x in map(lambda r: (x := r) + x, rows):
        print(x)

    for x in chain(map(lambda r: (x := r), rows), map(lambda x: x, rows)):
        print(x)

    for x in map(lambda r: max((x := c) for c in r) + x, rows):
        print(x)

    for x in map(lambda r: (lambda c: (x := c)), rows):
        print(x)


# but it isn't local to the lambda around that one
def still_an_error_outer_read_beside_assignment_expression(x, rows):
    for x in map(lambda r: (lambda c: (x := c))(x), rows):  # B020: 8, "x"
        print(x)
