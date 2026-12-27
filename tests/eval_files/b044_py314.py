# Even an empty t-string produces a truthy Template object.
assert t""  # B044: 0, "t-string", "the condition"
assert t"{value}"  # B044: 0, "t-string", "the condition"
assert (message := t"got {value}")  # B044: 0, "t-string", "the condition"

assert value, t"got {value}"
assert t"{value}".interpolations == expected
assert f"{value}"
