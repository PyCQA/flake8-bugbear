"""B003 warns when an assignment replaces the environment mapping."""

import os
from os import environ

os.environ = {}  # B003: 0
snapshot = os.environ = {}  # B003: 11
os.environ = snapshot = {}  # B003: 0
os.environ: dict[str, str] = {}  # B003: 0
name, (path, os.environ) = read_config()  # B003: 13

# Updating an entry and declaring a type do not replace the mapping.
os.environ["LANG"] = "C"
key, os.environ["LANG"] = "LANG", "C"
os.environ |= {"LANG": "C"}
os.environ: dict[str, str]  # B032: 0
environ = {}  # that's fine, assigning a new meaning to the module-level name


class Object:
    os = None


o = Object()
o.os.environ = {}
