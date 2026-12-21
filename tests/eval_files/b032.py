"""
Should emit B032 on the marked lines.
"""

# Flag these
dct = {"a": 1}

dct["b"]: 2 # B032: 0
dct.b: 2 # B032: 0

dct["b"]: "test" # B032: 0
dct.b: "test" # B032: 0

test = "test"
dct["b"]: test # B032: 0
dct["b"]: test.lower() # B032: 0
dct.b: test # B032: 0
dct.b: test.lower() # B032: 0

settings["server"]["port"]: 8000  # B032: 0
config.options["timeout"]: 30  # B032: 0
get_settings()["debug"]: True  # B032: 0

config.server.port: 8000  # B032: 0
servers[0].port: 8000  # B032: 0
get_settings().debug: True  # B032: 0

# Assignments with a value are fine.
typed_dct: dict[str, int] = {"a": 1}
typed_dct["b"] = 2
typed_dct.b = 2
settings["server"]["port"] = 8000
config.options["timeout"]: int = 30
config.server.port: int = 8000


class TestClass:
    def test_self(self):
        # Declaring an attribute is different from annotating an item.
        self.test: int
        self.options.timeout: 30  # B032: 8
        self.options["timeout"]: 30  # B032: 8
