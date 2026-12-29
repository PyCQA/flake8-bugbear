"""Repeated mutable elements share their state."""

# Literal mutable elements, with either operand order.
values = [[]] * 2  # B915: 9
values = 2 * [{}]  # B915: 9
values = [{0}] * count  # B915: 9
values = ([[]],) * count  # B915: 9
values = ([], {}) * count  # B915: 9
values = [(0, [])] * count  # B915: 9
values = [[x for x in xs]] * count  # B915: 9
values = [{x for x in xs}] * count  # B915: 9
values = [{x: x for x in xs}] * count  # B915: 9

# The multidimensional-list example from the issue.
grid = [[0] * columns] * rows  # B915: 7
grid = [columns * [0]] * rows  # B915: 7
grid = [[0] * columns + [None]] * rows  # B915: 7
grid = rows * [[1] + [0] + [2]]  # B915: 7
grid = [[x for x in xs] + [0]] * rows  # B915: 7
grid = [[x for x in xs] * 2] * rows  # B915: 7
grid = [2 * ([0] + [1])] * rows  # B915: 7
grid = [[0] * columns * 2] * rows  # B915: 7
values = [[]] * 2 * 3  # B915: 9
values = [[]] * +2  # B915: 9

# Repetition does not copy the mutable element, even if it starts empty.
values = [[0] * 0] * 2  # B915: 9

# At most one element is retained, so no references are duplicated.
values = [[]] * 0
values = [[]] * 1
values = [[]] * -1
values = [[]] * +1
values = [[]] * True
values = [[]] * False
values = [[]] * -True
values = 1 * ({},)

# Immutable elements and fresh allocations are safe.
values = [0] * count
values = [None] * count
values = [(1, 2)] * count
values = (0, "text") * count
values = [[0] * columns for _ in range(rows)]
values = [[] for _ in range(rows)]
values = "text" * count
values = b"text" * count
values = count * 2

# No type inference for names or calls, and no unpacking inference.
values = [item] * count
values = [prefix + [0]] * count
values = [[0] + suffix] * count
values = [(1,) + (2,)] * count
values = [(1, 2) * 2] * count
values = [(prefix + [0]) * 2] * count
values = [[0] + [1]] * 1
values = [list()] * count
values = [*items] * count

# Invalid repetition is left to other tools.
values = [[]] * 2.0
values = [[]] * "2"

# Nothing keeps the operand of a comparison, so its rows can't be changed.
assert grid == [[0, 0]] * 3
assert [{"id": 1}] * count != rows
assert grid == [[0]] * 2 + [[1]] * 3
assert result == ([[0]] * 2, None)
assert result == {"rows": [[0]] * 2}
assert result == [*[[0]] * 2, [1]]
found = [0] in [[0]] * 2
if first == second == [[]] * count:
    pass

# These lists are kept, or passed to code that can change them.
assert (grid := [[0]] * 2) == rows  # B915: 16
assert fill([[0]] * 2) == rows  # B915: 12
assert Grid(rows=[[0]] * 2).total == 0  # B915: 17
same = grid == rows and [[0]] * 2  # B915: 24
