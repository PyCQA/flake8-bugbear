import termios


def expected_to_raise(raises, config, key, value):
    # directly in a `try` or `with` block, names, attributes and subscripts may be
    # listed only to see whether looking them up raises
    try:
        termios.tcgetattr, termios.tcsetattr
    except AttributeError:
        pass
    try:
        [config["host"], config["port"]]
    except KeyError:
        pass
    try:
        unicode, long
    except NameError:
        pass
    with raises(TypeError):
        {key: value}
    with raises(TypeError):
        {*value}


async def expected_to_raise_async(raises, config):
    async with raises(AttributeError):
        config.host, config.port


def still_useless(raises, config, connect):
    # a dangling comma: the call was meant to be a statement of its own
    try:
        connect(),  # B018: 8, "Tuple"
    except OSError:
        pass
    # constants can't raise
    try:
        (1, 2)  # B018: 8, "Tuple"
    except ValueError:
        [1, "a"]  # B018: 8, "List"
    with raises(ValueError):
        (1, -2)  # B018: 8, "Tuple"


def missing_assert(self, a, b):
    with self.subTest():
        a == b, "should match"  # B018: 8, "Tuple"
    try:
        a == b, "should match"  # B018: 8, "Tuple"
    except ValueError:
        pass


def not_directly_in_the_block(raises, config):
    with raises(AttributeError):
        if config:
            config.host, config.port  # B018: 12, "Tuple"
        for _ in config:
            [config.host]  # B018: 12, "List"


def outside(config, key):
    config.host, config.port  # B018: 4, "Tuple"
    {key}  # B018: 4, "Set"
    {key: config}  # B018: 4, "Dict"
