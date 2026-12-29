"""
Should emit:
B016 - on the marked lines
"""

raise False  # B016: 0
raise 1  # B016: 0
raise "string"  # B016: 0
fstring = "fstring"
raise f"fstring {fstring}"  # B016: 0
raise Exception(False)
raise Exception(1)
raise Exception("string")
raise Exception(f"fstring {fstring}")
raise b"bytes"  # B016: 0
raise ...  # B016: 0
raise Exception(b"bytes")
raise Exception(...)

# A container is not an exception, even if its elements are.
raise (ValueError, "bad input")  # B016: 0
raise [ValueError()]  # B016: 0
raise {"error": message}  # B016: 0
raise {ValueError}  # B016: 0

raise ValueError((code, message))
raise ValueError({"error": message})
raise errors[0]

# A formatted string is still a string.
raise "bad value: %s" % value  # B016: 0
raise "bad value: {}".format(value)  # B016: 0
raise "bad value: {value}".format_map(data)  # B016: 0
raise f"bad %s: {value}" % name  # B016: 0

raise "bad value: " + value  # B016: 0
raise "bad value: " + str(value) + "!"  # B016: 0
raise f"bad {name}: " + value  # B016: 0
raise "bad value: %s" % value + "!"  # B016: 0
raise "bad value: {}".format(value) + "!"  # B016: 0

raise ValueError("bad value: " + value)
raise error + value
raise error + "bad value"
raise make_error("bad value") + value
raise (ValueError,) + errors
raise ValueError("bad value: %s" % value)
raise ValueError("bad value: {}".format(value))
raise ValueError("bad value: {value}".format_map(data))
raise error % value
raise errors.format(value)
raise errors.format_map(data)
raise f"{obj}".format_map(data)
raise "bad value".to_exception()
