from __future__ import annotations

import ast
import builtins
import importlib
import io
import itertools
import os
import re
import site
import subprocess
import sys
import tempfile
import tokenize
import unittest
import warnings
from argparse import Namespace
from pathlib import Path

import pytest
from flake8.exceptions import PluginExecutionFailed

from bugbear import (
    B014_REDUNDANT_EXCEPTIONS,
    BugBearChecker,
    BugBearVisitor,
    _body_shadow_state,
    _implicit_string_concatenations,
    _module_import_names,
    error,
    error_codes,
)

EVAL_FILES_DIR = Path(__file__).parent / "eval_files"

test_files: list[tuple[str, Path]] = sorted(
    (f.stem.upper(), f)
    for f in EVAL_FILES_DIR.iterdir()
    if re.fullmatch(r".*.py", f.name)
)


def check_version(test: str) -> None:
    python_version = re.search(r"(?<=_PY)\d*", test)
    if python_version:
        version_str = python_version.group()
        major, minor = version_str[0], version_str[1:]
        v_i = sys.version_info
        if (v_i.major, v_i.minor) < (int(major), int(minor)):
            pytest.skip(f"python version {v_i} smaller than {major}, {minor}")


@pytest.mark.parametrize(("test", "path"), test_files, ids=[f[0] for f in test_files])
def test_eval(
    test: str,
    path: Path,
):
    check_version(test)

    content = path.read_text()
    expected, options = _parse_eval_file(test, content)
    assert expected
    tuple_expected = [
        (e.lineno, e.col, e.message.format(*e.vars), e.type) for e in expected
    ]

    bbc = BugBearChecker(filename=str(path), options=options)
    # Suppress SyntaxWarnings for B012 tests which intentionally contain
    # return/break/continue in finally blocks (SyntaxWarning in Python 3.14+)
    with warnings.catch_warnings():
        if test.startswith("B012"):
            warnings.filterwarnings("ignore", category=SyntaxWarning)
        errors = [
            e
            for e in bbc.run()
            if (
                test.startswith(e[2][:4])
                or e[2][:4] not in ("B914", "B915", "B916", "B918", "B950")
            )
        ]
    errors.sort()
    assert errors == tuple_expected


@pytest.mark.parametrize(
    "selection, expected_count",
    [([], 0), (["--select=B916"], 1), (["--extend-select=B916"], 1)],
)
def test_b916_selection(tmp_path, selection, expected_count):
    path = tmp_path / "constant.py"
    path.write_text("CONSTANT = []\n")
    result = subprocess.run(
        ["flake8", "--isolated", *selection, str(path)],
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )
    assert not result.stderr
    assert result.stdout.count("B916") == expected_count
    assert result.returncode == (1 if expected_count else 0)


