class LazyTypeAlias:
    # the value and the bounds of a `type` alias are only evaluated on demand
    def in_alias(x): ...  # B902: 17, "'x'", "instance", "self"

    type Alias = in_alias(1)

    def in_bound(x): ...  # B902: 17, "'x'", "instance", "self"

    type Other[T: in_bound(1)] = list[T]

    # the alias takes the name
    def renamed(x): ...  # B902: 16, "'x'", "instance", "self"

    type renamed = int
    value = renamed(1)
