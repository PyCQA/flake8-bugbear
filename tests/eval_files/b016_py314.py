# A t-string is a Template object, not an exception.
raise t"bad value: {value}"  # B016: 0
raise t""  # B016: 0
raise t"bad {name}: " + t"{value}"  # B016: 0

raise ValueError(t"bad value: {value}")
raise render(t"bad value: {value}")
raise error + t"bad value: {value}"
raise t"{error}".interpolations[0].value