@pytest.mark.parametrize(
    "selection, expected_count",
    [([], 0), (["--select=B915"], 1), (["--extend-select=B915"], 1)],
)
def test_b915_selection(tmp_path, selection, expected_count):
    path = tmp_path / "repeated.py"
    path.write_text("grid = [[0] * 3] * 3\n")
    result = subprocess.run(
        [sys.executable, "-m", "flake8", "--isolated", *selection, str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == bool(expected_count), result.stderr
    assert result.stdout.count("B915") == expected_count


@pytest.mark.parametrize(
    "selection, expected_count",
    [([], 0), (["--select=B917"], 1), (["--extend-select=B917"], 1)],
)
def test_b917_selection(tmp_path, selection, expected_count):
    path = tmp_path / "anchored.py"
    path.write_text("import re\n\nre.match(r'spam', 'subject')\n")
    result = subprocess.run(
        [sys.executable, "-m", "flake8", "--isolated", *selection, str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == bool(expected_count), result.stderr
    assert result.stdout.count("B917") == expected_count


@pytest.mark.parametrize(
    "selection, expected_count",
    [([], 0), (["--select=B918"], 1), (["--extend-select=B918"], 1)],
)
def test_b918_selection(tmp_path, selection, expected_count):
    path = tmp_path / "loop.py"
    path.write_text("for x in range(5):\n    print(x)\nprint(x)\n")
    result = subprocess.run(
        [sys.executable, "-m", "flake8", "--isolated", *selection, str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == bool(expected_count), result.stderr
    assert result.stdout.count("B918") == expected_count


def test_b918_long_elif_chain():
    source = "if condition:\n    for item in items:\n        print(item)\n"
    source += "elif condition:\n    pass\n" * 299
    source += "elif item:\n    print(item)\nelse:\n    print(item)\nprint(item)\n"
    lines = source.splitlines(keepends=True)
    checker = BugBearChecker(
        tree=ast.parse(source), lines=lines, options=Namespace(select=["B918"])
    )
    reports = [error[:2] for error in checker.run() if error[2].startswith("B918")]
    assert reports == [(len(lines), 6)]


@pytest.mark.parametrize("future_annotations", [False, True])
def test_b918_definition_annotations(future_annotations):
    source = "for annotation in [int]:\n    print(annotation)\n"
    source += "def f(value: annotation) -> annotation:\n    pass\n"
    if future_annotations:
        source = "from __future__ import annotations\n" + source
    checker = BugBearChecker(
        tree=ast.parse(source),
        lines=source.splitlines(keepends=True),
        options=Namespace(select=["B918"]),
    )
    reports = [error for error in checker.run() if error[2].startswith("B918")]
    eager_annotations = sys.version_info < (3, 14) and not future_annotations
    assert len(reports) == (2 if eager_annotations else 0)


@pytest.mark.parametrize("code", ["B014", "B047"])
@pytest.mark.parametrize(
    "parameters, binding, expected",
    [
        ("", "from mylib import TimeoutError", 0),
        ("", "class TimeoutError(Exception):\n    pass", 0),
        ("", "TimeoutError = custom_error", 0),
        ("TimeoutError", "", 0),
        ("", "def other(TimeoutError):\n    pass", 1),
        ("", "TimeoutError = custom_error\nfrom builtins import TimeoutError", 1),
        ("", "class Other:\n    def TimeoutError(self):\n        pass", 1),
    ],
)
def test_exception_checks_respect_local_bindings(code, parameters, binding, expected):
    handler = (
        "except (OSError, TimeoutError):\n    pass"
        if code == "B014"
        else "except OSError:\n    pass\nexcept TimeoutError:\n    pass"
    )
    body = f"{binding}\ntry:\n    pass\n{handler}"
    source = f"def f({parameters}):\n" + "\n".join(
        f"    {line}" for line in body.splitlines()
    )
    checker = BugBearChecker(tree=ast.parse(source), lines=source.splitlines(True))
    assert (
        len([error for error in checker.run() if error[2].startswith(code)]) == expected
    )


def _parse_eval_file(test: str, content: str) -> tuple[list[error], Namespace | None]:
    expected: list[error] = []
    options: Namespace | None = None

    for lineno, line in enumerate(content.split("\n"), start=1):
        if line.startswith("# OPTIONS:"):
            assert options is None, (
                "Multiple '# OPTIONS' found in file. You can specify multiple options"
                " in the same line, but if you want something more readable you may"
                " want to upgrade the logic in this function."
            )
            options = eval(f"Namespace({line[10:]})")

        # skip commented out lines
        if not line or (line[0] == "#" and not test.startswith("B950")):
            continue

        # skip lines that *don't* have a comment
        if "#" not in line:
            continue

        # get text between `B\d\d\d:` and (end of line or another comment)
        k = re.findall(r"(B\d\d\d):([^#]*)(?=#|$)", line)
        for err_code, err_args in k:
            # evaluate the arguments as if in a tuple
            args = eval(f"({err_args},)")
            assert args, "you must specify at least column"
            col, *vars = args
            assert isinstance(col, int), "column must be an int"
            error_class = error_codes[err_code]
            expected.append(error_class(lineno, col, vars=vars))
    return expected, options


@pytest.mark.parametrize(
    "source, expected",
    [
        ("for i in xs:\n    for i in ys:\n        print(i)\n    print(i)", ["i"]),
        (
            "for i in xs:\n    for j in ys:\n        for i in zs:\n            print(i)",
            ["i"],
        ),
        ("for i, j in xs:\n    for j, i in ys:\n        print(i, j)", ["j", "i"]),
        ("for i in xs:\n    for first, (*i,) in ys:\n        print(i)", ["i"]),
        (
            "for i in xs:\n    if flag:\n        for i in ys:\n            print(i)",
            ["i"],
        ),
        (
            "async def f():\n    async for i in xs:\n"
            "        for i in ys:\n            print(i)",
            ["i"],
        ),
        (
            "async def f():\n    for i in xs:\n"
            "        async for i in ys:\n            print(i)",
            ["i"],
        ),
        (
            "for i in xs:\n    for i in ys:\n        for i in zs:\n            print(i)",
            ["i", "i"],
        ),
        ("for i in xs:\n    for j in ys:\n        print(i, j)", []),
        ("for i in xs:\n    print(i)\nfor i in ys:\n    print(i)", []),
        ("for _ in xs:\n    for _ in ys:\n        pass", []),
        ("for _unused in xs:\n    for _unused in ys:\n        pass", []),
        ("for obj in xs:\n    for obj.attr in ys:\n        pass", []),
        ("for i in xs:\n    for values[i] in ys:\n        pass", []),
        ("for i in xs:\n    for values[[i for i in zs][0]] in ys:\n        pass", []),
        ("for values[[i for i in zs][0]] in xs:\n    for i in ys:\n        pass", []),
        ("for obj.attr in xs:\n    for obj in ys:\n        pass", []),
        ("for i in xs:\n    values = [i for i in ys]", []),
        ("for i in xs:\n    def f():\n        for i in ys:\n            print(i)", []),
        (
            "for i in xs:\n    async def f():\n"
            "        async for i in ys:\n            print(i)",
            [],
        ),
        ("for i in xs:\n    class C:\n        for i in ys:\n            print(i)", []),
        ("for i in xs:\n    print(i)\nelse:\n    for i in ys:\n        print(i)", []),
        (
            "for i in xs:\n    for j in ys:\n        pass\n"
            "    else:\n        for i in zs:\n            print(i)",
            ["i"],
        ),
    ],
)
def test_nested_loop_bindings(source, expected):
    visitor = BugBearVisitor(filename="example.py", lines=source.splitlines())
    visitor.visit(ast.parse(source))
    errors = [error for error in visitor.errors if error.message.startswith("B045")]
    assert [error.vars[0] for error in errors] == expected


def test_b018_reuses_body_scan_per_scope() -> None:
    from unittest.mock import patch

    source = (
        "def first():\n"
        "    len([])\n"
        "    len([])\n"
        "def second(len):\n"
        "    len([])\n"
        "    len([])\n"
    )
    visitor = BugBearVisitor(filename="example.py", lines=source.splitlines())
    with patch("bugbear._body_shadow_state", wraps=_body_shadow_state) as scan:
        visitor.visit(ast.parse(source))
    assert [e.lineno for e in visitor.errors if e.message.startswith("B018")] == [2, 3]
    assert sum(call.args[2] == "len" for call in scan.call_args_list) == 2


def test_b018_reuses_module_import_scan() -> None:
    from unittest.mock import patch

    scan_counts = []
    for call_count in (1, 3):
        source = "def example():\n" + "    len([])\n" * call_count
        visitor = BugBearVisitor(filename="example.py", lines=source.splitlines())
        with patch("bugbear._module_import_names", wraps=_module_import_names) as scan:
            visitor.visit(ast.parse(source))
        assert sum(error.message.startswith("B018") for error in visitor.errors) == (
            call_count
        )
        scan_counts.append(
            sum(call.args[1] == "builtins" for call in scan.call_args_list)
        )

    assert 0 < scan_counts[0] == scan_counts[1]


@pytest.mark.parametrize(
    ("code", "source", "expected_lines"),
    [
        (
            "B018",
            "def len(x):\n    return x\ndef use(items):\n    global len\n    len(items)\n",
            [],
        ),
        (
            "B018",
            "def len(x):\n"
            "    return x\n"
            "def outer():\n"
            "    from builtins import len\n"
            "    def inner(items):\n"
            "        global len\n"
            "        len(items)\n",
            [],
        ),
        (
            "B018",
            "def outer(len):\n"
            "    def inner(items):\n"
            "        global len\n"
            "        len(items)\n",
            [4],
        ),
        (
            "B018",
            "def custom(x):\n"
            "    return x\n"
            "def use(items):\n"
            "    global len\n"
            "    len = custom\n"
            "    len(items)\n",
            [],
        ),
        (
            "B046",
            "class dict:\n"
            "    @staticmethod\n"
            "    def fromkeys(keys, val):\n"
            "        return {}\n"
            "def use(keys):\n"
            "    global dict\n"
            "    dict.fromkeys(keys, [])\n",
            [],
        ),
    ],
)
def test_global_declarations_restore_module_shadow_state(
    code: str, source: str, expected_lines: list[int]
) -> None:
    visitor = BugBearVisitor(filename="example.py", lines=source.splitlines())
    visitor.visit(ast.parse(source))
    assert [
        e.lineno for e in visitor.errors if e.message.startswith(code)
    ] == expected_lines


@pytest.mark.parametrize(
    ("code", "source", "expected_lines"),
    [
        (
            "B031",
            "from itertools import groupby\n"
            "def f(sorted, items):\n"
            "    for _, group in groupby(items):\n"
            "        group = sorted(group)\n"
            "        list(group)\n"
            "        list(group)\n"
            "    from builtins import sorted\n",
            [5, 6],
        ),
        (
            "B031",
            "from itertools import groupby\n"
            "def f(sorted, items):\n"
            "    from builtins import sorted\n"
            "    for _, group in groupby(items):\n"
            "        group = sorted(group)\n"
            "        list(group)\n"
            "        list(group)\n",
            [],
        ),
        (
            "B018",
            "class C:\n"
            "    len([])\n"
            "    def len(self):\n"
            "        return 0\n",
            [2],
        ),
        (
            "B018",
            "class C:\n"
            "    def len(self):\n"
            "        return 0\n"
            "    len([])\n",
            [],
        ),
        (
            "B018",
            "import mylib\n"
            "def f(xs):\n"
            "    for x in xs:\n"
            "        len(x)\n"
            "        from mylib import len\n",
            [],
        ),
        (
            "B018",
            "import mylib\n"
            "def g(xs):\n"
            "    while True:\n"
            "        sorted(xs)\n"
            "        sorted = mylib.sort_in_place\n",
            [],
        ),
        (
            "B018",
            "class C:\n"
            "    if len := make():\n"
            "        len([])\n"
            "    while sorted := make():\n"
            "        sorted([])\n",
            [],
        ),
        (
            "B018",
            "class C:\n"
            "    try:\n"
            "        from mylib import len\n"
            "        setup()\n"
            "    except ValueError:\n"
            "        len([])\n"
            "    else:\n"
            "        if flag:\n"
            "            len([])\n"
            "    finally:\n"
            "        if flag:\n"
            "            len([])\n",
            [],
        ),
        (
            "B018",
            "class C:\n"
            "    try:\n"
            "        setup()\n"
            "    except ValueError:\n"
            "        len = make()\n"
            "    else:\n"
            "        if flag:\n"
            "            len([])\n",
            [8],
        ),
        (
            "B018",
            "class C:\n"
            "    match value:\n"
            "        case 1 if len := make():\n"
            "            len([])\n"
            "        case 2:\n"
            "            sorted = make()\n"
            "        case _:\n"
            "            sorted([])\n",
            [8],
        ),
        (
            "B018",
            "def f(flag):\n"
            "    if flag:\n"
            "        from mylib import len\n"
            "    else:\n"
            "        len([])\n",
            [],
        ),
        (
            "B031",
            "from itertools import groupby\n"
            "def f(items):\n"
            "    for _, group in groupby(items):\n"
            "        from mylib import sorted\n"
            "        group = sorted(group)\n"
            "        list(group)\n"
            "        list(group)\n",
            [6, 7],
        ),
    ],
)
def test_local_shadow_state_uses_binding_at_call(
    code: str, source: str, expected_lines: list[int]
) -> None:
    visitor = BugBearVisitor(filename="example.py", lines=source.splitlines())
    visitor.visit(ast.parse(source))
    assert [
        e.lineno for e in visitor.errors if e.message.startswith(code)
    ] == expected_lines


@pytest.mark.parametrize(
    ("code", "source", "expected_lines"),
    [
        (
            "B905",
            "if flag:\n    def zip(a, b):\n        return []\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if flag:\n    class zip:\n        pass\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if flag:\n    from helpers import zip\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if flag:\n    import custom_zip as zip\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if flag:\n    for zip in items:\n        pass\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if flag:\n    with ctx() as zip:\n        pass\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if (zip := custom_zip):\n    _ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "try:\n    step()\nexcept ValueError as zip:\n    pass\n_ = zip([1], [2])\n",
            [5],
        ),
        (
            "B905",
            "match value:\n    case zip:\n        pass\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "match value:\n    case [*zip]:\n        pass\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "match value:\n    case {**zip}:\n        pass\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if flag:\n    zip += other\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if (zip := zip):\n    pass\n_ = zip([1], [2])\n",
            [3],
        ),
        (
            "B905",
            "a, zip = zip\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "a = zip = zip\n_ = zip([1], [2])\n",
            [2],
        ),
        (
            "B905",
            "try:\n    step()\nexcept* ValueError as zip:\n    pass\n_ = zip([1], [2])\n",
            [5],
        ),
        (
            "B905",
            "def f(x=(zip := custom_zip)):\n    pass\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "class C(metaclass=(zip := Meta)):\n    pass\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if flag:\n    from itertools import zip_longest as zip\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if flag:\n    from .itertools import izip as zip\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B905",
            "if sys.version_info < (3,):\n"
            "    from itertools import izip as zip\n"
            "_ = zip([1], [2])\n",
            [3],
        ),
        (
            "B905",
            "try:\n    from future_builtins import zip\nexcept ImportError:\n    pass\n"
            "_ = zip([1], [2])\n",
            [5],
        ),
        (
            "B905",
            "if flag:\n    from six.moves import urllib as zip\n_ = zip([1], [2])\n",
            [],
        ),
        (
            "B018",
            "try:\n    from six.moves import imap as map\nexcept ImportError:\n    pass\n"
            "map(print, items)\n",
            [5],
        ),
        (
            "B031",
            "from itertools import groupby\n"
            "if flag:\n"
            "    from itertools import chain as groupby\n"
            "def f(items):\n"
            "    for _, group in groupby(items):\n"
            "        list(group)\n",
            [],
        ),
        (
            "B909",
            "if flag:\n"
            "    def iter(xs):\n"
            "        return xs\n"
            "items = [1, 2]\n"
            "for x in iter(items):\n"
            "    items.append(x)\n",
            [],
        ),
        (
            "B909",
            "items = [1, 2]\n"
            "for x in iter(items):\n"
            "    items.append(x)\n"
            "if flag:\n"
            "    def iter(xs):\n"
            "        return xs\n",
            [3],
        ),
    ],
)
def test_compound_module_level_rebinding(
    code: str, source: str, expected_lines: list[int]
) -> None:
    visitor = BugBearVisitor(filename="example.py", lines=source.splitlines())
    visitor.visit(ast.parse(source))
    assert [
        e.lineno for e in visitor.errors if e.message.startswith(code)
    ] == expected_lines


# Not every platform has these.
B014_PLATFORM_EXCEPTIONS = frozenset(
    {"WindowsError", "resource.error", "signal.ItimerError"}
)


@pytest.mark.parametrize(
    ("primary", "name"),
    sorted(
        (primary, name)
        for primary, names in B014_REDUNDANT_EXCEPTIONS.items()
        for name in names
    ),
)
def test_b014_redundant_exceptions_are_real(primary, name):
    module, _, attribute = name.rpartition(".")
    try:
        exception = getattr(importlib.import_module(module or "builtins"), attribute)
    except (ImportError, AttributeError):
        if name not in B014_PLATFORM_EXCEPTIONS:
            raise
        pytest.skip(f"{name} does not exist on this platform")
    assert issubclass(exception, getattr(builtins, primary))


@pytest.mark.parametrize("star", ["", "*"])
def test_b025_message(star):
    source = (
        f"try:\n    pass\nexcept{star} ValueError:\n    pass\n"
        f"except{star} ValueError:\n    pass\n"
    )
    bbc = BugBearChecker(
        tree=ast.parse(source), filename="example.py", lines=source.splitlines(True)
    )
    assert [e[2] for e in bbc.run()] == [
        "B025 Exception `ValueError` has been caught multiple times. Only the first"
        f" except{star} ValueError will be considered and all other except{star}"
        " ValueError catches can be safely removed."
    ]


class BugbearTestCase(unittest.TestCase):
    maxDiff = None

    def errors(self, *errors):
        return [BugBearChecker.adapt_error(e) for e in errors]

    # manual permutations to save overhead when doing >60k permutations
    # see format spec at
    # https://docs.python.org/3/library/string.html#format-specification-mini-language
    def test_b907_format_specifier_permutations(self):
        visitor = BugBearVisitor(filename="", lines="")

        for fields in itertools.product(
            (None, "x"),  # fill (any character)
            (None, *"<>=^"),  # align
            (None, *"+- "),  # sign
            (None, "z"),  # z_letter
            (None, "#"),  # pound_sign
            (None, "0"),  # zero
            (None, *"19"),  # width
            (None, *"_,"),  # grouping_option
            (None, ".8"),  # precision
            (None, *"bcdeEfFgGnosxX%"),  # type_
        ):
            format_spec = "".join(f for f in fields if f is not None)

            # directly interact with a visitor to save on runtime
            # Assign the f-string so it is not in the module docstring position.
            bbc_string = "_ = f'\"{var:" + format_spec + "}\"'"
            tree = ast.parse(bbc_string)
            visitor.errors = []
            visitor.visit(tree)

            format_string = "'{:" + format_spec + "}'"
            try:
                old = format_string.format("hello")
            except ValueError:
                assert (
                    visitor.errors == []
                ), f"b907 raised for {format_spec!r} not valid for string"
                continue

            new = ("{!r:" + format_spec + "}").format("hello")

            # Preceding the width field by 0 in >=3.10 is valid, but does nothing.
            # The presence of it means likely numeric variable though.
            # A width shorter than the string will look the same, but should not give b907.
            if fields[5] == "0" or fields[6] == "1":
                assert (
                    visitor.errors == []
                ), f"b907 should not raise on questionable case {format_spec}"
            elif old == new:
                assert visitor.errors, (
                    f"b907 not raised for {format_spec} that would look identical"
                    " with !r"
                )
            else:
                assert (
                    visitor.errors == []
                ), f"b907 raised for {format_spec} that would look different with !r"

    def test_b9_select(self):
        filename = EVAL_FILES_DIR / "b950.py"

        mock_options = Namespace(select=["B950"])
        bbc = BugBearChecker(filename=str(filename), options=mock_options)
        errors = list(bbc.run())
        B950 = error_codes["B950"]
        self.assertEqual(
            errors,
            self.errors(
                B950(7, 113, vars=(113, 79)),
                B950(12, 125, vars=(125, 79)),
                B950(14, 125, vars=(125, 79)),
                B950(21, 118, vars=(118, 79)),
                B950(36, 132, vars=(132, 79)),
                B950(37, 140, vars=(140, 79)),
            ),
        )

    def test_b9_extend_select(self):
        filename = EVAL_FILES_DIR / "b950.py"

        # select is always going to have a value, usually the default codes, but can
        # also be empty
        mock_options = Namespace(select=[], extend_select=["B950"])
        bbc = BugBearChecker(filename=str(filename), options=mock_options)
        errors = list(bbc.run())
        B950 = error_codes["B950"]
        self.assertEqual(
            errors,
            self.errors(
                B950(7, 113, vars=(113, 79)),
                B950(12, 125, vars=(125, 79)),
                B950(14, 125, vars=(125, 79)),
                B950(21, 118, vars=(118, 79)),
                B950(36, 132, vars=(132, 79)),
                B950(37, 140, vars=(140, 79)),
            ),
        )

    def test_b950_last_line_without_newline(self):
        # the last line is measured the same whether or not it ends with a newline
        long_line = "x = " + "1" * 83  # 87 characters, just over the 86.9 limit
        mock_options = Namespace(select=["B950"])
        B950 = error_codes["B950"]
        for ending in ("\n", ""):
            with tempfile.TemporaryDirectory() as dirname:
                path = Path(dirname) / "t.py"
                path.write_text("y = 1\n" + long_line + ending)
                bbc = BugBearChecker(filename=str(path), options=mock_options)
                errors = list(bbc.run())
            self.assertEqual(errors, self.errors(B950(2, 87, vars=(87, 79))))

    def test_b950_indented_url_comment(self):
        url_comment = " " * 69 + "# https://example.com/" + "a" * 30
        mock_options = Namespace(select=["B950"])
        for ending in ("\n", "", "  \n"):
            with tempfile.TemporaryDirectory() as dirname:
                path = Path(dirname) / "t.py"
                path.write_text("y = 1\n" + url_comment + ending)
                bbc = BugBearChecker(filename=str(path), options=mock_options)
                errors = list(bbc.run())
            self.assertEqual(errors, [], repr(ending))

    def test_b914_select(self):
        filename = EVAL_FILES_DIR / "b914.py"

        for mock_options in (
            Namespace(select=["B914"]),
            Namespace(select=[], extend_select=["B914"]),
        ):
            bbc = BugBearChecker(filename=str(filename), options=mock_options)
            lines = [e[0] for e in bbc.run() if e[2].startswith("B914")]
            self.assertEqual(
                lines,
                [7, 8, 9, 10, 11, 12, 13, 14, 16, 20, 21, 22, 23, 24, 25, 47, 50]
                + [68, 69, 70, 71, 74, 74, 84, 87, 93, 101],
            )

    def test_b914_file_tokens(self):
        # the tokens flake8 gives the plugin are used as they are
        filename = EVAL_FILES_DIR / "b914.py"
        source = filename.read_text()
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
        mock_options = Namespace(select=["B914"])

        def run(**kwargs):
            bbc = BugBearChecker(filename=str(filename), options=mock_options, **kwargs)
            return [e[:2] for e in bbc.run() if e[2].startswith("B914")]

        self.assertEqual(run(file_tokens=tokens), run())
        self.assertTrue(run(file_tokens=tokens))
        self.assertEqual(run(file_tokens=[]), [])

    def test_b914_noqa(self):
        # `# noqa` works on the line of the pair, which is what is reported
        source = (
            "values = [\n"
            '    "first part of a long string "\n'
            '    "second part "\n'
            '    "x" "y"  # noqa: B914\n'
            "]\n"
            "other = [\n"
            '    "first part of a long string "\n'
            '    "second part "\n'
            '    "x" "y"\n'
            "]\n"
        )
        with tempfile.TemporaryDirectory() as dirname:
            path = Path(dirname) / "t.py"
            path.write_text(source)
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "flake8",
                    "--select=B914",
                    "--format=%(row)d:%(col)d",
                    str(path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(
            [line.split(":") for line in result.stdout.splitlines()],
            [["9", "5"]],
        )

    def test_b914_not_selected(self):
        filename = EVAL_FILES_DIR / "b914.py"

        mock_options = Namespace(select=["B950"])
        bbc = BugBearChecker(filename=str(filename), options=mock_options)
        self.assertFalse([e for e in bbc.run() if e[2].startswith("B914")])

    def test_b950_max_doc_length_unset(self):
        # without `max-doc-length`, docstrings and comments use `max-line-length`
        filename = EVAL_FILES_DIR / "b950_max_doc_length.py"

        for mock_options in (
            Namespace(select=["B950"]),
            Namespace(select=["B950"], max_doc_length=None),
        ):
            bbc = BugBearChecker(filename=str(filename), options=mock_options)
            self.assertEqual(
                [e[0] for e in bbc.run() if e[2].startswith("B950")],
                [11, 13, 16, 18, 24, 28, 31, 36, 43, 48, 51, 53],
            )

    def test_b950_max_doc_length_larger_than_max_line_length(self):
        filename = EVAL_FILES_DIR / "b950_max_doc_length.py"

        mock_options = Namespace(select=["B950"], max_doc_length=100)
        bbc = BugBearChecker(filename=str(filename), options=mock_options)
        # code lines over `max-line-length` + 10% (11, 18, 43) and the only doc lines
        # over `max-doc-length` + 10% (16, 53)
        self.assertEqual(
            [e[0] for e in bbc.run() if e[2].startswith("B950")], [11, 16, 18, 43, 53]
        )

    def test_b912_suppressed_on_pre_3_14(self):
        # `map(strict=...)` only exists on Python 3.14+, so the check should
        # be a noop on older interpreters.
        from unittest.mock import patch

        import bugbear

        filename = EVAL_FILES_DIR / "b912_py314.py"
        with patch.object(bugbear.sys, "version_info", (3, 13, 0, "final", 0)):
            bbc = BugBearChecker(filename=str(filename))
            errors = [e for e in bbc.run() if e[2].startswith("B912")]
        self.assertEqual(errors, [])

    def test_b912_emitted_on_3_14(self):
        from unittest.mock import patch

        import bugbear

        filename = EVAL_FILES_DIR / "b912_py314.py"
        with patch.object(bugbear.sys, "version_info", (3, 14, 0, "final", 0)):
            bbc = BugBearChecker(filename=str(filename))
            errors = [e for e in bbc.run() if e[2].startswith("B912")]
        self.assertEqual(len(errors), 2)

    def test_b9_flake8_next_default_options(self):
        filename = EVAL_FILES_DIR / "b950.py"

        # in flake8 next, unset select / extend_select will be `None` to
        # signify the default values
        mock_options = Namespace(select=None, extend_select=None)
        bbc = BugBearChecker(filename=str(filename), options=mock_options)
        errors = list(bbc.run())
        self.assertEqual(errors, [])

    def test_recursion_error_is_wrapped(self):
        from unittest.mock import patch

        bbc = BugBearChecker(filename=str(EVAL_FILES_DIR / "b001.py"))
        with patch.object(BugBearVisitor, "visit", side_effect=RecursionError("boom")):
            with self.assertRaises(PluginExecutionFailed) as excinfo:
                list(bbc.run())

        self.assertEqual(excinfo.exception.filename, str(EVAL_FILES_DIR / "b001.py"))
        self.assertEqual(excinfo.exception.plugin_name, "flake8-bugbear")
        self.assertIsInstance(excinfo.exception.original_exception, RecursionError)

    def test_selfclean_bugbear(self):
        filename = Path(__file__).absolute().parent.parent / "bugbear.py"
        proc = subprocess.run(
            ["flake8", str(filename)],
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout.decode("utf8"))
        self.assertEqual(proc.stdout, b"")
        self.assertEqual(proc.stderr, b"")

    def test_selfclean_test_bugbear(self):
        filename = Path(__file__).absolute()
        proc = subprocess.run(
            ["flake8", str(filename)],
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout.decode("utf8"))
        self.assertEqual(proc.stdout, b"")
        self.assertEqual(proc.stderr, b"")


class TestFuzz(unittest.TestCase):
    from hypothesis import HealthCheck, given, settings
    from hypothesmith import from_grammar

    @pytest.mark.filterwarnings("ignore::SyntaxWarning")
    @settings(suppress_health_check=[HealthCheck.too_slow])
    @given(from_grammar().map(ast.parse))
    def test_does_not_crash_on_any_valid_code(self, syntax_tree):
        # Given any syntatically-valid source code, flake8-bugbear should
        # not crash.  This tests doesn't check that we do the *right* thing,
        # just that we don't crash on valid-if-poorly-styled code!
        BugBearVisitor(filename="<string>", lines=[]).visit(syntax_tree)

    def test_does_not_crash_on_site_code(self):
        # Because the generator isn't perfect, we'll also test on all the code
        # we can easily find in our current Python environment - this includes
        # the standard library, and all installed packages.
        for base in sorted(set(site.PREFIXES)):
            for dirname, _, files in os.walk(base):
                for f in files:
                    if f.endswith(".py"):
                        BugBearChecker(filename=str(Path(dirname) / f))

    def test_does_not_crash_on_tuple_expansion_in_except_statement(self):
        # akin to test_does_not_crash_on_any_valid_code
        # but targets a rare case that's not covered by hypothesmith.from_grammar
        # see https://github.com/PyCQA/flake8-bugbear/issues/153
        syntax_tree = ast.parse(
            "grey_list = (ValueError,)\n"
            "black_list = (TypeError,)\n"
            "try:\n"
            "    int('1e3')\n"
            "except (*grey_list, *black_list):\n"
            "     print('error caught')"
        )
        BugBearVisitor(filename="<string>", lines=[]).visit(syntax_tree)

    def test_does_not_crash_on_call_in_except_statement(self):
        # akin to test_does_not_crash_on_tuple_expansion_in_except_statement
        # see https://github.com/PyCQA/flake8-bugbear/issues/171
        syntax_tree = ast.parse(
            "foo = lambda: IOError\ntry:\n    ...\nexcept (foo(),):\n    ...\n"
        )
        BugBearVisitor(filename="<string>", lines=[]).visit(syntax_tree)

    def test_does_not_crash_on_short_tuple_target_in_groupby(self):
        syntax_tree = ast.parse(
            "import itertools\n"
            "for () in itertools.groupby([]):\n"
            "    pass\n"
            "for (k,) in itertools.groupby([]):\n"
            "    pass\n"
            "for [k] in itertools.groupby([]):\n"
            "    pass\n"
        )
        BugBearVisitor(filename="<string>", lines=[]).visit(syntax_tree)


@pytest.mark.parametrize(
    "source, expected",
    [
        ('x = ["a" "b"]', [(1, 5)]),
        ('x = ["a",\n     "b" "c"]', [(2, 5)]),
        ('x = ["a"\n     "b"]', []),
        ('x = "a" "b"', []),
        ('x = ("a" "b")', []),
        ('x = ("a" "b",)', [(1, 5)]),
        ('x = ["a" "b"\n     "c" "d"]', [(1, 5)]),
        # the pair is not on the first line of the run
        ('x = ["a"\n     "b"\n     "c" "d"]', [(3, 5)]),
        ('x = ["a"\n     "b" "c"\n     "d" "e"]', [(2, 5)]),
        # `match` and `case` are statements, other names are calls
        ('match ("a" "b"):\n    case ("a" "b"):\n        pass', []),
        ('match x:\n    case ("a", "b" "c"):\n        pass', [(2, 15)]),
        ('f ("a" "b")', [(1, 3)]),
        # strings in brackets that are inside a string are not looked at
        ("x = [f\"{'a' 'b'}\"]", []),
        # not valid python, there is nothing to report
        ('x = ["a" "b"', []),
        ("x = (", []),
        ("", []),
    ],
)
def test_implicit_string_concatenations(source, expected):
    assert list(_implicit_string_concatenations(source)) == expected
