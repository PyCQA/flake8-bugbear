from __future__ import annotations

import ast
import builtins
import io
import itertools
import logging
import math
import re
import symtable
import sys
import tokenize
import unicodedata
import warnings
from argparse import Namespace
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import suppress
from functools import lru_cache
from keyword import iskeyword
from typing import Any, NamedTuple, Protocol, Self, cast

import pycodestyle  # type: ignore
from attrs import define, field
from flake8.exceptions import PluginExecutionFailed

__version__ = "26.12.30"

LOG = logging.getLogger("flake8.bugbear")
CONTEXTFUL_NODES = (
    ast.Module,
    ast.ClassDef,
    ast.AsyncFunctionDef,
    ast.FunctionDef,
    ast.Lambda,
    ast.ListComp,
    ast.SetComp,
    ast.DictComp,
    ast.GeneratorExp,
)
FUNCTION_NODES = (ast.AsyncFunctionDef, ast.FunctionDef, ast.Lambda)
EAGER_COMPREHENSION_NODES = (ast.ListComp, ast.SetComp, ast.DictComp)
COMPREHENSION_NODES = (*EAGER_COMPREHENSION_NODES, ast.GeneratorExp)
B023_ITERATOR_CONSUMERS = {
    "all",
    "any",
    "dict",
    "frozenset",
    "list",
    "max",
    "min",
    "next",
    "set",
    "sorted",
    "sum",
    "tuple",
}
# Calls that are done with the function passed as `key=` once they return
B023_KEY_BUILTINS = {"max", "min", "sorted"}
B023_KEY_HEAPQ_FUNCTIONS = {"nlargest", "nsmallest"}
B023_ITERTOOLS_FUNCTIONS = {
    "accumulate",
    "dropwhile",
    "filterfalse",
    "groupby",
    "starmap",
    "takewhile",
}
# Python 2 compatibility imports like itertools.izip fail on Python 3,
# and six.moves.zip is the builtin.
PY2_BUILTIN_MODULES = {"future_builtins", "itertools", "six.moves"}
# With B023_ITERTOOLS_FUNCTIONS, the calls that return a lazy iterator
B023_LAZY_BUILTINS = {"enumerate", "filter", "iter", "map", "zip"}
ABC_ABSTRACT_DECORATORS = {
    "abstractclassmethod",
    "abstractmethod",
    "abstractproperty",
    "abstractstaticmethod",
}
# Position of the function that each method calls
B023_UNITTEST_METHODS = {
    "assertRaises": 1,
    "assertRaisesRegex": 2,
    "assertWarns": 1,
    "assertWarnsRegex": 2,
}
FUNCTIONS_WITHOUT_SIDE_EFFECTS = (
    "all",
    "any",
    "dict",
    "frozenset",
    "isinstance",
    "issubclass",
    "len",
    "max",
    "min",
    "repr",
    "set",
    "sorted",
    "str",
    "tuple",
)
B019_ENUM_BASES = {"Enum", "IntEnum", "StrEnum", "ReprEnum", "Flag", "IntFlag"}
B042_EXCEPTION_SUFFIXES = ("Exception", "Error", "Warning", "ExceptionGroup")
B042_NON_EXCEPTION_BASES = frozenset({
    "object",
    "ABC",
    "AbstractContextManager",
    "AbstractAsyncContextManager",
    "ContextManager",
    "AsyncContextManager",
    "Protocol",
    "TypedDict",
    "NamedTuple",
    "Enum",
    "IntEnum",
    "StrEnum",
    "Flag",
    "IntFlag",
})
BUILTIN_EXCEPTION_NAMES = frozenset(
    name
    for name in dir(builtins)
    if isinstance(getattr(builtins, name), type)
    and issubclass(getattr(builtins, name), BaseException)
)
# Arithmetic operators whose result is all a statement like `a * b` produces.
# Shifts, bitwise operators and `@` are left out: libraries overload them for
# their side effects, such as Airflow's `task1 >> task2`.
B018_ARITHMETIC_OPERATORS = (
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
)
# Builtins that return a lazy iterator, so `map(print, items)` as a statement
# never calls `print`. `iter` is left out: `iter(x)` calls `x.__iter__()` right
# away, which is what a bare `iter(x)` is usually for.
B018_LAZY_FUNCTIONS = ("enumerate", "filter", "map", "reversed", "zip")
# The FUNCTIONS_WITHOUT_SIDE_EFFECTS that go through their only positional
# argument, so they run a generator expression given there.
B018_ITERATING_FUNCTIONS = (
    "all",
    "any",
    "dict",
    "frozenset",
    "max",
    "min",
    "set",
    "sorted",
    "tuple",
)
B015_RAISING_OPERATORS = (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn)
B018_DISPLAYS = (ast.List, ast.Set, ast.Dict, ast.Tuple)
# Everything a dict comprehension key can consist of without being computed anew
# for each item, as long as its names aren't bound by the comprehension.
B035_STATIC_NODES = (
    ast.Attribute,
    ast.BinOp,
    ast.BoolOp,
    ast.Constant,
    ast.FormattedValue,
    ast.JoinedStr,
    ast.Name,
    ast.Slice,
    ast.Subscript,
    ast.Tuple,
    ast.UnaryOp,
    ast.boolop,
    ast.expr_context,
    ast.operator,
    ast.unaryop,
)
B018_RAISING_BLOCKS = (
    ast.Try,
    ast.With,
    ast.AsyncWith,
    ast.TryStar,
)
B908_pytest_functions = {"raises", "warns"}
# Decorators that turn a generator into a coroutine, so its caller gets the value
# it returns, as (package, module, name).
B901_COROUTINE_DECORATORS = (
    ("twisted.internet", "defer", "inlineCallbacks"),
    ("tornado", "gen", "coroutine"),
)
B908_unittest_methods = {
    "assertRaises",
    "assertRaisesRegex",
    "assertRaisesRegexp",
    "assertWarns",
    "assertWarnsRegex",
}

B902_default_decorators = {"classmethod"}


class Context(NamedTuple):
    node: ast.AST
    stack: list[ast.AST]


def _has_generator(function: ast.Lambda) -> bool:
    """Can calling ``function`` return a generator that runs its body later?"""
    return any(
        isinstance(child, (ast.Yield, ast.YieldFrom, ast.GeneratorExp))
        for child in ast.walk(function.body)
    )


def _defines_a_generator(function_node: ast.FunctionDef) -> bool:
    """Does this function's own body contain a yield? (nested ones do not count)"""
    stack: list[ast.AST] = []
    stack.extend(function_node.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.Yield, ast.YieldFrom)):
            return True
        if isinstance(node, FUNCTION_NODES):
            continue
        stack.extend(ast.iter_child_nodes(node))
    return False


def _before_loop_exit(body: list[ast.stmt]) -> Iterator[ast.AST]:
    """Nodes that can only run in the last iteration of this loop."""
    exits = _always_leaves(body)
    for stmt in reversed(body):
        if exits:
            # A continue can take earlier stores into another iteration.
            nodes = list(ast.walk(stmt))
            if not any(isinstance(node, ast.Continue) for node in nodes):
                yield from nodes
                continue
            exits = False
        # A break in a nested loop doesn't end this one.
        if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While, *FUNCTION_NODES)):
            continue
        for block in (
            stmt,
            *getattr(stmt, "handlers", ()),
            *getattr(stmt, "cases", ()),
        ):
            for name in ("body", "orelse", "finalbody"):
                yield from _before_loop_exit(getattr(block, name, []))


def _is_rebound(
    name: str,
    names_used: dict[str, list[ast.Name]],
    parents: dict[int, ast.AST],
    definitions: list[ast.FunctionDef | ast.Lambda],
) -> bool:
    """Is `name` bound anywhere in this scope other than by the definitions?"""
    return any(
        isinstance(reference.ctx, (ast.Store, ast.Del))
        and _assigned_lambda(parents[id(reference)])[1] not in definitions
        for reference in names_used.get(name, ())
    )


def _assigned_lambda(node: ast.AST) -> tuple[str, ast.Lambda | None]:
    """The name and the lambda if `node` is ``name = lambda: ...``."""
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target = node.targets[0]
    elif isinstance(node, ast.AnnAssign):
        target = node.target
    else:
        return "", None
    if isinstance(target, ast.Name) and isinstance(node.value, ast.Lambda):
        return target.id, node.value
    return "", None


@define(slots=False, unsafe_hash=False)
class BugBearChecker:
    name = "flake8-bugbear"
    version = __version__

    tree: ast.AST | None = field(default=None)
    filename: str = field(default="(none)")
    lines: list[str] | None = field(default=None)
    max_line_length: int = field(default=79)
    visitor: type[BugBearVisitor] = field(init=False, factory=lambda: BugBearVisitor)
    options: Namespace | None = field(default=None)
    # flake8 passes the tokens it already has, so B914 doesn't tokenize again
    file_tokens: list[tokenize.TokenInfo] | None = field(
        default=None, repr=False, eq=False
    )

    def run(self) -> Iterable[tuple[int, int, str, type]]:
        if not self.tree or not self.lines:
            self.load_file()

        if self.tree is None or self.lines is None:
            return

        if self.options and hasattr(self.options, "extend_immutable_calls"):
            b008_b039_extend_immutable_calls = set(self.options.extend_immutable_calls)
        else:
            b008_b039_extend_immutable_calls = set()

        b902_classmethod_decorators: set[str] = B902_default_decorators
        if self.options and hasattr(self.options, "classmethod_decorators"):
            b902_classmethod_decorators = set(self.options.classmethod_decorators)

        visitor = self.visitor(
            filename=self.filename,
            lines=self.lines,
            b008_b039_extend_immutable_calls=b008_b039_extend_immutable_calls,
            b902_classmethod_decorators=b902_classmethod_decorators,
        )
        try:
            visitor.visit(self.tree)
            loop_variable_errors = []
            if isinstance(self.tree, ast.Module) and self.should_warn("B918"):
                loop_variable_errors = _b918_errors(self.tree)
        except RecursionError as exc:
            raise PluginExecutionFailed(self.filename, self.name, exc) from exc
        for e in itertools.chain(
            visitor.errors,
            loop_variable_errors,
            self.gen_line_based_checks(),
            self.gen_token_based_checks(),
        ):
            if self.should_warn(e.message[:4]):
                yield self.adapt_error(e)

    def _doc_line_numbers(self) -> set[int]:
        """Return the line numbers that pycodestyle's W505 treats as documentation.

        These are lines holding only a comment and lines of a string or bytes literal
        that is a statement on its own (docstrings), but not trailing comments or
        strings that are part of code, even code after a `;` on the same line.
        """
        doc_lines: set[int] = set()
        if self.tree is None or self.lines is None:
            return set()
        for node in ast.walk(self.tree):
            if (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, (str, bytes))
                and not self.lines[node.lineno - 1][: node.col_offset].strip()
                and self._only_comment_after(node.value)
            ):
                doc_lines.update(range(node.lineno, (node.end_lineno or 0) + 1))
        with suppress(tokenize.TokenError, SyntaxError):
            for token in tokenize.generate_tokens(
                io.StringIO("".join(self.lines)).readline
            ):
                if (
                    token.type == tokenize.COMMENT
                    and not token.line[: token.start[1]].strip()
                ):
                    doc_lines.add(token.start[0])
        return doc_lines

    def _only_comment_after(self, node: ast.expr) -> bool:
        """Whether nothing but a comment follows `node` on its last line."""
        if self.lines is None:
            return False
        line = self.lines[(node.end_lineno or node.lineno) - 1].encode()
        rest = line[node.end_col_offset or 0 :].decode(errors="replace").strip()
        return not rest or rest.startswith("#")

    def gen_line_based_checks(self) -> Iterator["error"]:
        """gen_line_based_checks() -> (error, error, error, ...)

        The following simple checks are based on the raw lines, not the AST.
        """
        # Only when `max-doc-length` is configured are docstring and comment lines
        # measured against it instead of `max-line-length`.
        max_doc_length: int | None = getattr(self.options, "max_doc_length", None)
        doc_lines = self._doc_line_numbers() if max_doc_length is not None else set()
        noqa_type_ignore_regex = re.compile(
            r"#\s*((?i:noqa)|type:\s*ignore|pragma:)[^#\r\n]*$"
        )
        if self.lines is None:
            return
        for lineno, line in enumerate(self.lines, start=1):
            # Special case: ignore long shebang (following pycodestyle).
            if lineno == 1 and line.startswith("#!"):
                continue

            # At first, removing noqa and type: ignore trailing comments"
            no_comment_line = noqa_type_ignore_regex.sub("", line)
            if no_comment_line != line:
                no_comment_line = noqa_type_ignore_regex.sub("", no_comment_line)

            max_length = self.max_line_length
            if max_doc_length is not None and lineno in doc_lines:
                max_length = max_doc_length
            # The last line of a file may not end with a newline.
            length = len(no_comment_line.rstrip())
            if length > 1.1 * max_length and no_comment_line.strip():
                # Special case long URLS and paths to follow pycodestyle.
                # Would use the `pycodestyle.maximum_line_length` directly but
                # need to supply it arguments that are not available so chose
                # to replicate instead.
                chunks = no_comment_line.split()

                is_line_comment_url_path = len(chunks) == 2 and chunks[0] == "#"

                just_long_url_path = len(chunks) == 1

                num_leading_whitespaces = length - len(chunks[-1])
                too_many_leading_white_spaces = (
                    num_leading_whitespaces >= max_length - 7
                )

                skip = is_line_comment_url_path or just_long_url_path
                if skip and not too_many_leading_white_spaces:
                    continue

                yield error_codes["B950"](lineno, length, vars=(length, max_length))

    def gen_token_based_checks(self) -> Iterator["error"]:
        """B914 looks at the tokens, since the AST has no trace of an implicit
        concatenation. It is only run when the check is selected."""
        if self.lines is None:
            return
        # Partial options for other checks leave B914 disabled.
        if self.options is not None and not hasattr(self.options, "select"):
            return
        if not self.should_warn("B914"):
            return
        positions = (
            _ImplicitConcatenationFinder().find(self.file_tokens)
            if self.file_tokens is not None
            else _implicit_string_concatenations("".join(self.lines))
        )
        for lineno, col in positions:
            yield error_codes["B914"](lineno, col)

    @classmethod
    def adapt_error(cls, e: error) -> tuple[int, int, str, type]:
        """Adapts the extended error namedtuple to be compatible with Flake8."""
        return e._replace(message=e.message.format(*e.vars))[:4]

    def load_file(self) -> None:
        """Loads the file in a way that auto-detects source encoding and deals
        with broken terminal encodings for stdin.

        Stolen from flake8_import_order because it's good.
        """

        if self.filename in ("stdin", "-", None):
            self.filename = "stdin"
            self.lines = pycodestyle.stdin_get_value().splitlines(True)
        else:
            self.lines = pycodestyle.readlines(self.filename)

        if not self.tree:
            self.tree = ast.parse("".join(self.lines))

    @staticmethod
    def add_options(optmanager: Any) -> None:
        """Informs flake8 to ignore B9xx by default."""
        optmanager.extend_default_ignore(disabled_by_default)
        optmanager.add_option(
            "--extend-immutable-calls",
            comma_separated_list=True,
            parse_from_config=True,
            default=[],
            help="Skip B008 test for additional immutable calls.",
        )
        # you cannot register the same option in two different plugins, so we
        # only register --classmethod-decorators if pep8-naming is not installed
        if "pep8ext_naming" not in sys.modules.keys():
            optmanager.add_option(
                "--classmethod-decorators",
                comma_separated_list=True,
                parse_from_config=True,
                default=B902_default_decorators,
                help=(
                    "List of method decorators that should be treated as classmethods"
                    " by B902"
                ),
            )

    @lru_cache  # noqa: B019
    def should_warn(self, code: str) -> bool:
        """Returns `True` if Bugbear should emit a particular warning.

        flake8 overrides default ignores when the user specifies
        `ignore = ` in configuration.  This is problematic because it means
        specifying anything in `ignore = ` implicitly enables all optional
        warnings.  This function is a workaround for this behavior.

        As documented in the README, the user is expected to explicitly select
        the warnings.

        NOTE: This method is deprecated and will be removed in a future release. It is
        recommended to use `extend-ignore` and `extend-select` in your flake8
        configuration to avoid implicitly altering selected and ignored codes.
        """
        if code[:2] != "B9":
            # Normal warnings are safe for emission.
            return True

        if self.options is None:
            # Without options configured, Bugbear will emit B9 but flake8 will ignore
            LOG.info(
                "Options not provided to Bugbear, optional warning %s selected.", code
            )
            return True

        select = getattr(self.options, "select", None)
        for i in range(2, len(code) + 1):
            if select and code[:i] in select:
                return True

            # flake8 >=4.0: Also check for codes in extend_select
            if (
                hasattr(self.options, "extend_select")
                and self.options.extend_select
                and code[:i] in self.options.extend_select
            ):
                return True

        LOG.info(
            "Optional warning %s not present in selected warnings: %r. Not "
            "firing it at all.",
            code,
            select,
        )
        return False


def _is_identifier(name: str) -> bool:
    # Python normalizes identifiers to NFKC, but getattr, setattr and delattr
    # use the exact string. For example, obj.µ looks up "μ", not "µ".
    return (
        name.isidentifier()
        and not iskeyword(name)
        and unicodedata.is_normalized("NFKC", name)
    )


def _flatten_excepthandler(node: ast.expr | None) -> Iterator[ast.expr | None]:
    if not isinstance(node, ast.Tuple):
        yield node
        return
    expr_list = node.elts.copy()
    while len(expr_list):
        expr = expr_list.pop(0)
        if isinstance(expr, ast.Starred) and isinstance(
            expr.value, (ast.List, ast.Tuple)
        ):
            expr_list.extend(expr.value.elts)
            continue

        yield expr


def _may_be_exception_tuple(node: ast.expr) -> bool:
    """Whether this may be a tuple of exception classes, on its own or put together
    with `+` or `*`: `ERRORS + (ValueError,)` or `(ValueError,) * catch_errors`."""
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Add):
            return _may_be_exception_tuple(node.left) and _may_be_exception_tuple(
                node.right
            )
        return isinstance(node.op, ast.Mult) and (
            _may_be_exception_tuple(node.left) or _may_be_exception_tuple(node.right)
        )
    if isinstance(node, ast.Tuple):
        return all(
            isinstance(item, (ast.Name, ast.Attribute, *B030_RUNTIME_HANDLERS))
            for item in _flatten_excepthandler(node)
        )
    if isinstance(node, ast.Name):
        return node.id not in BUILTIN_EXCEPTION_NAMES
    return isinstance(node, (ast.Attribute, *B030_RUNTIME_HANDLERS))


def _check_redundant_excepthandlers(
    names: Sequence[str],
    node: ast.ExceptHandler,
    in_trystar: str,
    shadowed: frozenset[str] = frozenset(),
) -> error | None:
    # See if any of the given exception names could be removed, e.g. from:
    #    (MyError, MyError)  # duplicate names
    #    (MyError, BaseException)  # everything derives from the Base
    #    (Exception, TypeError)  # builtins where one subclasses another
    #    (IOError, OSError)  # IOError is an alias of OSError since Python3.3
    # but note that other cases are impractical to handle from the AST.
    # We expect this is mostly useful for users who do not have the
    # builtin exception hierarchy memorised, and include a 'shadowed'
    # subtype without realising that it's redundant.
    # Names in `shadowed` are bound by the module itself, as in
    # `from mylib import TimeoutError`, so they are not the builtins. A dotted
    # name is in it when its module name is bound to something else.
    good = sorted(set(names), key=names.index)
    if "BaseException" in good and "BaseException" not in shadowed:
        good = ["BaseException"]
    # Remove redundant exceptions that the automatic system either handles
    # poorly (usually aliases) or can't be checked (e.g. it's not an
    # built-in exception).
    for primary, equivalents in B014_REDUNDANT_EXCEPTIONS.items():
        if primary in good and primary not in shadowed:
            good = [g for g in good if g not in equivalents or g in shadowed]

    for name, other in itertools.permutations(tuple(good), 2):
        if name in shadowed or other in shadowed:
            continue
        if _typesafe_issubclass(
            getattr(builtins, name, type), getattr(builtins, other, ())
        ):
            if name in good:
                good.remove(name)
    if good != names:
        desc = good[0] if len(good) == 1 else "({})".format(", ".join(good))
        as_ = " as " + node.name if node.name is not None else ""
        return error_codes["B014"](
            node.lineno,
            node.col_offset,
            vars=(", ".join(names), as_, desc, in_trystar),
        )
    return None


def _to_name_str(node: ast.expr | None) -> str | None:
    # Turn Name and Attribute nodes to strings, e.g "ValueError" or
    # "pkg.mod.error", handling any depth of attribute accesses.
    # Return None for unrecognized nodes.
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Call):
        return _to_name_str(node.func)
    elif isinstance(node, ast.Attribute):
        inner = _to_name_str(node.value)
        if inner is None:
            return None
        return f"{inner}.{node.attr}"
    else:
        return None


def _literal_value(key: ast.expr) -> tuple[bool, Any]:
    """Return whether a set element or dict key is a known literal, and its value."""
    if isinstance(key, ast.Constant):
        return True, key.value
    if (
        isinstance(key, ast.UnaryOp)
        and isinstance(key.op, (ast.UAdd, ast.USub))
        and isinstance(key.operand, ast.Constant)
        and isinstance(key.operand.value, (int, float, complex))
    ):
        # A leading sign is a separate AST node, even for a literal.
        value = key.operand.value
        return True, -value if isinstance(key.op, ast.USub) else +value
    if (
        isinstance(key, ast.BinOp)
        and isinstance(key.op, (ast.Add, ast.Sub))
        and isinstance(key.right, ast.Constant)
        and isinstance(key.right.value, complex)
    ):
        # literal_eval only accepts a signed real part before +/- Nj.
        try:
            return True, ast.literal_eval(key)
        except (ValueError, OverflowError):
            return False, None
    if isinstance(key, ast.Tuple):
        # A tuple of constants is as static as a bare constant.
        values = []
        for elt in key.elts:
            is_static, value = _literal_value(elt)
            if not is_static:
                return False, None
            values.append(value)
        return True, tuple(values)
    return False, None


def _is_string(node: ast.expr) -> bool:
    return isinstance(node, ast.JoinedStr) or (
        isinstance(node, ast.Constant) and isinstance(node.value, str)
    )


def _truthy_constant_kind(node: ast.expr) -> str | None:
    """Describe a constant that is always truthy, like `"x"` or `-1`."""
    if (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, (ast.UAdd, ast.USub))
        and isinstance(node.operand, ast.Constant)
        and not isinstance(node.operand.value, (str, bytes))
    ):
        node = node.operand
    if not isinstance(node, ast.Constant) or not node.value:
        return None
    if isinstance(node.value, str):
        return "non-empty string"
    if isinstance(node.value, bytes):
        return "non-empty bytes"
    # `assert False` is B011, and `assert True` is left alone on purpose
    if isinstance(node.value, (int, float, complex)) and not isinstance(
        node.value, bool
    ):
        return "non-zero number"
    return None


def _assignment_name_nodes(assign_target: ast.expr) -> Iterator[ast.Name]:
    if isinstance(assign_target, ast.Name):
        yield assign_target
    elif isinstance(assign_target, ast.Starred):
        yield from _assignment_name_nodes(assign_target.value)
    elif isinstance(assign_target, (ast.List, ast.Tuple)):
        for child in assign_target.elts:
            yield from _assignment_name_nodes(child)


def names_from_assignments(assign_target: ast.expr) -> Iterator[str]:
    for name in _assignment_name_nodes(assign_target):
        yield name.id


def _scope_header_nodes(
    node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Lambda,
) -> Iterator[ast.AST]:
    """Parts of a nested scope evaluated in the enclosing scope.

    Decorators, defaults, annotations and bases run where the ``def`` or
    ``class`` statement appears, so a walrus there binds in that scope,
    unlike anything in the body.
    """
    if isinstance(node, ast.Lambda):
        yield from node.args.defaults
        yield from (d for d in node.args.kw_defaults if d is not None)
        return
    yield from node.decorator_list
    yield from getattr(node, "type_params", [])
    if isinstance(node, ast.ClassDef):
        yield from node.bases
        yield from (keyword.value for keyword in node.keywords)
        return
    args = node.args
    yield from args.defaults
    yield from (d for d in args.kw_defaults if d is not None)
    params = [*args.posonlyargs, *args.args, *args.kwonlyargs]
    if args.vararg is not None:
        params.append(args.vararg)
    if args.kwarg is not None:
        params.append(args.kwarg)
    yield from (p.annotation for p in params if p.annotation is not None)
    if node.returns is not None:
        yield node.returns


def _comprehension_nodes(
    node: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp,
) -> Iterator[ast.AST]:
    """Comprehension parts evaluated in (or binding in) the enclosing scope.

    Targets are local to the comprehension, but a walrus anywhere else in
    it binds in the enclosing scope.
    """
    if isinstance(node, ast.DictComp):
        if node.key is not None:
            yield node.key
        if node.value is not None:
            yield node.value
    else:
        yield node.elt
    for generator in node.generators:
        yield generator.iter
        yield from generator.ifs


def _directly_bound_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.ExceptHandler):
        return node.name
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
        return node.id
    if isinstance(node, (ast.MatchAs, ast.MatchStar)):
        return node.name
    if isinstance(node, ast.MatchMapping):
        return node.rest
    return None


def _match_capture_name(node: ast.AST) -> str | None:
    """Name a ``match`` pattern node captures, if any."""
    if isinstance(node, (ast.MatchAs, ast.MatchStar, ast.MatchMapping)):
        return _directly_bound_name(node)
    return None


def _statements_through_with(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """``body`` and the statements of the ``with`` blocks in it."""
    for statement in body:
        yield statement
        if isinstance(statement, (ast.With, ast.AsyncWith)):
            yield from _statements_through_with(statement.body)


def _blocks_in_scope(body: list[ast.stmt]) -> Iterator[list[ast.stmt]]:
    """``body`` and the blocks nested in it, such as those of an ``if`` or a loop.

    A ``with`` block belongs to the block it is in, as it runs along with it.
    """
    yield body
    for statement in _statements_through_with(body):
        if isinstance(
            statement, (*FUNCTION_NODES, ast.ClassDef, ast.With, ast.AsyncWith)
        ):
            continue
        for node in (
            statement,
            *getattr(statement, "handlers", ()),
            *getattr(statement, "cases", ()),
        ):
            for name in ("body", "orelse", "finalbody"):
                if block := getattr(node, name, None):
                    yield from _blocks_in_scope(block)


def _module_bound_names(stmt: ast.AST) -> Iterator[str]:
    """Names a module-level statement binds, without entering nested scopes."""
    stack: list[ast.AST] = [stmt]
    while stack:
        node = stack.pop()
        if isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
        ):
            # Also for the top-level statement itself: yield just its name
            # and whatever its header binds, never walk the body, where
            # assignments are local to the nested scope.
            if not isinstance(node, ast.Lambda):
                yield node.name
            stack.extend(_scope_header_nodes(node))
            continue
        if isinstance(
            node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)
        ):
            stack.extend(_comprehension_nodes(node))
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                yield alias.asname or alias.name.partition(".")[0]
            continue
        name = _directly_bound_name(node)
        if name:
            yield name
        stack.extend(ast.iter_child_nodes(node))


def _binds_name(body: list[ast.stmt], name: str, module: str) -> bool:
    """Whether ``body`` binds ``name``, other than by importing ``<module>`` as it.

    That import is ``import <module>``, ``import <module>.<submodule>`` or
    ``import <module> as <name>``. The bodies of nested functions and classes
    are scopes of their own, so they are not looked at.
    """
    bound = sum(
        bound_name == name for stmt in body for bound_name in _module_bound_names(stmt)
    )
    imported = sum(
        (
            alias.name == module and alias.asname == name
            if alias.asname
            else alias.name.partition(".")[0] == module == name
        )
        for stmt in body
        for node in _module_scope_nodes(stmt)
        if isinstance(node, ast.Import)
        for alias in node.names
    )
    return bound > imported


def _child_blocks(node: ast.AST) -> Iterator[list[ast.stmt]]:
    """The statement lists directly in `node`, such as the two of an ``if``."""
    for child in (
        node,
        *getattr(node, "handlers", ()),
        *getattr(node, "cases", ()),
    ):
        for field_name in ("body", "orelse", "finalbody"):
            if block := getattr(child, field_name, None):
                yield block


def _reads_name(node: ast.AST, name: str) -> bool:
    """Whether evaluating `node` reads `name` from the scope that `node` is in."""
    if isinstance(node, ast.Name):
        return node.id == name and isinstance(node.ctx, ast.Load)
    if isinstance(node, ast.AugAssign) and is_name(node.target, name):
        return True
    children: Iterable[ast.AST] = ast.iter_child_nodes(node)
    if isinstance(node, FUNCTION_NODES):
        children = _definition_expressions(node)
    elif isinstance(
        node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    ) and any(
        name in names_from_assignments(generator.target)
        for generator in node.generators
    ):
        # Only the first iterable is evaluated outside the comprehension.
        children = [node.generators[0].iter]
    return any(_reads_name(child, name) for child in children)


def _header_reads_before_binding(node: ast.AST, name: str) -> bool | None:
    """Like `_reads_before_binding`, for `node` without the blocks in it."""
    header = [node]
    if (hasattr(node, "body") or isinstance(node, ast.Match)) and not isinstance(
        node, (*FUNCTION_NODES, ast.ClassDef)
    ):
        header = [
            child
            for child in ast.iter_child_nodes(node)
            if not isinstance(child, (ast.stmt, ast.ExceptHandler, ast.match_case))
        ]
    if any(_reads_name(child, name) for child in header):
        return True
    if _directly_bound_name(node) == name or any(
        name in _module_bound_names(child) for child in header
    ):
        return False
    return None


def _clause_reads_before_binding(
    clause: ast.ExceptHandler | ast.match_case, name: str
) -> bool | None:
    """Like `_reads_before_binding`, for an ``except`` or ``case`` clause."""
    result = _header_reads_before_binding(clause, name)
    return _reads_before_binding(clause.body, name) if result is None else result


def _reads_before_binding(body: list[ast.stmt], name: str) -> bool | None:
    """Whether `body` may read the value that `name` has before it.

    False if `body` binds `name` first, None if it does neither."""
    for statement in body:
        if isinstance(statement, ast.AnnAssign) and statement.value is None:
            continue
        result = _header_reads_before_binding(statement, name)
        if result is not None:
            return result
        if isinstance(statement, (*FUNCTION_NODES, ast.ClassDef)):
            continue
        results = [
            _reads_before_binding(block, name)
            for field_name in ("body", "orelse", "finalbody")
            if (block := getattr(statement, field_name, None))
        ]
        for clause_field in ("handlers", "cases"):
            for clause in getattr(statement, clause_field, ()):
                results.append(_clause_reads_before_binding(clause, name))
        if True in results:
            return True
        # One of these blocks always runs, so the name is always bound.
        if None not in results and (
            isinstance(statement, (ast.With, ast.AsyncWith))
            or (isinstance(statement, ast.If) and statement.orelse)
            or (
                isinstance(statement, ast.Match)
                and statement.cases[-1].guard is None
                and isinstance(statement.cases[-1].pattern, ast.MatchAs)
                and statement.cases[-1].pattern.pattern is None
            )
        ):
            return False
        if isinstance(statement, (ast.Try, ast.TryStar)) and (
            _reads_before_binding(statement.finalbody, name) is False
            or (
                _reads_before_binding(statement.body + statement.orelse, name) is False
                and all(
                    _clause_reads_before_binding(handler, name) is False
                    for handler in statement.handlers
                )
            )
        ):
            return False
    return None


def _nested_tables(table: Any, deep: bool) -> Iterator[Any]:
    """Tables of the functions nested in `table`, looking through class bodies and
    the annotation and type parameter scopes of Python 3.12+."""
    for child in table.get_children() if table else ():
        is_function = isinstance(child, symtable.Function)
        if is_function:
            yield child
        if deep or not is_function:
            yield from _nested_tables(child, deep)


def children_in_scope(node: ast.AST) -> Iterator[ast.AST]:
    yield node
    if not isinstance(node, FUNCTION_NODES + (ast.ClassDef,)):
        for child in ast.iter_child_nodes(node):
            yield from children_in_scope(child)


def _typesafe_issubclass(cls: type, class_or_tuple: type | tuple[type, ...]) -> bool:
    try:
        return issubclass(cls, class_or_tuple)
    except TypeError:
        # User code specifies a type that is not a type in our current run. Might be
        # their error, might be a difference in our environments. We don't know so we
        # ignore this
        return False


class ExceptBaseExceptionVisitor(ast.NodeVisitor):
    def __init__(self, except_node: ast.ExceptHandler) -> None:
        super().__init__()
        self.root = except_node
        self._re_raised = False

    def re_raised(self) -> bool:
        self.visit(self.root)
        return self._re_raised

    def visit_Raise(self, node: ast.Raise) -> None:
        """If we find a corresponding `raise` or `raise e` where e was from
        `except BaseException as e:` then we mark re_raised as True and can
        stop scanning."""
        exc = node.exc
        if (
            isinstance(exc, ast.Call)
            and isinstance(exc.func, ast.Attribute)
            and exc.func.attr == "with_traceback"
        ):
            # `e.with_traceback(tb)` returns `e` itself
            exc = exc.func.value
        if node.exc is None or (isinstance(exc, ast.Name) and exc.id == self.root.name):
            self._re_raised = True
            return
        super().generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node is not self.root:
            return  # entered a nested except - stop searching
        super().generic_visit(node)

    def visit_FunctionDef(  # noqa: B906
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> None:
        # Defining a function does not execute the re-raises in its body.
        pass

    visit_AsyncFunctionDef = visit_FunctionDef


@define
class B040CaughtException:
    has_note: bool


# Calls that use the exception currently being handled without it being passed in,
# e.g. traceback.print_exc() prints it, notes included.
B040_HANDLED_EXCEPTION_CALLS = {
    ("traceback", "print_exc"),
    ("traceback", "format_exc"),
    ("sys", "exc_info"),
    ("sys", "exception"),
}
B040_HANDLED_EXCEPTION_NAMES = {name for _, name in B040_HANDLED_EXCEPTION_CALLS}


def _reports_handled_exception(node: ast.Call) -> bool:
    for kw in node.keywords:
        if kw.arg == "exc_info" and isinstance(kw.value, ast.Constant):
            # logger.error(..., exc_info=True); exc_info=False logs no traceback
            return bool(kw.value.value)
    func = node.func
    if isinstance(func, ast.Attribute):
        if isinstance(func.value, ast.Name) and (
            (func.value.id, func.attr) in B040_HANDLED_EXCEPTION_CALLS
        ):
            return True
        # logging.exception(msg) / logger.exception(msg), including a **kwargs
        # splat that may carry msg. Not fut.exception(), which returns the
        # future's exception instead.
        return func.attr == "exception" and bool(
            node.args or any(kw.arg in ("msg", None) for kw in node.keywords)
        )
    # from traceback import print_exc / from sys import exc_info
    return isinstance(func, ast.Name) and func.id in B040_HANDLED_EXCEPTION_NAMES


class B041UnhandledKeyType:
    """
    A dictionary key of a type that we do not check for duplicates.
    """


@define(frozen=True)
class B041VariableKeyType:
    name: str


class AstPositionNode(Protocol):
    lineno: int
    col_offset: int


def _b906_is_libcst_module(module: str | None, level: int) -> bool:
    return (
        level == 0
        and module is not None
        and (module == "libcst" or module.startswith("libcst."))
    )


def _b906_import_binding(alias: ast.alias) -> tuple[str, str | None]:
    """``(bound name, libcst kind)`` for an ``import`` alias; kind is
    ``"module"`` for ``import libcst[.sub] [as x]``, else ``None``."""
    bound = alias.asname or alias.name.partition(".")[0]
    kind = "module" if _b906_is_libcst_module(alias.name, 0) else None
    return bound, kind


def _b906_importfrom_binding(
    node: ast.ImportFrom, alias: ast.alias
) -> tuple[str, str | None]:
    kind = "name" if _b906_is_libcst_module(node.module, node.level) else None
    return alias.asname or alias.name, kind


def _b906_named_binding(node: ast.AST) -> str:
    """Name bound by a ``match``/``except`` node itself ('' if none)."""
    if isinstance(node, (ast.MatchAs, ast.MatchStar, ast.ExceptHandler)):
        return node.name or ""
    if isinstance(node, ast.MatchMapping):
        return node.rest or ""
    return ""


def _b906_scope_bindings(  # noqa: C901
    statements: list[ast.stmt], cutoff: ast.AST, base: dict[str, str | None]
) -> dict[str, str | None]:
    """Resolve names in one scope body up to (excluding) ``cutoff``.

    Walks one scope's statements in order without descending into nested
    function/class/lambda/comprehension scopes (their bindings are their
    own; eager comprehensions only leak walruses, handled explicitly).
    Each name maps to ``"module"``/``"name"`` if its latest binding is a
    libcst import (see :func:`_b906_import_binding`), else ``None``. Uses
    latest binding wins, so a rebinding shadows an earlier import and a
    later import shadows an earlier rebinding. Bare annotations
    (``x: T``) do not bind. ``global``/``nonlocal`` are not modelled:
    they only occur inside functions, whose scopes are never resolved.
    """
    result = dict(base)

    def bind(name: str, kind: str | None) -> None:
        result[name] = kind

    def visit_definition(
        node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda,
    ) -> None:
        # Only the parts evaluated in this scope, then the name binding.
        # Lambdas bind no name in this scope (handled by the caller).
        name: str | None = None
        if isinstance(node, ast.ClassDef):
            parts: list[ast.AST] = [
                *node.decorator_list,
                *node.bases,
                *node.keywords,
            ]
            name = node.name
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            parts = list(_b906_definition_exprs(node))
            name = node.name
        else:
            parts = list(_b906_definition_exprs(node))
        for part in parts:
            visit(part)
        if name is not None:
            bind(name, None)

    def visit_comprehension(
        node: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp,
    ) -> None:
        # Targets are comprehension-local; only walruses in the iterated/
        # element expressions bind in this scope.
        for generator in node.generators:
            visit(generator.iter)
            for condition in generator.ifs:
                visit(condition)
        if isinstance(node, ast.DictComp):
            visit(node.key)
            if node.value is not None:
                visit(node.value)
        else:
            visit(node.elt)

    def visit(node: ast.AST) -> None:
        if node is cutoff:
            return
        if isinstance(node, FUNCTION_NODES + (ast.ClassDef,)):
            visit_definition(node)
            return
        if isinstance(
            node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
        ):
            visit_comprehension(node)
            return
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound, kind = _b906_import_binding(alias)
                bind(bound, kind)
            return
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "*":
                    continue
                bound, kind = _b906_importfrom_binding(node, alias)
                bind(bound, kind)
            return
        if isinstance(node, ast.AnnAssign) and node.value is None:
            visit(node.annotation)
            if not isinstance(node.target, ast.Name):
                visit(node.target)
            return
        if isinstance(node, ast.NamedExpr) and isinstance(node.target, ast.Name):
            visit(node.value)
            bind(node.target.id, None)
            return
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                bind(node.id, None)
            return
        if isinstance(
            node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar, ast.MatchMapping)
        ):
            bound = _b906_named_binding(node)
            if bound:
                bind(bound, None)
            for child in ast.iter_child_nodes(node):
                visit(child)
            return
        for child in ast.iter_child_nodes(node):
            visit(child)

    for stmt in statements:
        if stmt is cutoff:
            break
        visit(stmt)
    return result


def _b906_definition_exprs(
    node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda,
) -> list[ast.expr]:
    """Expressions of a function/lambda evaluated in the enclosing scope."""
    if isinstance(node, ast.Lambda):
        return [
            default
            for default in (*node.args.defaults, *node.args.kw_defaults)
            if default is not None
        ]
    exprs: list[ast.expr] = list(node.decorator_list)
    args = [
        *node.args.posonlyargs,
        *node.args.args,
        *node.args.kwonlyargs,
    ]
    if node.args.vararg is not None:
        args.append(node.args.vararg)
    if node.args.kwarg is not None:
        args.append(node.args.kwarg)
    exprs.extend(arg.annotation for arg in args if arg.annotation is not None)
    exprs.extend(
        default
        for default in (*node.args.defaults, *node.args.kw_defaults)
        if default is not None
    )
    if node.returns is not None:
        exprs.append(node.returns)
    return exprs


def _binds_from_source(
    node: ast.AST,
    source: str,
    name: str,
    source_modules: set[str],
    local: str | None = None,
) -> bool:
    """Whether ``node`` binds ``local`` (``name`` by default) to ``<source>.<name>``.

    That is ``from <source> import <name> [as <local>]``, ``from <source> import
    *`` (only for ``name`` itself) or ``local = <source>.<name>`` (optionally
    annotated) with ``<source>`` imported as a module.
    """
    if local is None:
        local = name
    if isinstance(node, ast.ImportFrom):
        return (
            node.level == 0
            and node.module == source
            and any(
                (alias.name == "*" and local == name)
                or (alias.name == name and (alias.asname or name) == local)
                for alias in node.names
            )
        )
    if isinstance(node, ast.Assign):
        targets, value = node.targets, node.value
    elif isinstance(node, ast.AnnAssign) and node.value is not None:
        targets, value = [node.target], node.value
    else:
        return False
    return (
        isinstance(value, ast.Attribute)
        and value.attr == name
        and isinstance(value.value, ast.Name)
        and value.value.id in source_modules
        and any(isinstance(t, ast.Name) and t.id == local for t in targets)
    )


def _rebinds_elsewhere(stmt: ast.AST, name: str) -> bool:
    """Whether a module-level ``stmt`` itself binds ``name`` to something else.

    That includes unpacking (``name, other = ...``), a ``for`` target and a
    ``with ... as`` target. ``name = name`` keeps the binding it had.
    """
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return stmt.name == name
    if isinstance(stmt, (ast.Import, ast.ImportFrom)):
        return any(
            (alias.asname or alias.name.split(".", 1)[0]) == name
            for alias in stmt.names
        )
    if isinstance(stmt, (ast.For, ast.AsyncFor)):
        return name in names_from_assignments(stmt.target)
    if isinstance(stmt, (ast.With, ast.AsyncWith)):
        return any(
            name in names_from_assignments(item.optional_vars)
            for item in stmt.items
            if item.optional_vars is not None
        )
    if isinstance(stmt, (ast.MatchAs, ast.MatchStar)):
        return stmt.name == name
    if isinstance(stmt, ast.MatchMapping):
        return stmt.rest == name
    if isinstance(stmt, ast.AugAssign):
        return name in names_from_assignments(stmt.target)
    if isinstance(stmt, ast.NamedExpr):
        targets: Sequence[ast.expr] = [stmt.target]
        value = stmt.value
    elif isinstance(stmt, ast.Assign):
        targets, value = stmt.targets, stmt.value
    elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
        targets, value = [stmt.target], stmt.value
    else:
        return False
    is_identity = (
        isinstance(value, ast.Name)
        and value.id == name
        and all(
            isinstance(t, ast.Name) or name not in names_from_assignments(t)
            for t in targets
        )
    )
    return not is_identity and any(name in names_from_assignments(t) for t in targets)


_PY2_BUILTIN_ALIASES = {"range": "xrange"}


def _is_py2_builtin_import(node: ast.AST, source: str, name: str, local: str) -> bool:
    if (
        source != "builtins"
        or not isinstance(node, ast.ImportFrom)
        or node.level != 0
        or node.module not in PY2_BUILTIN_MODULES
    ):
        return False
    py2_names = {name, f"i{name}", _PY2_BUILTIN_ALIASES.get(name, name)}
    return any(
        (alias.asname or alias.name) == local and alias.name in py2_names
        for alias in node.names
    )


def _module_scope_nodes(node: ast.AST) -> Iterator[ast.AST]:
    """``node`` and its descendants, without the bodies of functions and classes."""
    yield node
    if isinstance(node, FUNCTION_NODES):
        for expr in _b906_definition_exprs(node):
            yield from _module_scope_nodes(expr)
    elif isinstance(node, ast.ClassDef):
        for header_node in (*node.decorator_list, *node.bases, *node.keywords):
            yield from _module_scope_nodes(header_node)
    else:
        for child in ast.iter_child_nodes(node):
            yield from _module_scope_nodes(child)


# Walking the whole module once per lookup is quadratic in its size. flake8 checks
# one module at a time, so only the current one is kept.
@lru_cache(maxsize=1)
def _import_statements(module: ast.Module) -> tuple[ast.Import | ast.ImportFrom, ...]:
    return tuple(
        node
        for node in ast.walk(module)
        if isinstance(node, (ast.Import, ast.ImportFrom))
    )


def _module_import_names(module: ast.Module, source: str) -> set[str]:
    """Names that ``import <source>`` or ``import <source> as ...`` bind."""
    return {
        alias.asname or alias.name
        for node in _import_statements(module)
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name == source
    }


def _module_from_import_aliases(module: ast.Module, source: str) -> dict[str, str]:
    """Names bound by ``from <source> import <name> as <local>``, to ``<name>``.

    A module-level ``<local> = <source>.<name>`` (optionally annotated) with
    ``<source>`` imported as a module counts too.
    """
    aliases = {
        alias.asname: alias.name
        for node in _import_statements(module)
        if isinstance(node, ast.ImportFrom)
        and node.level == 0
        and node.module == source
        for alias in node.names
        if alias.asname not in (None, alias.name)
    }
    source_modules = _module_import_names(module, source)
    for node in _module_scope_nodes(module):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if (
            isinstance(value, ast.Attribute)
            and isinstance(value.value, ast.Name)
            and value.value.id in source_modules
        ):
            for target in targets:
                if isinstance(target, ast.Name) and target.id != value.attr:
                    aliases[target.id] = value.attr
    return aliases


def _module_binding_is_from(
    module: ast.Module,
    source: str,
    name: str,
    unbound: bool = False,
    local: str | None = None,
    *,
    before: ast.Name | None = None,
) -> bool:
    """Whether the last module-level binding of ``local`` is ``<source>.<name>``.

    ``local`` is ``name`` unless given, as for ``from <source> import <name> as
    <local>``.

    With ``before``, ignore statements after that use of the name.
    Statements are taken in source order. A binding from ``<source>`` anywhere
    in a statement counts for that statement, so a ``try``/``except`` fallback
    for older Pythons still means ``<source>.<name>``. Function and class bodies
    are skipped, since their bindings are local. If no module-level statement
    binds ``name``, the result is ``unbound``, or ``True`` when a function or
    class binds it from ``<source>``.
    """
    if local is None:
        local = name
    source_modules = _module_import_names(module, source)
    is_from: bool | None = None
    for stmt in module.body:
        for node in _module_scope_nodes(stmt):
            if (
                before is not None
                and isinstance(node, ast.stmt)
                and (node.lineno, node.col_offset) > (before.lineno, before.col_offset)
            ):
                break
            if _binds_from_source(node, source, name, source_modules, local):
                is_from = True
                break
            # Conditional Python 2 compatibility imports can alias builtins without
            # shadowing them on Python 3 (e.g. izip as zip).
            if (
                node is stmt or not _is_py2_builtin_import(node, source, name, local)
            ) and _rebinds_elsewhere(node, local):
                is_from = False
    if is_from is None:
        return unbound or any(
            _binds_from_source(node, source, name, source_modules, local)
            for node in ast.walk(module)
        )
    return is_from


def _module_name_is_from(module: ast.Module, source: str, name: str) -> bool:
    """Whether a bare ``name`` is ``<source>.<name>`` or never bound.

    Whole-module ``ast.walk``; nested scopes are intentionally not modeled.
    """
    bound = False
    for node in ast.walk(module):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == name:
                bound = True
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            # Star imports are left to ``_module_binding_is_from``: only an
            # absolute ``from <source> import *`` binds ``name`` there.
            # ``import name.sub`` binds ``name``.
            if any(
                (alias.asname or alias.name.split(".", 1)[0]) == name
                for alias in node.names
            ):
                bound = True
        elif (
            isinstance(node, ast.Name)
            and node.id == name
            and isinstance(node.ctx, ast.Store)
        ) or (isinstance(node, ast.arg) and node.arg == name):
            bound = True
        elif (
            isinstance(node, (ast.MatchAs, ast.MatchStar, ast.ExceptHandler))
            and node.name == name
        ) or (isinstance(node, ast.MatchMapping) and node.rest == name):
            bound = True
    return not bound or _module_binding_is_from(module, source, name)


def _b902_wrapping(statement: ast.stmt) -> tuple[ast.Name, ast.Name, ast.expr] | None:
    """The two names and the wrapper of ``name = wrapper(name)``, else ``None``."""
    if (
        isinstance(statement, ast.Assign)
        and len(statement.targets) == 1
        and isinstance(statement.targets[0], ast.Name)
        and isinstance(statement.value, ast.Call)
        and len(statement.value.args) == 1
        and not statement.value.keywords
        and isinstance(statement.value.args[0], ast.Name)
        and statement.value.args[0].id == statement.targets[0].id
    ):
        return statement.targets[0], statement.value.args[0], statement.value.func
    return None


def _b902_class_scope(node: ast.AST) -> Iterator[ast.AST]:
    """Yield `node` and the nodes below it that use the names of the class body.

    The body of a function, of a lambda and of another class has names of its
    own, and so has a comprehension apart from its first iterable.
    """
    yield node
    if isinstance(node, COMPREHENSION_NODES):
        yield from _b902_class_scope(node.generators[0].iter)
        return
    for part, value in ast.iter_fields(node):
        if part == "body" and isinstance(node, (*FUNCTION_NODES, ast.ClassDef)):
            continue
        for child in value if isinstance(value, list) else [value]:
            if isinstance(child, ast.AST):
                yield from _b902_class_scope(child)


def _b902_names_taken(
    statement: ast.stmt, wrapping: Sequence[ast.Name] = ()
) -> Iterator[str]:
    """Yield the names of the class body that `statement` may bind or keep.

    Calling a function or setting an attribute of it, as in
    ``name.attribute = value``, does not keep it, and an annotation without a
    value binds nothing. The two names of `wrapping` are left out as well.
    """
    nodes = list(_b902_class_scope(statement))
    passed = {id(name) for name in wrapping}
    for node in nodes:
        if isinstance(node, ast.Call):
            passed.add(id(node.func))
        elif isinstance(node, ast.Attribute) and not isinstance(node.ctx, ast.Load):
            passed.add(id(node.value))
        elif isinstance(node, ast.AnnAssign) and node.value is None:
            passed.add(id(node.target))
    for node in nodes:
        if isinstance(node, ast.Name) and id(node) not in passed:
            yield node.id
        for attribute in ("name", "asname", "rest"):
            name = getattr(node, attribute, None)
            if isinstance(name, str):
                yield name.partition(".")[0]


def _function_arg_names(args: ast.arguments) -> set[str]:
    names = {arg.arg for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs)}
    if args.vararg is not None:
        names.add(args.vararg.arg)
    if args.kwarg is not None:
        names.add(args.kwarg.arg)
    return names


def _scope_binding_nodes(node: ast.AST) -> Iterator[ast.AST]:
    """Nodes in ``node`` evaluated in its scope, skipping bare annotations."""
    if isinstance(node, ast.AnnAssign) and node.value is None:
        yield from _scope_binding_nodes(node.annotation)
        if not isinstance(node.target, ast.Name):
            yield from _scope_binding_nodes(node.target)
        return
    yield node
    if not isinstance(
        node,
        FUNCTION_NODES
        + (ast.ClassDef, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp),
    ):
        for child in ast.iter_child_nodes(node):
            yield from _scope_binding_nodes(child)


def _names_shadowed_in_nested_functions(body: list[ast.AST]) -> set[int]:
    """ids of the `Name` nodes in `body` that refer to a name of a nested function.

    A nested function's own parameters and local names are not free variables of
    the function that contains it, so reading one of them is not a read of the
    same name in the outer scope.  Defaults and decorators are evaluated in the
    outer scope, so only the body of a nested function sees its names.
    """
    shadowed: set[int] = set()

    def visit(node: ast.AST, bound: frozenset[str]) -> None:
        if isinstance(node, FUNCTION_NODES):
            args = node.args
            outer: list[ast.AST] = [
                *args.defaults,
                *(default for default in args.kw_defaults if default is not None),
            ]
            if not isinstance(node, ast.Lambda):
                outer.extend(node.decorator_list)
            for child in outer:
                visit(child, bound)
            parameters = [*args.posonlyargs, *args.args, *args.kwonlyargs]
            if args.vararg:
                parameters.append(args.vararg)
            if args.kwarg:
                parameters.append(args.kwarg)
            inner = bound | {parameter.arg for parameter in parameters}
            inner_body = [node.body] if isinstance(node, ast.Lambda) else node.body
            inner = inner.union(*map(_module_bound_names, inner_body))
            for child in inner_body:
                visit(child, inner)
            return
        if isinstance(node, ast.Name) and node.id in bound:
            shadowed.add(id(node))
        for child in ast.iter_child_nodes(node):
            visit(child, bound)

    for statement in body:
        visit(statement, frozenset())
    return shadowed


def _node_binds_local(node: ast.AST, local: str) -> bool:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name == local
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return any(
            alias.name != "*" and (alias.asname or alias.name.split(".", 1)[0]) == local
            for alias in node.names
        )
    if isinstance(node, ast.Name):
        return node.id == local and isinstance(node.ctx, (ast.Store, ast.Del))
    if isinstance(node, (ast.MatchAs, ast.MatchStar, ast.ExceptHandler)):
        return node.name == local
    return isinstance(node, ast.MatchMapping) and node.rest == local


def _active_branch(
    stmt: ast.stmt, active_nodes: set[int]
) -> tuple[Sequence[ast.stmt] | None, list[ast.AST]]:
    """The block of ``stmt`` that a call is in, and what may have run before it.

    The block is ``None`` if the call isn't in one, as in the test of an ``if``.
    """
    before: list[ast.AST] = []
    for name, value in ast.iter_fields(stmt):
        children = value if isinstance(value, list) else [value]
        for child in children:
            if isinstance(child, ast.match_case):
                before.extend(filter(None, (child.pattern, child.guard)))
            if id(child) not in active_nodes:
                continue
            if isinstance(child, ast.match_case):
                return child.body, before
            if isinstance(child, ast.ExceptHandler):
                if child.name is not None:
                    before.append(ast.Name(id=child.name, ctx=ast.Store()))
                return child.body, before
            if name == "orelse":
                before = [n for n in before if not isinstance(n, ast.ExceptHandler)]
            return children if isinstance(child, ast.stmt) else None, before
        # The body of an `if` doesn't run before its `else`.
        if not (isinstance(stmt, ast.If) and name == "body"):
            before.extend(node for node in children if isinstance(node, ast.AST))
    return None, before


def _walk_body_shadow_state(
    body: Sequence[ast.AST],
    source: str,
    name: str,
    local: str,
    source_modules: set[str],
    shadowed: bool,
    active_nodes: set[int] | None = None,
) -> bool:
    """Binding state after ``body``, or at the call that ``active_nodes`` lead to."""
    for stmt in body:
        if (
            active_nodes is not None
            and isinstance(stmt, ast.stmt)
            and id(stmt) in active_nodes
        ):
            branch, before = _active_branch(stmt, active_nodes)
            if branch is None:
                # The call may be anywhere in the statement.
                branch, before = [stmt], []
                active_nodes = None
            shadowed = _walk_body_shadow_state(
                before, source, name, local, source_modules, shadowed
            )
            # A rebinding after the call applies from the second iteration on.
            if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)) and any(
                _node_binds_local(node, local)
                and not _binds_from_source(node, source, name, source_modules, local)
                for child in stmt.body
                for node in _scope_binding_nodes(child)
            ):
                shadowed = True
            return _walk_body_shadow_state(
                branch, source, name, local, source_modules, shadowed, active_nodes
            )
        nodes = list(_scope_binding_nodes(stmt))
        if any(
            _binds_from_source(node, source, name, source_modules, local)
            for node in nodes
        ):
            shadowed = False
        elif any(_node_binds_local(node, local) for node in nodes):
            shadowed = True
    return shadowed


def _body_shadow_state(
    scope: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
    source: str,
    name: str,
    local: str,
    source_modules: set[str],
    initial: bool,
    module_shadowed: bool = False,
    active_nodes: set[int] | None = None,
) -> bool:
    nodes = [node for stmt in scope.body for node in _scope_binding_nodes(stmt)]
    shadowed = initial
    if any(isinstance(node, ast.Global) and local in node.names for node in nodes):
        shadowed = module_shadowed
    if not any(_node_binds_local(node, local) for node in nodes):
        return shadowed
    if (
        active_nodes is not None
        and not isinstance(scope, ast.ClassDef)
        and local not in _function_arg_names(scope.args)
        and not any(
            isinstance(node, (ast.Global, ast.Nonlocal)) and local in node.names
            for node in nodes
        )
    ):
        # A local variable never refers to an outer name, even before it is bound.
        shadowed = True
    return _walk_body_shadow_state(
        scope.body, source, name, local, source_modules, shadowed, active_nodes
    )


def _contains_mutable_literal(node: ast.expr) -> bool:
    if isinstance(node, (ast.Dict, ast.Set, ast.DictComp, ast.SetComp)):
        return True
    if isinstance(node, ast.Tuple):
        return any(_contains_mutable_literal(element) for element in node.elts)
    return _is_list_expression(node)


def _values_bound_to(
    name: str, target: ast.expr, value: ast.expr
) -> Iterator[ast.expr]:
    """The part of ``value`` that an assignment to ``target`` binds ``name`` to.

    That is ``list(group)`` for ``group`` in ``key, group = key[0], list(group)``.
    Nothing if ``name`` is unpacked from anything but a tuple or list display.
    """
    if isinstance(target, ast.Name):
        if target.id == name:
            yield value
    elif (
        isinstance(target, (ast.Tuple, ast.List))
        and isinstance(value, (ast.Tuple, ast.List))
        and len(target.elts) == len(value.elts)
    ):
        for item_target, item in zip(target.elts, value.elts, strict=True):
            yield from _values_bound_to(name, item_target, item)


def _always_evaluates(node: ast.AST, child: ast.AST) -> bool:
    """Whether running ``node`` always evaluates its ``child`` expression."""
    if isinstance(node, ast.BoolOp):
        return child is node.values[0]
    if isinstance(node, ast.Compare):
        return child not in node.comparators[1:]
    if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
        # an assignment evaluates its value before a target like `x[len(y)]`
        return child is node.value
    if isinstance(node, ast.Assert):
        return child is node.test
    return isinstance(node, (ast.Expr, ast.expr, ast.keyword)) and not isinstance(
        node, ast.Lambda
    )


def _runs_once(generator: ast.comprehension) -> bool:
    """Whether a generator assigns a single value, as in `for y in [f(x)]`."""
    return (
        isinstance(generator.iter, (ast.List, ast.Tuple))
        and len(generator.iter.elts) == 1
        and not isinstance(generator.iter.elts[0], ast.Starred)
    )


def _is_list_expression(node: ast.expr) -> bool:
    if isinstance(node, (ast.List, ast.ListComp)):
        return True
    if not isinstance(node, ast.BinOp):
        return False
    if isinstance(node.op, ast.Add):
        # An unknown operand could overload addition and return a non-list.
        return _is_list_expression(node.left) and _is_list_expression(node.right)
    # A repeated list is still mutable, including an empty one.
    return isinstance(node.op, ast.Mult) and (
        _is_list_expression(node.left) or _is_list_expression(node.right)
    )


def _b915_can_repeat(node: ast.expr) -> bool:
    if isinstance(node, ast.Constant):
        return isinstance(node.value, int) and node.value > 1
    if (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, (ast.UAdd, ast.USub))
        and isinstance(node.operand, ast.Constant)
    ):
        value = node.operand.value
        return (
            isinstance(value, int)
            and (value if isinstance(node.op, ast.UAdd) else -value) > 1
        )
    return True


@define
class BugBearVisitor(ast.NodeVisitor):
    filename: str = field()
    lines: list[str] = field()
    b008_b039_extend_immutable_calls: set[str] = field(factory=set)
    b902_classmethod_decorators: set[str] = field(factory=set)
    node_window: list[ast.AST] = field(factory=list)
    errors: list[error] = field(factory=list)
    contexts: list[Context] = field(factory=list)
    # The caught exceptions that are in scope and not used so far, by name.
    b040_caught_exceptions: dict[str, B040CaughtException] = field(factory=dict)

    NODE_WINDOW_SIZE = 4
    _b023_seen: set[ast.Name] = field(factory=set, init=False)
    # Lambdas whose defaults were already checked as part of an enclosing
    # function, NamedTuple field or ContextVar default, so they are not
    # checked again.
    _b006_checked_lambdas: set[int] = field(factory=set, init=False)
    _closure_reads_cache: dict[int, set[str]] = field(factory=dict, init=False)
    _b902_helpers: dict[int, frozenset[ast.AST]] = field(factory=dict, init=False)
    _symtable_root: Any = field(default=False, init=False)
    _b023_scopes: dict[
        int, tuple[dict[int, ast.AST], dict[str, list[ast.Name]], set[int]]
    ] = field(factory=dict, init=False)
    _b005_imports: set[str] = field(factory=set, init=False)
    # Module-scope libcst bindings from `_b906_scope_bindings` (name ->
    # ``"module"``/``"name"``/``None``), resolved lazily per class so the
    # position cutoff is the class being checked; ``None`` until known.
    _b906_module_libcst: Callable[[ast.AST], dict[str, str | None]] | None = field(
        default=None, init=False
    )
    # None marks an imported name that has since been rebound at module scope.
    _b008_imports: dict[str, str | None] = field(factory=dict, init=False)
    _b008_class_imports: list[dict[str, str | None]] = field(factory=list, init=False)
    _b008_class_globals: list[set[str]] = field(factory=list, init=False)
    # Most usages of a groupby() group on a path that left the code being checked.
    _b031_left_usages: int = field(default=0, init=False)
    # Bare names (groupby, batched, map) already resolved for this module, keyed
    # by the module they are expected to come from.
    _bare_names: dict[tuple[str, str, bool, bool, str], bool] = field(
        factory=dict, init=False
    )
    # A scan depends on the scope, the incoming binding state and, if the scope
    # binds the name, the statement that the call is in.
    _body_shadows: dict[
        tuple[ast.AST, ast.stmt | None, str, str, str, bool, bool], bool
    ] = field(factory=dict, init=False)
    # The nodes in a scope's own statements that may bind a name.
    _scope_binders: dict[ast.AST, list[ast.AST]] = field(factory=dict, init=False)
    # Names a module (itertools) is imported as in this module.
    _module_names: dict[str, set[str]] = field(factory=dict, init=False)
    # Whether a scope binds a name itself, apart from importing the module
    # it stands for, by scope, name and module.
    _rebound_names: dict[tuple[ast.AST, str, str], bool] = field(
        factory=dict, init=False
    )
    # Names imported from a module (itertools) under another name, to the
    # imported name.
    _from_import_aliases: dict[str, dict[str, str]] = field(factory=dict, init=False)
    # per class: the functions that the class body wraps by assignment
    _b902_wrappers: dict[int, dict[ast.AST, str]] = field(factory=dict, init=False)
    # Module-level class definitions by name for B042 inheritance checks.
    # ``None`` marks a name bound more than once, or by something other than
    # a single class definition, so its bases cannot be trusted.
    _module_classes: dict[str, ast.ClassDef | None] | None = field(
        default=None, init=False
    )
    # Union nodes (``X | Y`` chains and ``Union[...]``) already flattened into
    # an enclosing union for B050, so their members are not reported twice.
    _b050_processed: set[int] = field(factory=set, init=False)
    _b050_annotation_nodes: set[int] | None = field(default=None, init=False)

    # set to "*" when inside a try/except*, for correctly printing errors
    in_trystar: str = field(default="")

    if False:
        # Useful for tracing what the hell is going on.

        def __getattr__(self, name: str):
            print(name)
            return self.__getattribute__(name)

    def add_error(self, code: str, node: AstPositionNode, *vars: object) -> None:
        self.errors.append(error_codes[code](node.lineno, node.col_offset, vars=vars))

    @property
    def node_stack(self) -> list[ast.AST]:
        if len(self.contexts) == 0:
            return []

        context, stack = self.contexts[-1]
        return stack

    def _b008_shadow_imports(
        self,
        names: Iterable[str],
        imports: dict[str, str | None] | None = None,
    ) -> None:
        if imports is None:
            imports = self._b008_imports
        for name in names:
            if imports.get(name) is not None:
                imports[name] = None

    def _b008_shadow_bindings(
        self,
        names: Iterable[str],
        imports: dict[str, str | None] | None = None,
    ) -> None:
        names = tuple(names)
        self._b008_shadow_imports(names, imports)
        if (
            imports is not None
            and self._b008_class_imports
            and imports is self._b008_class_imports[-1]
            and self._b008_class_globals
        ):
            global_names = self._b008_class_globals[-1].intersection(names)
            self._b008_shadow_imports(global_names)

    def _b008_shadow_named_expr_targets(
        self,
        nodes: Iterable[ast.AST],
        imports: dict[str, str | None] | None = None,
    ) -> None:
        finder = B008NamedExprFinder()
        finder.visit(list(nodes))
        self._b008_shadow_bindings(finder.names, imports)

    def _b008_in_module_scope(self) -> bool:
        return len(self.contexts) == 1 and isinstance(self.contexts[0].node, ast.Module)

    def _b008_is_direct_module_statement(self) -> bool:
        return self._b008_in_module_scope() and len(self.node_stack) == 2

    def _b008_in_module_child(self) -> bool:
        return len(self.contexts) == 2 and isinstance(self.contexts[0].node, ast.Module)

    def _b008_in_direct_module_child(self) -> bool:
        return self._b008_in_module_child() and len(self.contexts[0].stack) == 1

    def _b008_in_direct_module_class_scope(self) -> bool:
        return self._b008_in_direct_module_child() and isinstance(
            self.contexts[-1].node, ast.ClassDef
        )

    def _b008_in_direct_module_class_child(self) -> bool:
        return (
            len(self.contexts) == 3
            and isinstance(self.contexts[0].node, ast.Module)
            and isinstance(self.contexts[1].node, ast.ClassDef)
            and len(self.contexts[1].stack) == 1
        )

    def _b008_binding_imports(self) -> dict[str, str | None] | None:
        if self._b008_in_module_scope():
            return self._b008_imports
        if self._b008_in_direct_module_class_scope() and self._b008_class_imports:
            return self._b008_class_imports[-1]
        return None

    def _b008_function_imports(self) -> dict[str, str | None] | None:
        if self._b008_in_direct_module_child():
            return self._b008_imports
        if self._b008_in_direct_module_class_child() and self._b008_class_imports:
            return self._b008_class_imports[-1]
        return None

    @staticmethod
    def _b008_function_annotations(
        node: ast.FunctionDef | ast.AsyncFunctionDef,
    ) -> list[ast.expr]:
        arguments = [
            *node.args.posonlyargs,
            *node.args.args,
            *node.args.kwonlyargs,
        ]
        if node.args.vararg is not None:
            arguments.append(node.args.vararg)
        if node.args.kwarg is not None:
            arguments.append(node.args.kwarg)
        annotations = [argument.annotation for argument in arguments]
        if node.returns is not None:
            annotations.append(node.returns)
        return [annotation for annotation in annotations if annotation is not None]

    def in_class_init(self) -> bool:
        return (
            len(self.contexts) >= 2
            and isinstance(self.contexts[-2].node, ast.ClassDef)
            and isinstance(self.contexts[-1].node, ast.FunctionDef)
            and self.contexts[-1].node.name == "__init__"
        )

    def visit_Return(self, node: ast.Return) -> None:
        if self.in_class_init():
            if node.value is not None:
                self.add_error("B037", node)
        self.check_for_b040_usage(node.value)
        self.generic_visit(node)

    def visit_Yield(self, node: ast.Yield) -> None:
        if self.in_class_init():
            self.add_error("B037", node)
        self.check_for_b040_usage(node.value)
        self.generic_visit(node)

    def visit_YieldFrom(self, node: ast.YieldFrom) -> None:
        if self.in_class_init():
            self.add_error("B037", node)
        self.check_for_b040_usage(node.value)
        self.generic_visit(node)

    def visit(self, node: ast.AST) -> None:
        is_contextful = isinstance(node, CONTEXTFUL_NODES)

        # Decorators are evaluated before the method's arguments and locals bind.
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            self.check_for_b019(node)

        if is_contextful:
            context = Context(node, [])
            self.contexts.append(context)

        self.node_stack.append(node)
        self.node_window.append(node)
        self.node_window = self.node_window[-self.NODE_WINDOW_SIZE :]
        super().visit(node)
        self.node_stack.pop()

        if is_contextful:
            self.contexts.pop()

        self.check_for_b018(node)

    def _exit_exceptions_reraised_before(self, node: ast.ExceptHandler) -> bool:
        # `except (SystemExit, KeyboardInterrupt): raise` before the
        # `except BaseException:` lets the program exit as expected, which is how
        # asyncio catches everything else, including CancelledError.
        parent = self.node_stack[-2] if len(self.node_stack) >= 2 else None
        if not isinstance(parent, (ast.Try, ast.TryStar)):
            return False
        reraised: set[str | None] = set()
        for handler in parent.handlers:
            if handler is node:
                break
            if ExceptBaseExceptionVisitor(handler).re_raised():
                reraised.update(map(_to_name_str, _flatten_excepthandler(handler.type)))
        return {"SystemExit", "KeyboardInterrupt"} <= reraised

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self.add_error("B001", node)
            self.generic_visit(node)
            return

        outer_exceptions = self.b040_caught_exceptions
        if node.name is not None:
            self.b040_caught_exceptions = {
                **outer_exceptions,
                node.name: B040CaughtException(has_note=False),
            }

        names = self.check_for_b013_b014_b029_b030(node)

        if (
            "BaseException" in names
            and not ExceptBaseExceptionVisitor(node).re_raised()
            and not self._exit_exceptions_reraised_before(node)
        ):
            self.add_error("B036", node)

        self.generic_visit(node)

        unused_exceptions = self.b040_caught_exceptions
        if node.name in unused_exceptions and unused_exceptions[node.name].has_note:
            self.add_error("B040", node)
        # This handler may have used the exception of one it is nested in, unless
        # its own exception has the same name.
        self.b040_caught_exceptions = {
            name: exception
            for name, exception in outer_exceptions.items()
            if name == node.name or name in unused_exceptions
        }
        imports = self._b008_binding_imports()
        if imports is not None and node.name is not None:
            self._b008_shadow_bindings((node.name,), imports)

    def _is_only_compared(self) -> bool:
        """Whether the current node is only part of an operand of a comparison.

        Nothing keeps such an operand, so nothing can change it afterwards.
        """
        for parent in reversed(self.node_stack[:-1]):
            if isinstance(parent, ast.Compare):
                return True
            if not isinstance(
                parent, (ast.BinOp, ast.List, ast.Tuple, ast.Dict, ast.Starred)
            ):
                return False
        return False

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if (
            isinstance(node.op, ast.BitOr)
            and id(node) not in self._b050_processed
            and self._is_in_annotation(node)
        ):
            self.check_for_b050(node)
        if isinstance(node.op, ast.Mult):
            for sequence, count in ((node.left, node.right), (node.right, node.left)):
                if (
                    isinstance(sequence, (ast.List, ast.Tuple))
                    and _b915_can_repeat(count)
                    and any(
                        _contains_mutable_literal(element) for element in sequence.elts
                    )
                    and not self._is_only_compared()
                ):
                    self.add_error("B915", node)
                    break
        self.generic_visit(node)

    def visit_UAdd(self, node: ast.UAdd) -> None:
        trailing_nodes = list(map(type, self.node_window[-4:]))
        if trailing_nodes == [ast.UnaryOp, ast.UAdd, ast.UnaryOp, ast.UAdd]:
            originator = cast(ast.UnaryOp, self.node_window[-4])
            self.add_error("B002", originator)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        b040_note_receiver = None
        if isinstance(node.func, ast.Attribute):
            self.check_for_b005(node)
            b040_note_receiver = self.check_for_b040_add_note(node.func)
        # Check for getattr/setattr/delattr with constant attribute names,
        # including ``builtins.getattr`` and import aliases of those builtins.
        attr_func = self._call_from_module(
            node.func,
            "builtins",
            {"getattr", "hasattr", "setattr", "delattr"},
            unbound=True,
        )
        if attr_func is not None:
            with suppress(AttributeError, IndexError):
                if (
                    attr_func in ("getattr", "hasattr")
                    and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value == "__call__"
                    and (attr_func == "hasattr" or self._b004_is_tested(node))
                ):
                    self.add_error("B004", node)
                if (
                    attr_func == "getattr"
                    and len(node.args) == 2
                    and isinstance(node.args[1], ast.Constant)
                    and isinstance(node.args[1].value, str)
                    and _is_identifier(node.args[1].value)
                    and not self._is_mangled_in_class(node.args[1].value)
                ):
                    self.add_error("B009", node)
                elif (
                    (
                        (attr_func == "setattr" and len(node.args) == 3)
                        or (attr_func == "delattr" and len(node.args) == 2)
                    )
                    # Assignment and del can only replace a standalone call.
                    and isinstance(self.node_stack[-2], ast.Expr)
                    and isinstance(node.args[1], ast.Constant)
                    and isinstance(node.args[1].value, str)
                    and _is_identifier(node.args[1].value)
                    and not self._is_mangled_in_class(node.args[1].value)
                    # `x.__debug__ = val` is a syntax error, and so is
                    # `del x.__debug__` from Python 3.14.
                    and node.args[1].value != "__debug__"
                ):
                    self.add_error("B010" if attr_func == "setattr" else "B043", node)

        self.check_for_b017_call(node)
        self.check_for_b026(node)
        self.check_for_b028(node)
        self.check_for_b034(node)
        self.check_for_b039(node)
        self.check_for_b046(node)
        self.check_for_b905(node)
        self.check_for_b910(node)
        self.check_for_b911(node)
        self.check_for_b912(node)
        self.check_for_b917(node)
        self.check_for_b048(node)

        # no need for copying, if used in nested calls it will be replaced
        current_b040_caught_exceptions = self.b040_caught_exceptions
        self.check_for_b040_usage(node.args)
        self.check_for_b040_usage(node.keywords)
        if self.b040_caught_exceptions and (
            _reports_handled_exception(node)
            or self._is_b040_call_on_module_alias(node.func)
        ):
            self._b040_use_current_exception()

        self.generic_visit(node)

        if b040_note_receiver is not None:
            # A note about the exception itself doesn't use it.
            # e.g. `e.add_note(str(e))`
            self.b040_caught_exceptions = {
                **self.b040_caught_exceptions,
                b040_note_receiver: current_b040_caught_exceptions[b040_note_receiver],
            }

    def _is_mangled_in_class(self, name: str) -> bool:
        return (
            name.startswith("__")
            and not name.endswith("__")
            and any(isinstance(context.node, ast.ClassDef) for context in self.contexts)
        )

    def visit_Module(self, node: ast.Module) -> None:
        self.check_for_b021(node)
        self.generic_visit(node)

    def visit_Name(  # noqa: B906 # names don't contain other names
        self, node: ast.Name
    ) -> None:
        imports = self._b008_binding_imports()
        if (
            imports is not None
            and isinstance(node.ctx, (ast.Store, ast.Del))
            and not (
                isinstance(node.ctx, ast.Store)
                and len(self.node_stack) >= 2
                and isinstance(self.node_stack[-2], ast.AnnAssign)
                and self.node_stack[-2].value is None
            )
        ):
            self._b008_shadow_bindings((node.id,), imports)

    def visit_Assign(self, node: ast.Assign) -> None:
        self.check_for_b040_usage(node.value)
        self.check_for_b916(node.targets, node.value)
        for target in node.targets:
            self.check_for_b003(target)
        self.generic_visit(node)

    def check_for_b003(self, target: ast.expr) -> None:
        for name, attribute in _dotted_targets(target):
            if name == "os.environ":
                self.add_error("B003", attribute)

    def check_for_b916(
        self, targets: Iterable[ast.expr], value: ast.expr | None
    ) -> None:
        if not self.contexts or not isinstance(self.contexts[-1].node, ast.Module):
            return
        if isinstance(value, (ast.List, ast.ListComp)):
            alternative = "tuple"
        elif isinstance(value, (ast.Set, ast.SetComp)):
            alternative = "frozenset"
        elif isinstance(value, (ast.Dict, ast.DictComp)):
            alternative = "types.MappingProxyType"
        else:
            return
        for target in targets:
            if isinstance(target, ast.Name) and target.id.isupper():
                self.add_error("B916", target, target.id, alternative)

    def visit_For(self, node: ast.For) -> None:
        self.check_for_b045(node)
        self.check_for_b007(node)
        self.check_for_b020(node)
        self.check_for_b023(node)
        self.check_for_b031(node)
        self.check_for_b909(node)
        self.check_for_b913(node)
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.check_for_b045(node)
        self.check_for_b007(node)
        self.check_for_b020(node)
        self.check_for_b023(node)
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self.check_for_b023(node)
        self.generic_visit(node)

    def visit_ListComp(self, node: ast.ListComp) -> None:
        self.check_for_b023(node)
        self.check_for_b031(node)
        self.generic_visit(node)

    def visit_SetComp(self, node: ast.SetComp) -> None:
        self.check_for_b023(node)
        self.check_for_b031(node)
        self.generic_visit(node)

    def visit_DictComp(self, node: ast.DictComp) -> None:
        self.check_for_b023(node)
        self.check_for_b031(node)
        self.check_for_b035(node)
        self.generic_visit(node)

    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self.check_for_b023(node)
        self.check_for_b031(node)
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        self.check_for_b011(node)
        self.check_for_b044(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.check_for_b902(node)
        imports = self._b008_function_imports()
        if imports is not None:
            self._b008_shadow_named_expr_targets(node.decorator_list, imports)
        self.check_for_b006_and_b008(node)
        if imports is not None:
            self._b008_shadow_named_expr_targets(
                self._b008_function_annotations(node), imports
            )
        self.check_for_b021(node)
        self.check_for_b049(node)
        self.generic_visit(node)
        if self._b008_in_module_child():
            self._b008_shadow_imports((node.name,))
        elif self._b008_in_direct_module_class_child() and imports is not None:
            self._b008_shadow_bindings((node.name,), imports)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.check_for_b901(node)
        self.check_for_b902(node)
        imports = self._b008_function_imports()
        if imports is not None:
            self._b008_shadow_named_expr_targets(node.decorator_list, imports)
        self.check_for_b006_and_b008(node)
        if imports is not None:
            self._b008_shadow_named_expr_targets(
                self._b008_function_annotations(node), imports
            )
        self.check_for_b021(node)
        self.check_for_b049(node)
        self.check_for_b906(node)
        self.generic_visit(node)
        if self._b008_in_module_child():
            self._b008_shadow_imports((node.name,))
        elif self._b008_in_direct_module_class_child() and imports is not None:
            self._b008_shadow_bindings((node.name,), imports)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        # A lambda's defaults are evaluated when the lambda is created and
        # shared between calls, just like a function's defaults.
        if id(node) not in self._b006_checked_lambdas:
            self.check_for_b006_and_b008(node)
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.check_for_b903(node)
        is_module_class = self._b008_in_direct_module_child()
        parent_class_imports = None
        if self._b008_in_direct_module_class_child() and self._b008_class_imports:
            parent_class_imports = self._b008_class_imports[-1]
        if is_module_class:
            definition_nodes = [*node.decorator_list, *node.bases, *node.keywords]
            self._b008_shadow_named_expr_targets(definition_nodes)
            self._b008_class_imports.append(self._b008_imports.copy())
            self._b008_class_globals.append(set())
        self.check_for_b021(node)
        self.check_for_b024_and_b027(node)
        self.check_for_b042(node)
        self.generic_visit(node)
        if is_module_class:
            self._b008_class_imports.pop()
            self._b008_class_globals.pop()
        if self._b008_in_module_child():
            self._b008_shadow_imports((node.name,))
        elif parent_class_imports is not None:
            self._b008_shadow_bindings((node.name,), parent_class_imports)

    def visit_Try(self, node: ast.Try | ast.TryStar) -> None:
        self.check_for_b012(node)
        self.check_for_b025(node)
        self.check_for_b047(node)
        self.generic_visit(node)

    def visit_TryStar(self, node: ast.TryStar) -> None:
        outer_trystar = self.in_trystar
        self.in_trystar = "*"
        self.visit_Try(node)
        self.in_trystar = outer_trystar

    def visit_Compare(self, node: ast.Compare) -> None:
        self.check_for_b015(node)
        self.generic_visit(node)

    def visit_Raise(self, node: ast.Raise) -> None:
        if node.exc is None:
            self._b040_use_current_exception()
        else:
            self.check_for_b040_usage(node.exc)
            self.check_for_b040_usage(node.cause)
        self.check_for_b016(node)
        self.check_for_b904(node)
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        self.check_for_b017(node)
        self.check_for_b022(node)
        self.check_for_b908(node)
        self.generic_visit(node)

    def visit_MatchAs(self, node: ast.MatchAs) -> None:
        imports = self._b008_binding_imports()
        if imports is not None and node.name is not None:
            self._b008_shadow_bindings((node.name,), imports)
        self.generic_visit(node)

    def visit_MatchMapping(self, node: ast.MatchMapping) -> None:
        imports = self._b008_binding_imports()
        if imports is not None and node.rest is not None:
            self._b008_shadow_bindings((node.rest,), imports)
        self.generic_visit(node)

    def visit_MatchStar(self, node: ast.MatchStar) -> None:
        imports = self._b008_binding_imports()
        if imports is not None and node.name is not None:
            self._b008_shadow_bindings((node.name,), imports)
        self.generic_visit(node)

    def visit_Global(self, node: ast.Global) -> None:
        if self._b008_in_direct_module_class_scope() and self._b008_class_globals:
            self._b008_class_globals[-1].update(node.names)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        self.check_for_b907(node)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None:
            self.check_for_b003(node.target)
        self.check_for_b006_in_namedtuple(node)
        self.check_for_b032(node)
        self.check_for_b040_usage(node.value)
        self.check_for_b916([node.target], node.value)
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self.check_for_b040_usage(node.value)
        self.generic_visit(node)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        if isinstance(node.target, ast.Name) and (
            self._b008_in_module_scope()
            or (
                len(self.contexts) >= 2
                and isinstance(self.contexts[0].node, ast.Module)
                and all(
                    isinstance(context.node, EAGER_COMPREHENSION_NODES)
                    for context in self.contexts[1:]
                )
            )
        ):
            self._b008_shadow_imports((node.target.id,))
        self.check_for_b040_usage(node.value)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        self.check_for_b005(node)
        if self._b008_in_module_scope():
            for name in node.names:
                bound_name = name.asname or name.name.partition(".")[0]
                qualified_name = name.name if name.asname else bound_name
                if self._b008_is_direct_module_statement():
                    self._b008_imports[bound_name] = qualified_name
                else:
                    self._b008_shadow_imports((bound_name,))
        elif (imports := self._b008_binding_imports()) is not None:
            self._b008_shadow_bindings(
                (name.asname or name.name.partition(".")[0] for name in node.names),
                imports,
            )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self.check_for_b005(node)
        if self._b008_in_module_scope():
            for name in node.names:
                if name.name == "*":
                    self._b008_shadow_imports(self._b008_imports)
                elif (
                    self._b008_is_direct_module_statement()
                    and node.level == 0
                    and node.module is not None
                ):
                    self._b008_imports[name.asname or name.name] = (
                        f"{node.module}.{name.name}"
                    )
                else:
                    self._b008_shadow_imports((name.asname or name.name,))
        elif (imports := self._b008_binding_imports()) is not None:
            if any(name.name == "*" for name in node.names):
                self._b008_shadow_bindings(imports, imports)
            else:
                self._b008_shadow_bindings(
                    (name.asname or name.name for name in node.names), imports
                )
        self.generic_visit(node)

    def visit_Set(self, node: ast.Set) -> None:
        self.check_for_b033(node)
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        if id(node) not in self._b050_processed and self._is_b050_union(node):
            self.check_for_b050(node)
        self.generic_visit(node)

    def visit_Dict(self, node: ast.Dict) -> None:
        self.check_for_b041(node)
        self.generic_visit(node)

    def check_for_b041(self, node: ast.Dict) -> None:
        # Complain if there are duplicate key-value pairs in a dictionary literal.
        def convert_to_value(item: ast.expr, *, typed: bool = False) -> Any:
            if isinstance(item, ast.Tuple):
                return tuple(convert_to_value(i, typed=typed) for i in item.elts)
            if isinstance(item, ast.Name):
                return B041VariableKeyType(item.id)
            is_static, value = _literal_value(item)
            if not is_static:
                return B041UnhandledKeyType()
            # 1 and True are the same key, but the type of the last value matters.
            return (type(value), value) if typed else value

        last_values: dict[Any, Any] = {}
        for key_node, value_node in zip(node.keys, node.values, strict=True):
            if key_node is None:
                # An unpacking can replace any earlier key's value.
                last_values.clear()
                continue
            key = convert_to_value(key_node)
            value = convert_to_value(value_node, typed=True)
            if key in last_values and last_values[key] == value:
                self.add_error("B041", key_node)
            last_values[key] = value

    def check_for_b005(self, node: ast.Import | ast.ImportFrom | ast.Call) -> None:
        if isinstance(node, ast.Import):
            for name in node.names:
                self._b005_imports.add(name.asname or name.name)
        elif isinstance(node, ast.ImportFrom):
            for name in node.names:
                self._b005_imports.add(f"{node.module}.{name.name or name.asname}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr not in B005_METHODS:
                return  # method name doesn't match

            if (
                isinstance(node.func.value, ast.Name)
                and node.func.value.id in self._b005_imports
            ):
                return  # method is being run on an imported module

            if (
                len(node.args) != 1
                or not isinstance(node.args[0], ast.Constant)
                or not isinstance(node.args[0].value, (str, bytes))
            ):
                return  # used arguments don't match the builtin strip

            value = node.args[0].value
            if len(value) == 1:
                return  # stripping just one character

            if len(value) == len(set(value)):
                return  # no characters appear more than once

            self.add_error("B005", node)

    def check_for_b006_and_b008(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda
    ) -> None:
        if isinstance(node, ast.Lambda):
            # Only B006 is reported for a lambda (see below), so the
            # B008 import tracking is not needed here.
            imported_names = None
        else:
            imported_names = self._b008_function_imports()
        visitor = FunctionDefDefaultsVisitor(
            error_codes["B006"],
            error_codes["B008"],
            self.b008_b039_extend_immutable_calls,
            imported_names,
        )
        for default in node.args.defaults + node.args.kw_defaults:
            if default is not None:
                visitor.visit(default)
        self._b006_checked_lambdas.update(visitor.lambda_ids)
        if isinstance(node, ast.Lambda):
            # A call in a lambda's default usually captures a value on purpose.
            visitor.errors = [
                err for err in visitor.errors if err.message.startswith("B006")
            ]
        self.errors.extend(visitor.errors)

    def check_for_b006_in_namedtuple(self, node: ast.AnnAssign) -> None:
        """Check the default of a ``typing.NamedTuple`` field.

        It becomes an argument default of the generated ``__new__``, so all
        instances created without a value for the field share it.
        """
        class_node = self.contexts[-1].node
        if (
            node.value is None
            or not node.simple
            or not isinstance(class_node, ast.ClassDef)
            or not any(
                self._call_from_module(base, module, {"NamedTuple"})
                for base in class_node.bases
                for module in ("typing", "typing_extensions")
            )
        ):
            return
        visitor = FunctionDefDefaultsVisitor(error_codes["B006"], error_codes["B008"])
        visitor.visit(node.value)
        self._b006_checked_lambdas.update(visitor.lambda_ids)
        self.errors.extend(
            err for err in visitor.errors if err.message.startswith("B006")
        )

    def check_for_b039(self, node: ast.Call) -> None:
        func = node.func.value if isinstance(node.func, ast.Subscript) else node.func
        if (
            self._call_from_module(func, "contextvars", {"ContextVar"}, unbound=True)
            is None
        ):
            return
        # ContextVar only takes one kw currently, but better safe than sorry
        default = next((kw.value for kw in node.keywords if kw.arg == "default"), None)
        if default is None:
            return

        visitor = FunctionDefDefaultsVisitor(
            error_codes["B039"],
            error_codes["B039"],
            self.b008_b039_extend_immutable_calls,
        )
        visitor.visit(default)
        self._b006_checked_lambdas.update(visitor.lambda_ids)
        self.errors.extend(visitor.errors)

    def check_for_b007(self, node: ast.For | ast.AsyncFor) -> None:
        targets = NameFinder()
        for name_node in _assignment_name_nodes(node.target):
            targets.visit(name_node)
        ctrl_names = set(filter(lambda s: not s.startswith("_"), targets.names))
        body = NameFinder()
        for expr in node.body + node.orelse:
            body.visit(expr)
        unused_names = ctrl_names - set(body.names)
        # The target can read a loop variable too: `for i, out[i] in enumerate(x):`
        unused_names -= {
            n.id
            for n in ast.walk(node.target)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
        }
        scope = self.contexts[-1].node
        # Names bound in a class body are not visible to the functions nested in it.
        if unused_names and not isinstance(scope, ast.ClassDef):
            unused_names -= self._closure_reads(scope)
        if unused_names and self._reads_scope_by_name(node.body + node.orelse):
            return
        for name in sorted(unused_names):
            if self._replaces_default(node, name):
                continue
            n = targets.names[name][0]
            self.add_error("B007", n, name)

    def _replaces_default(self, loop: ast.For | ast.AsyncFor, name: str) -> bool:
        """Whether `name` is assigned a default before `loop` and read after it, as
        in ``index = -1``, ``for index, item in enumerate(items): ...`` and
        ``return index``. All three have to be in the same block."""
        before: list[ast.stmt] = []
        after: list[ast.stmt] = []
        statement: ast.stmt = loop
        for parent in reversed(self.node_stack[:-1]):
            for block in _child_blocks(parent):
                if statement in block:
                    index = block.index(statement)
                    before = block[:index] + before
                    after += block[index + 1 :]
            # A `with` block belongs to the block it is in, as it runs along with it.
            if not isinstance(parent, (ast.With, ast.AsyncWith)):
                break
            statement = parent
        for earlier in reversed(before):
            if isinstance(earlier, ast.AnnAssign) and earlier.value is None:
                continue
            if name in _module_bound_names(earlier):
                targets: list[ast.expr] = []
                if isinstance(earlier, ast.Assign):
                    targets = earlier.targets
                elif isinstance(earlier, ast.AnnAssign):
                    targets = [earlier.target]
                return any(
                    name in names_from_assignments(target) for target in targets
                ) and bool(_reads_before_binding(after, name))
        return False

    def _reads_scope_by_name(self, body: list[ast.stmt]) -> bool:
        """Whether `body` has a call that can read any variable of its scope:
        ``locals()``, ``vars()``, or ``eval()`` and ``exec()`` without namespaces."""
        for stmt in body:
            for node in children_in_scope(stmt):
                if not isinstance(node, ast.Call):
                    continue
                args = len(node.args) + len(node.keywords)
                names = {0: {"locals", "vars"}, 1: {"eval", "exec"}}.get(args)
                if names and self._call_from_module(
                    node.func, "builtins", names, unbound=True
                ):
                    return True
        return False

    def _closure_reads(self, scope: Any) -> set[str]:
        """Names read by functions nested in `scope`, as resolved by CPython:
        their free variables, plus (for a function or module) the globals
        they read when the name is global in the enclosing table."""
        if id(scope) not in self._closure_reads_cache:
            if self._symtable_root is False:  # once per file
                try:
                    source = "".join(self.lines)
                    self._symtable_root = symtable.symtable(
                        source, self.filename, "exec"
                    )
                except Exception:  # SyntaxError, ValueError, ...: no exemption
                    self._symtable_root = None
            table, module = self._symtable_root, isinstance(scope, ast.Module)
            scope_globals: set[str] = set()
            if not module:
                key = (scope.name, scope.lineno)
                table = next(
                    (
                        t
                        for t in _nested_tables(table, deep=True)
                        if isinstance(t, symtable.Function)
                        and (t.get_name(), t.get_lineno()) == key
                    ),
                    None,
                )
                if table is not None:
                    # A `global` declaration makes the loop target global too, in
                    # which case nested readers have no free variable.
                    scope_globals = {
                        s.get_name() for s in table.get_symbols() if s.is_global()
                    }
            reads: set[str] = set()
            for t in _nested_tables(table, deep=module):
                if module:
                    reads.update(
                        s.get_name()
                        for s in t.get_symbols()
                        if s.is_global() and s.is_referenced()
                    )
                else:
                    reads.update(t.get_frees())
            if scope_globals:
                # Referenced globals don't propagate through intermediate
                # functions, so look at every function nested in the scope. A
                # name bound locally in between is not global in the table that
                # reads it, so shadowing still counts as unused.
                for t in _nested_tables(table, deep=True):
                    reads.update(
                        s.get_name()
                        for s in t.get_symbols()
                        if s.get_name() in scope_globals
                        and s.is_global()
                        and s.is_referenced()
                    )
            self._closure_reads_cache[id(scope)] = reads
        return self._closure_reads_cache[id(scope)]

    def check_for_b011(self, node: ast.Assert) -> None:
        if isinstance(node.test, ast.Constant) and node.test.value is False:
            self.add_error("B011", node)

    def check_for_b012(self, node: ast.Try | ast.TryStar) -> None:
        def _loop(node: ast.AST, bad_node_types: tuple[type[ast.AST], ...]) -> None:
            if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)):
                return

            if isinstance(node, (ast.While, ast.For, ast.AsyncFor)):
                for statement in node.body:
                    _loop(statement, (ast.Return,))
                # A break or continue in a loop's else suite targets an outer loop.
                for statement in node.orelse:
                    _loop(statement, bad_node_types)
                return

            if isinstance(node, (ast.Try, ast.TryStar)):
                # The nested try checks its own finally when we visit it.
                for child in (*node.body, *node.handlers, *node.orelse):
                    _loop(child, bad_node_types)
                return

            if isinstance(node, bad_node_types):
                # All Return, Continue, Break nodes have lineno and col_offset
                self.add_error("B012", cast(AstPositionNode, node), self.in_trystar)

            for child in ast.iter_child_nodes(node):
                _loop(child, bad_node_types)

        for child in node.finalbody:
            _loop(child, (ast.Return, ast.Continue, ast.Break))

    def check_for_b013_b014_b029_b030(self, node: ast.ExceptHandler) -> list[str]:
        handlers: Iterable[ast.expr | None] = _flatten_excepthandler(node.type)
        names: list[str] = []
        bad_handlers: list[object] = []
        ignored_handlers: list[ast.expr | None] = []

        for handler in handlers:
            if isinstance(handler, (ast.Name, ast.Attribute)):
                name = _to_name_str(handler)
                if name is None:
                    ignored_handlers.append(handler)
                else:
                    names.append(name)
            elif isinstance(handler, B030_RUNTIME_HANDLERS) or (
                # a tuple can't be an item of another one
                handler is node.type
                and isinstance(handler, ast.BinOp)
                and _may_be_exception_tuple(handler)
            ):
                # The handler is only known at runtime, e.g. `except ERRORS[key]:`
                # or `except A if cond else ():`, so it may well be valid.
                ignored_handlers.append(handler)
            else:
                bad_handlers.append(handler)
        if bad_handlers:
            self.add_error("B030", node)
        if len(names) == 0 and not bad_handlers and not ignored_handlers:
            self.add_error(
                "B029",
                node,
                self.in_trystar,
            )
        elif (
            len(names) == 1
            and not bad_handlers
            and not ignored_handlers
            and isinstance(node.type, ast.Tuple)
        ):
            self.add_error(
                "B013",
                node,
                *names,
                self.in_trystar,
            )
        else:
            shadowed = frozenset(
                name
                for name in names
                if not self._bare_name_is_from("builtins", name, module_level=True)
                or self._is_locally_shadowed("builtins", name, name)
                or self._is_from_rebound_module(name)
            )
            maybe_error = _check_redundant_excepthandlers(
                names, node, self.in_trystar, shadowed
            )
            if maybe_error is not None:
                self.errors.append(maybe_error)
        return names

    def _is_from_rebound_module(self, name: str) -> bool:
        """Whether a dotted ``name`` starts with a rebound module name.

        ``json.JSONDecodeError`` is only known to be a ``ValueError`` while
        ``json`` is the standard library module.
        """
        module, dot, _ = name.partition(".")
        return bool(dot) and self._is_rebound(module, module)

    def check_for_b015(self, node: ast.Compare) -> None:
        if not isinstance(self.node_stack[-2], ast.Expr):
            return
        # An overloaded comparison can intentionally raise or warn in a test.
        # node_stack is local to the current scope, so nested function bodies
        # do not inherit an outer assertion context manager.
        if any(
            isinstance(ancestor, ast.With)
            and any(self._is_assertRaises_like(item) for item in ancestor.items)
            for ancestor in self.node_stack
        ):
            return
        # An ordering or membership test raises a TypeError for types that don't
        # support it, so directly in a `try` or `with suppress(...)` it may be
        # run only to see it raise.
        # `==` rarely raises there, and may well be a mistyped `=`.
        statement, parent = self.node_stack[-2], self.node_stack[-3]
        if isinstance(parent, (ast.Try, ast.TryStar)):
            caught = bool(parent.handlers) and statement in parent.body
        else:
            caught = isinstance(parent, ast.With) and any(
                call is not None and call.args
                for call in map(self._suppress_call, parent.items)
            )
        if caught and any(isinstance(op, B015_RAISING_OPERATORS) for op in node.ops):
            return
        self.add_error("B015", node)

    def check_for_b016(self, node: ast.Raise) -> None:
        exc = node.exc
        if exc is None:
            return
        # A formatted or concatenated string is still a string:
        # `raise "bad %s" % x`, `raise "bad {}".format(x)` and `raise "bad " + x`.
        is_operation = False
        while isinstance(exc, ast.BinOp) and isinstance(exc.op, (ast.Add, ast.Mod)):
            exc = exc.left
            is_operation = True
        if (
            isinstance(exc, ast.Call)
            and isinstance(exc.func, ast.Attribute)
            and (
                exc.func.attr == "format"
                # A single-field f-string can return a str subclass with its
                # own format_map method.
                or (
                    exc.func.attr == "format_map"
                    and isinstance(exc.func.value, ast.Constant)
                )
            )
        ):
            exc = exc.func.value if _is_string(exc.func.value) else None
        elif sys.version_info >= (3, 14) and isinstance(exc, ast.TemplateStr):
            self.add_error("B016", node)
        elif is_operation and not _is_string(exc):
            return
        if isinstance(
            exc,
            (ast.JoinedStr, ast.Constant, ast.Tuple, ast.List, ast.Set, ast.Dict),
        ):
            self.add_error("B016", node)

    def check_for_b017(self, node: ast.With) -> None:
        """Checks for use of the evil syntax 'with assertRaises(Exception):'
        or 'with pytest.raises(Exception)'.

        This form of assertRaises will catch everything that subclasses
        Exception, which happens to be the vast majority of Python internal
        errors, including the ones raised when a non-existing method/function
        is called, or a function is called with an invalid dictionary key
        lookup.
        """
        for item in node.items:
            item_context = item.context_expr
            if not isinstance(item_context, ast.Call) or item.optional_vars:
                continue

            expected = [
                *item_context.args,
                *(
                    kw.value
                    for kw in item_context.keywords
                    if kw.arg == "expected_exception"
                ),
            ]
            if len(expected) != 1 or not any(
                isinstance(exc, ast.Name) and exc.id in {"Exception", "BaseException"}
                for exc in _flatten_excepthandler(expected[0])
            ):
                continue

            func = item_context.func
            if isinstance(func, ast.Attribute) and func.attr == "assertRaises":
                self.add_error("B017", node)
                return

            is_pytest_raises = self._call_from_module(func, "pytest", {"raises"})
            if is_pytest_raises and not any(
                kw.arg in {"match", "check"}
                and not (
                    isinstance(kw.value, ast.Constant) and kw.value.value in (None, "")
                )
                for kw in item_context.keywords
            ):
                self.add_error("B017", node)
                return

    def check_for_b017_call(self, node: ast.Call) -> None:
        """Checks for the call form, 'assertRaises(Exception, func, arg)' or
        'pytest.raises(Exception, func, arg)'.

        It calls func right away, so it is as broad as the with form. A
        `match` or `check` filter needs the with form, since keyword arguments
        go to func here. Only a standalone call is reported: `pytest.raises`
        returns the exception info there, which the test can still inspect.
        A rebound `Exception`, `BaseException` or `pytest` is left alone.
        """
        if (
            len(node.args) < 2
            or not isinstance(self.node_stack[-2], ast.Expr)
            or any(isinstance(arg, ast.Starred) for arg in node.args[:2])
            or not any(
                isinstance(exc, ast.Name)
                and exc.id in {"Exception", "BaseException"}
                and not self._is_rebound(exc.id, "builtins")
                for exc in _flatten_excepthandler(node.args[0])
            )
        ):
            return

        func = node.func
        if isinstance(func, ast.Attribute) and func.attr == "assertRaises":
            self.add_error("B017", node)
        elif self._call_from_module(func, "pytest", {"raises"}) and not (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and self._is_rebound(func.value.id, "pytest")
        ):
            self.add_error("B017", node)

    def _is_rebound(self, name: str, module: str) -> bool:
        """Whether ``name`` may not be the builtin or the module ``<module>`` here.

        That is when an enclosing function takes it as a parameter, or when
        the module, an enclosing function or the class body the code sits in
        binds it. Importing ``<module>`` as that name doesn't count.
        """
        last_idx = len(self.contexts) - 1
        for idx, context in enumerate(self.contexts):
            scope = context.node
            if isinstance(scope, ast.ClassDef):
                # methods don't see the names of the class body
                if idx != last_idx:
                    continue
            elif isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if name in _function_arg_names(scope.args):
                    return True
            elif not isinstance(scope, ast.Module):
                continue
            key = (scope, name, module)
            if key not in self._rebound_names:
                self._rebound_names[key] = _binds_name(scope.body, name, module)
            if self._rebound_names[key]:
                return True
        return False

    def check_for_b019(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        if not self.contexts or not isinstance(self.contexts[-1].node, ast.ClassDef):
            return

        # `__new__` takes the class, not an instance, just like a classmethod.
        if node.name == "__new__":
            return

        # The class of an enum keeps its members alive, with or without a cache.
        if self._is_enum_class(self.contexts[-1].node):
            return

        for decorator in node.decorator_list:
            func = decorator.func if isinstance(decorator, ast.Call) else decorator
            if is_name(func, "classmethod") or is_name(func, "staticmethod"):
                return
            cache = self._call_from_module(
                func, "functools", {"cache", "lru_cache"}, unbound=True
            )
            if (
                cache == "lru_cache"
                and isinstance(decorator, ast.Call)
                and _lru_cache_disabled(decorator)
            ):
                continue
            if cache or self._call_from_module(
                func, "async_lru", {"alru_cache"}, unbound=True
            ):
                self.add_error("B019", decorator)
                return

    def _is_enum_class(
        self, node: ast.ClassDef, seen: frozenset[str] = frozenset()
    ) -> bool:
        """Whether ``node`` inherits from a class of the ``enum`` module.

        A base defined in this module is resolved through its own bases.
        """
        # The body of an enclosing class can hide a class of the module from
        # the checked class, but not from the bases it is resolved through.
        hidden: set[str] = set()
        outer = self.contexts[-2].node
        if not seen and isinstance(outer, ast.ClassDef):
            hidden.update(*map(_module_bound_names, outer.body))
        for base in node.bases:
            if self._call_from_module(base, "enum", B019_ENUM_BASES, unbound=True):
                return True
            if isinstance(base, ast.Name) and base.id not in seen | hidden:
                local = self._module_class_defs().get(base.id)
                if (
                    local is not None
                    and not self._is_locally_shadowed("builtins", base.id, base.id)
                    and self._is_enum_class(local, seen | {base.id})
                ):
                    return True
        return False

    def check_for_b049(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        # Decorators are applied bottom-up, so a property/classmethod/staticmethod
        # listed *after* @abstractmethod is applied first, and abstractmethod then
        # tries to set `__isabstractmethod__` on a read-only descriptor.
        abstract_decorator: ast.expr | None = None
        for decorator in node.decorator_list:
            path = ".".join(compose_call_path(decorator))
            if path == "abstractmethod" or self._call_from_module(
                decorator, "abc", {"abstractmethod"}
            ):
                abstract_decorator = decorator
            elif abstract_decorator is not None and (
                path in B049_DESCRIPTORS
                or self._call_from_module(decorator, "builtins", B049_DESCRIPTORS)
                or (
                    isinstance(decorator, ast.Attribute)
                    and decorator.attr in B049_PROPERTY_ACCESSORS
                )
            ):
                self.add_error("B049", abstract_decorator, path)
                return

    def check_for_b020(self, node: ast.For | ast.AsyncFor) -> None:
        iterset = B020AttributeFinder()
        iterset.visit(node.iter)
        iterset_names = set(iterset.names)

        # `for self.a in self.b` rebinds an attribute, not the name `self`, so
        # comparing the bare base name reports every loop over a sibling
        # attribute of the same object. Compare the whole dotted path instead.
        candidates: dict[str, ast.expr] = dict(_dotted_targets(node.target))
        if candidates:
            iterset_names |= iterset.paths

        # a name that only ever appears in load context is the *base* of an
        # attribute or subscript target, not something the loop rebinds.
        # Only the top-level bindings of the target share a name with the
        # pre-existing iterable; a name bound inside a nested destructuring
        # pattern, like `series` in
        # `for i, (ax, (series, name)) in enumerate(zip(axs, series))`,
        # shadows a value the iterable expression already read and is not
        # what the loop rebinds on each iteration.
        top_level: list[ast.expr] = (
            node.target.elts
            if isinstance(node.target, (ast.Tuple, ast.List))
            else [node.target]
        )
        for element in top_level:
            if isinstance(element, ast.Starred):
                element = element.value
            if isinstance(element, ast.Name):
                candidates.setdefault(element.id, element)

        for name in sorted(candidates):
            if name in iterset_names:
                self.add_error("B020", candidates[name], name)

    def check_for_b023(  # noqa: C901
        self,
        loop_node: (
            ast.For
            | ast.AsyncFor
            | ast.While
            | ast.GeneratorExp
            | ast.SetComp
            | ast.ListComp
            | ast.DictComp
        ),
    ) -> None:
        """Check that functions (including lambdas) do not use loop variables.

        https://docs.python-guide.org/writing/gotchas/#late-binding-closures from
        functions - usually but not always lambdas - defined inside a loop are a
        classic source of bugs.

        For each use of a variable inside a function defined inside a loop, we
        emit a warning if that variable is reassigned on each loop iteration
        (outside the function).  This includes but is not limited to explicit
        loop variables like the `x` in `for x in range(3):`.
        """
        # Because most loops don't contain functions, it's most efficient to
        # implement this "backwards": first we find all the candidate variable
        # uses, and then if there are any we check for assignment of those names
        # inside the loop body.
        immediately_called = self._immediately_called_functions(loop_node)
        # lambdas that are called in the iteration, but whose results can outlive it
        kept_results = [*self._functions_called_by_inner_loops(loop_node)]
        safe_functions: list[ast.AsyncFunctionDef | ast.Lambda | ast.FunctionDef] = [
            *kept_results
        ]
        # names bound by the functions a nested function is defined in
        enclosing_names: dict[ast.AST, set[str]] = defaultdict(set)
        suspicious_variables = []
        for node in ast.walk(loop_node):
            # check if function is immediately consumed to avoid false alarm
            if isinstance(node, ast.Call):
                # check for filter&reduce
                if (
                    isinstance(node.func, ast.Name)
                    and node.func.id in ("filter", "reduce", "map")
                ) or self._call_from_module(node.func, "functools", {"reduce"}):
                    for arg in node.args:
                        if isinstance(arg, FUNCTION_NODES):
                            safe_functions.append(arg)

                # an immediately-invoked lambda runs before the iteration ends
                if isinstance(node.func, ast.Lambda) and not _has_generator(node.func):
                    safe_functions.append(node.func)
                    kept_results.append(node.func)

                # re.sub() and re.subn() call the replacement before they return
                if self._call_from_module(node.func, "re", {"sub", "subn"}):
                    for arg in (
                        *node.args[1:2],
                        *(kw.value for kw in node.keywords if kw.arg == "repl"),
                    ):
                        if isinstance(arg, FUNCTION_NODES):
                            safe_functions.append(arg)

                # assertRaises() and the like call the function before they
                # return, and don't return its result
                function_argument = None
                if isinstance(node.func, ast.Attribute):
                    function_argument = B023_UNITTEST_METHODS.get(node.func.attr)
                if self._call_from_module(node.func, "pytest", {"raises"}):
                    function_argument = 1
                if function_argument is not None:
                    for arg in node.args[function_argument : function_argument + 1]:
                        if isinstance(arg, FUNCTION_NODES):
                            safe_functions.append(arg)

                # list(takewhile(lambda ...)) and the like exhaust or drop the
                # iterator before they return
                if (
                    node.args
                    and isinstance(iterator := node.args[0], ast.Call)
                    and (
                        consumer := self._call_from_module(
                            node.func, "builtins", B023_ITERATOR_CONSUMERS, unbound=True
                        )
                    )
                    and (
                        function := self._call_from_module(
                            iterator.func, "itertools", B023_ITERTOOLS_FUNCTIONS
                        )
                    )
                    # the group that next() returns still calls the key function
                    and (consumer, function) != ("next", "groupby")
                ):
                    for arg in (
                        *iterator.args,
                        *(keyword.value for keyword in iterator.keywords),
                    ):
                        if isinstance(arg, ast.Lambda):
                            safe_functions.append(arg)
                            kept_results.append(arg)

                # check for key=
                for keyword in node.keywords:
                    if keyword.arg == "key" and isinstance(
                        keyword.value, FUNCTION_NODES
                    ):
                        safe_functions.append(keyword.value)

            # mark `return lambda: x` as safe
            # does not (currently) check inner lambdas in a returned expression
            # e.g. `return (lambda: x, )
            if isinstance(node, ast.Return):
                if isinstance(node.value, FUNCTION_NODES):
                    safe_functions.append(node.value)

            # a function that is only ever *called* in the loop body cannot
            # outlive the iteration its free variables were assigned in
            if (
                isinstance(node, (ast.FunctionDef, ast.Lambda))
                and node in immediately_called
            ):
                safe_functions.append(node)

            if not isinstance(node, FUNCTION_NODES):
                continue
            argnames = {
                arg.arg for arg in ast.walk(node.args) if isinstance(arg, ast.arg)
            } | enclosing_names[node]
            body: list[ast.AST] = (
                [node.body] if isinstance(node, ast.Lambda) else [*node.body]
            )
            # a function defined in this one sees its parameters and local names
            scope_nodes = list(
                itertools.chain.from_iterable(map(_scope_binding_nodes, body))
            )
            # imports, `except ... as`, and nested functions and classes bind names too
            argnames.update(*map(_module_bound_names, body))
            bound_names = (
                argnames
                | {
                    name.id
                    for name in scope_nodes
                    if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Store)
                }
                | set(filter(None, map(_match_capture_name, scope_nodes)))
            )
            for child in itertools.chain.from_iterable(map(ast.walk, body)):
                if isinstance(child, FUNCTION_NODES):
                    enclosing_names[child] |= bound_names

            # find unsafe functions, and iterators that a safe one returns
            is_safe = node in safe_functions
            late_names: set[ast.Name] = set()
            if isinstance(node, ast.Lambda) and node in kept_results:
                late_names.update(self._names_looked_up_later(node.body))
                # the loop is over when a returned result is read
                if late_names and any(
                    isinstance(statement, ast.Return) and node in ast.walk(statement)
                    for statement in children_in_scope(loop_node)
                ):
                    late_names.clear()
            elif is_safe and isinstance(node, ast.FunctionDef):
                # The call runs now, but a generator or lambda it returns can be
                # saved for later. Only look at returns in the function's own scope.
                for stmt in scope_nodes:
                    if isinstance(stmt, ast.Return) and isinstance(
                        stmt.value, (ast.GeneratorExp, ast.Lambda)
                    ):
                        late_names.update(self._names_looked_up_later(stmt.value))
                if late_names and not self._saves_call_result(loop_node, node.name):
                    late_names.clear()
            if not is_safe or late_names:
                body_nodes = itertools.chain.from_iterable(map(ast.walk, body))
                shadowed = _names_shadowed_in_nested_functions(body)
                errors = []
                for name in body_nodes:
                    if capture := _match_capture_name(name):
                        argnames.add(capture)
                    elif isinstance(name, ast.Name) and name.id not in argnames:
                        if isinstance(name.ctx, ast.Load):
                            if id(name) not in shadowed:
                                errors.append(name)
                        elif isinstance(name.ctx, ast.Store):
                            argnames.add(name.id)
                for err in errors:
                    if is_safe and err not in late_names:
                        continue
                    if err.id not in argnames and err not in self._b023_seen:
                        self._b023_seen.add(err)  # dedupe across nested loops
                        suspicious_variables.append(err)

        if suspicious_variables:
            if isinstance(loop_node, (ast.For, ast.AsyncFor, ast.While)):
                reassigned_in_loop = set(self._get_assigned_names(loop_node))
            elif isinstance(
                loop_node, (ast.GeneratorExp, ast.SetComp, ast.ListComp, ast.DictComp)
            ):
                # For comprehensions, the iteration variables are implicitly reassigned
                reassigned_in_loop = {
                    name
                    for generator in loop_node.generators
                    for name in names_from_assignments(generator.target)
                }
            else:
                reassigned_in_loop = set()

        for err in sorted(suspicious_variables, key=lambda n: n.id):
            if err.id in reassigned_in_loop:
                self.add_error("B023", err, err.id)

    def _saves_call_result(self, loop_node: ast.AST, name: str) -> bool:
        """Is the result of a direct call saved in a container?"""
        body = getattr(loop_node, "body", [])
        before_exit = set(_before_loop_exit(body))
        # A container made in the loop may be read in the same iteration.
        made_in_loop = {bound for stmt in body for bound in _module_bound_names(stmt)}
        parents, names_used, _ = self._scope_reference_index(loop_node)
        for reference in names_used[name]:
            # _immediately_called_functions established that every use is a call.
            call = parents[id(reference)]
            parent = parents[id(call)]
            if parent in before_exit:
                continue
            if (
                isinstance(parent, ast.Call)
                and isinstance(parent.func, ast.Attribute)
                and parent.func.attr in {"add", "append", "appendleft", "insert"}
                and parent.args[-1] is call
            ):
                container = parent.func.value
            else:
                if isinstance(parent, ast.Assign) and len(parent.targets) == 1:
                    target = parent.targets[0]
                elif isinstance(parent, ast.AnnAssign) and parent.value is call:
                    target = parent.target
                else:
                    continue
                # Slice assignment consumes the iterator.
                if not isinstance(target, ast.Subscript) or isinstance(
                    target.slice, ast.Slice
                ):
                    continue
                container = target.value
            if not isinstance(container, ast.Name) or container.id not in made_in_loop:
                return True
        return False

    def _names_looked_up_later(self, node: ast.expr) -> Iterator[ast.Name]:
        """Names in `node` that are only looked up when its value is read.

        In ``(limit, map(lambda v: v < limit, values))`` that is the second
        ``limit``. The first iterable of a generator expression is evaluated at
        once, and so are the arguments of a function that isn't lazy.
        """
        if isinstance(node, (ast.Tuple, ast.List)):
            for element in node.elts:
                yield from self._names_looked_up_later(element)
        elif isinstance(node, ast.IfExp):
            yield from self._names_looked_up_later(node.body)
            yield from self._names_looked_up_later(node.orelse)
        elif isinstance(node, ast.Lambda):
            for child in ast.walk(node.body):
                if isinstance(child, ast.Name):
                    yield child
        elif isinstance(node, ast.GeneratorExp):
            first = node.generators[0].iter
            yield from self._names_looked_up_later(first)
            at_once = set(ast.walk(first))
            for child in ast.walk(node):
                if isinstance(child, ast.Name) and child not in at_once:
                    yield child
        elif isinstance(node, ast.Call) and (
            self._call_from_module(
                node.func, "builtins", B023_LAZY_BUILTINS, unbound=True
            )
            or self._call_from_module(
                node.func, "itertools", B023_ITERTOOLS_FUNCTIONS | {"chain", "islice"}
            )
        ):
            for argument in (*node.args, *(kw.value for kw in node.keywords)):
                yield from self._names_looked_up_later(argument)

    def _functions_called_by_inner_loops(
        self, loop_node: ast.AST
    ) -> Iterator[ast.Lambda]:
        """Lambdas that only the iterator of a loop inside `loop_node` calls.

        In ``for chunk in iter(lambda: f.read(size), b"")`` the iterator is gone
        when the loop ends, so the lambda doesn't outlive the iteration of
        `loop_node` it was created in. If the inner loop itself rebinds a name
        that the lambda uses, the check of the inner loop reports it.
        """
        pending = list(ast.iter_child_nodes(loop_node))
        while pending:
            node = pending.pop()
            # the loops in these run when they are called or read
            if isinstance(node, (*FUNCTION_NODES, ast.GeneratorExp)):
                continue
            if isinstance(node, ast.For):
                yield from self._functions_called_by_iterator(node.iter)
            # the check of a comprehension only looks at its targets
            elif isinstance(node, EAGER_COMPREHENSION_NODES) and not any(
                isinstance(child, ast.NamedExpr) for child in ast.walk(node)
            ):
                yield from self._functions_called_by_iterator(node.generators[0].iter)
            pending.extend(ast.iter_child_nodes(node))

    def _functions_called_by_iterator(self, node: ast.expr) -> Iterator[ast.Lambda]:
        """Lambdas that are called while `node` is read, but not later.

        The groups of ``groupby()`` still call the key function when they are
        read, and a generator that a lambda returns still uses its variables.
        """
        if not isinstance(node, ast.Call):
            return
        arguments: list[ast.expr] = []
        if self._call_from_module(node.func, "builtins", {"iter"}, unbound=True):
            arguments = node.args[:1]
        elif self._call_from_module(
            node.func, "itertools", B023_ITERTOOLS_FUNCTIONS - {"groupby"}
        ):
            arguments = [*node.args, *(keyword.value for keyword in node.keywords)]
        for argument in arguments:
            if isinstance(argument, ast.Lambda) and not _has_generator(argument):
                yield argument

    def _immediately_called_functions(
        self,
        loop_node: (
            ast.For
            | ast.AsyncFor
            | ast.While
            | ast.GeneratorExp
            | ast.SetComp
            | ast.ListComp
            | ast.DictComp
        ),
    ) -> set[ast.FunctionDef | ast.Lambda]:
        """Functions defined in the loop that cannot outlive an iteration.

        A function defined in a loop is only subject to the late-binding gotcha
        B023 warns about if a reference to it survives the iteration it was
        created in. So a function is reported here -- and thus exempted -- only when
        every reference to its name, anywhere in the enclosing scope, is a direct
        call that runs in the same iteration as the definition, passes it to a call
        that is known to be done with it on return, like ``sorted(key=...)``, or is
        in a `return`, which ends the loop. Being appended to a list, passed to any
        other call, or called from another function all let the function escape, and
        keep the warning.
        """
        body = getattr(loop_node, "body", None)
        if not isinstance(body, list):
            return set()

        # Only a plain `def` runs to completion when it is called. Calling an
        # `async def` builds a coroutine and calling a generator function builds
        # a generator: both defer the body, so the free variables are read after
        # the loop has moved on. A decorator may stash the original as well.
        # `name = lambda: ...` is the same as a `def`, unless its result is lazy.
        candidates: dict[
            str, list[tuple[ast.FunctionDef | ast.Lambda, list[ast.stmt]]]
        ] = {}
        for block in _blocks_in_scope(body):
            for statement in _statements_through_with(block):
                if (
                    isinstance(statement, ast.FunctionDef)
                    and not statement.decorator_list
                    and not _defines_a_generator(statement)
                ):
                    candidates.setdefault(statement.name, []).append((statement, block))
                    continue
                name, function = _assigned_lambda(statement)
                # the result can also be lazy inside another value, as in
                # `lambda: {"scaled": map(...)}`
                if (
                    function
                    and not _has_generator(function)
                    and not any(
                        any(self._names_looked_up_later(child))
                        for child in (function.body, *ast.walk(function.body))
                        if child is function.body or isinstance(child, ast.Call)
                    )
                ):
                    candidates.setdefault(name, []).append((function, block))
        if not candidates:
            return set()

        parents, names_used, called_names = self._scope_reference_index(loop_node)

        safe: set[ast.FunctionDef | ast.Lambda] = set()
        for name, found in candidates.items():
            # matching a reference by its identifier alone is only sound while
            # nothing but these definitions binds the name in this scope
            definitions = [definition for definition, _ in found]
            if _is_rebound(name, names_used, parents, definitions):
                continue
            # A call outside the block of the definition can run in an iteration
            # that skips it or, in the `else` suite of the loop, once the loop is
            # over, so it doesn't keep the function inside its iteration.
            in_blocks = [
                {id(node) for statement in block for node in ast.walk(statement)}
                for _, block in found
            ]
            # a recursive call only runs during another call
            references = [
                reference
                for reference in names_used.get(name, ())
                if isinstance(reference.ctx, ast.Load)
                and not self._is_recursive_call(
                    reference, definitions, parents, called_names
                )
            ]
            # a definition nothing refers to still leaves its name bound after
            # the loop, so it can be called later with the last iteration's
            # values -- exactly the bug, so it stays reported
            if references and all(
                any(
                    self._is_used_within_the_iteration(
                        reference,
                        definition,
                        definitions,
                        loop_node,
                        parents,
                        called_names,
                        in_block,
                    )
                    for definition, in_block in zip(definitions, in_blocks, strict=True)
                )
                for reference in references
            ):
                safe.update(definitions)
        return safe

    def _scope_reference_index(
        self, loop_node: ast.AST
    ) -> tuple[dict[int, ast.AST], dict[str, list[ast.Name]], set[int]]:
        """Parent links, name uses and call targets for the scope of `loop_node`.

        Built once per scope and cached: walking the scope again for every loop
        it contains turns a linear traversal into a quadratic one on files with
        many sequential loops.
        """
        scope: ast.AST = loop_node
        for ancestor in reversed(self.node_stack):
            if isinstance(ancestor, (ast.Module, ast.ClassDef, *FUNCTION_NODES)):
                scope = ancestor
                break

        cached = self._b023_scopes.get(id(scope))
        if cached is not None:
            return cached

        parents: dict[int, ast.AST] = {}
        names_used: dict[str, list[ast.Name]] = {}
        called_names: set[int] = set()
        for parent in ast.walk(scope):
            if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name):
                called_names.add(id(parent.func))
            for child in ast.iter_child_nodes(parent):
                parents[id(child)] = parent
            if isinstance(parent, ast.Name):
                names_used.setdefault(parent.id, []).append(parent)

        index = (parents, names_used, called_names)
        self._b023_scopes[id(scope)] = index
        return index

    @staticmethod
    def _is_recursive_call(
        reference: ast.Name,
        definitions: list[ast.FunctionDef | ast.Lambda],
        parents: dict[int, ast.AST],
        called_names: set[int],
    ) -> bool:
        """Is this reference a call in the body of one of the definitions?"""
        child: ast.AST = reference
        node = parents.get(id(reference))
        while node is not None and not isinstance(
            node, (*FUNCTION_NODES, ast.GeneratorExp)
        ):
            child, node = node, parents.get(id(node))
        return (
            id(reference) in called_names
            and isinstance(node, ast.FunctionDef)
            and node in definitions
            # a default is evaluated when the function is defined
            and child in node.body
        )

    def _is_passed_to_a_caller(
        self,
        reference: ast.Name,
        definitions: list[ast.FunctionDef | ast.Lambda],
        parents: dict[int, ast.AST],
    ) -> bool:
        """Is this function passed to a call that is done with it on return?

        `map()`, `filter()` and `reduce()` also hand on what the function returns,
        so it can't be one that makes another function or a lazy iterator. That goes
        for all `definitions` of the name, as any of them may be the one passed.
        """
        call = parents[id(reference)]
        if isinstance(call, ast.keyword):
            keyword, call = call.arg, parents[id(call)]
            if not isinstance(call, ast.Call):  # a class keyword
                return False
            if keyword == "repl":
                return bool(self._call_from_module(call.func, "re", {"sub", "subn"}))
            return keyword == "key" and bool(
                self._call_from_module(
                    call.func, "builtins", B023_KEY_BUILTINS, unbound=True
                )
                or self._call_from_module(call.func, "heapq", B023_KEY_HEAPQ_FUNCTIONS)
                or (isinstance(call.func, ast.Attribute) and call.func.attr == "sort")
            )
        if not isinstance(call, ast.Call):
            return False
        position = call.args.index(reference)
        if self._call_from_module(call.func, "re", {"sub", "subn"}) or (
            self._call_from_module(call.func, "pytest", {"raises"})
        ):
            return position == 1
        if (
            isinstance(call.func, ast.Attribute)
            and call.func.attr in B023_UNITTEST_METHODS
        ):
            return position == B023_UNITTEST_METHODS[call.func.attr]
        if position != 0 or any(
            isinstance(node, (*FUNCTION_NODES, ast.GeneratorExp))
            or (isinstance(node, ast.Call) and any(self._names_looked_up_later(node)))
            for definition in definitions
            for statement in ast.iter_child_nodes(definition)
            for node in ast.walk(statement)
        ):
            return False
        if self._call_from_module(call.func, "functools", {"reduce"}):
            return True
        # list(map(function, values)) and ", ".join(map(function, values))
        consumer = parents[id(call)]
        return (
            bool(
                self._call_from_module(
                    call.func, "builtins", {"filter", "map"}, unbound=True
                )
            )
            and isinstance(consumer, ast.Call)
            and consumer.args[:1] == [call]
            and (
                bool(
                    self._call_from_module(
                        consumer.func,
                        "builtins",
                        B023_ITERATOR_CONSUMERS - {"next"},
                        unbound=True,
                    )
                )
                or (
                    isinstance(consumer.func, ast.Attribute)
                    and consumer.func.attr == "join"
                    and isinstance(consumer.func.value, ast.Constant)
                )
            )
        )

    def _is_used_within_the_iteration(
        self,
        reference: ast.Name,
        definition: ast.FunctionDef | ast.Lambda,
        definitions: list[ast.FunctionDef | ast.Lambda],
        loop_node: ast.AST,
        parents: dict[int, ast.AST],
        called_names: set[int],
        in_block: set[int],
    ) -> bool:
        """Is this a call that runs in the iteration that defined it, or its end?"""
        if id(reference) not in in_block:
            return False
        if not isinstance(reference.ctx, ast.Load):
            return False
        # a call placed above the `def` invokes the binding the previous
        # iteration left behind, which is the very bug B023 is about
        if (reference.lineno, reference.col_offset) < (
            definition.lineno,
            definition.col_offset,
        ):
            return False
        # a call reached through another deferred body happens whenever that
        # body is run, which may be long after the loop has finished
        is_called = id(reference) in called_names or self._is_passed_to_a_caller(
            reference, definitions, parents
        )
        is_returned = is_passed = False
        child: ast.AST = reference
        node = parents.get(id(reference))
        while node is not None and node is not loop_node:
            if isinstance(node, (*FUNCTION_NODES, ast.GeneratorExp)):
                return False
            if isinstance(node, ast.Return):
                # nothing rebinds the loop's variables after a `return`
                is_returned = True
            elif isinstance(node, ast.Call) and not is_returned:
                is_passed = True
            elif is_passed and (
                isinstance(node, (ast.With, ast.AsyncWith))
                or isinstance(node, (ast.Try, ast.TryStar))
                and node.handlers
                and child in node.body
            ):
                # the call can keep the function and raise, and the loop goes on
                # if the exception is caught, also by `with suppress(...)`
                is_returned = False
            child, node = node, parents.get(id(node))
        return is_called or is_returned

    def check_for_b024_and_b027(self, node: ast.ClassDef) -> None:  # noqa: C901
        """Check for inheritance from abstract classes in abc and lack of
        any methods decorated with abstract*"""

        def is_abc_class(value: ast.AST, name: str = "ABC") -> bool:
            # class foo(metaclass = [abc.]ABCMeta)
            if isinstance(value, ast.keyword):
                return value.arg == "metaclass" and is_abc_class(value.value, "ABCMeta")
            # class foo(ABC)
            # class foo(abc.ABC)
            # and the same through an import alias
            return (isinstance(value, ast.Name) and value.id == name) or (
                isinstance(value, ast.expr)
                and self._call_from_module(value, "abc", {name}) is not None
            )

        def is_abstract_decorator(expr: ast.expr) -> bool:
            return (
                (isinstance(expr, ast.Name) and expr.id[:8] == "abstract")
                or (isinstance(expr, ast.Attribute) and expr.attr[:8] == "abstract")
                or self._call_from_module(expr, "abc", ABC_ABSTRACT_DECORATORS)
                is not None
            )

        def is_abstract_value(expr: ast.expr | None) -> bool:
            # `abc.abstractproperty()`, `abstractmethod(function)`, or one of them
            # in a descriptor: `property(abstractmethod(function))` or
            # `functools.partialmethod(abstractmethod(function), argument)`
            if not isinstance(expr, ast.Call):
                return False
            if self._call_from_module(expr.func, "abc", ABC_ABSTRACT_DECORATORS):
                return True
            if self._call_from_module(expr.func, "functools", {"partialmethod"}):
                return bool(expr.args) and is_abstract_value(expr.args[0])
            if not self._call_from_module(
                expr.func, "builtins", B049_DESCRIPTORS, unbound=True
            ):
                return False
            arguments = [*expr.args, *(kw.value for kw in expr.keywords)]
            return any(map(is_abstract_value, arguments))

        def names_assigned_abstract(
            assignment: ast.Assign | ast.AnnAssign,
        ) -> Iterator[str]:
            if assignment.value is None:
                return
            targets = (
                assignment.targets
                if isinstance(assignment, ast.Assign)
                else [assignment.target]
            )
            for target in targets:
                for name in names_from_assignments(target):
                    values = _values_bound_to(name, target, assignment.value)
                    if any(map(is_abstract_value, values)):
                        yield name

        def is_overload(expr: ast.expr) -> bool:
            return (isinstance(expr, ast.Name) and expr.id == "overload") or (
                isinstance(expr, ast.Attribute) and expr.attr == "overload"
            )

        def empty_body(body: list[ast.stmt]) -> bool:
            def is_str_or_ellipsis(node: ast.expr) -> bool:
                return isinstance(node, ast.Constant) and (
                    node.value is Ellipsis or isinstance(node.value, str)
                )

            # Function body consist solely of `pass`, `...`, and/or (doc)string literals
            return all(
                isinstance(stmt, ast.Pass)
                or (isinstance(stmt, ast.Expr) and is_str_or_ellipsis(stmt.value))
                for stmt in body
            )

        # don't check multiple inheritance
        # https://github.com/PyCQA/flake8-bugbear/issues/277
        if len(node.bases) + len(node.keywords) > 1:
            return

        # only check abstract classes
        if not any(map(is_abc_class, (*node.bases, *node.keywords))):
            return

        has_method = False
        has_abstract_method = False
        abstract_names: set[str] = set()

        def is_accessor_of_abstract(expr: ast.expr) -> bool:
            # `@prop.setter` / `@prop.getter` / `@prop.deleter` on an abstract
            # property: the property is already abstract, the accessor can't
            # carry `@abstractmethod` itself without being required twice.
            return (
                isinstance(expr, ast.Attribute)
                and expr.attr in ("setter", "getter", "deleter")
                and isinstance(expr.value, ast.Name)
                and expr.value.id in abstract_names
            )

        for stmt in node.body:
            # https://github.com/PyCQA/flake8-bugbear/issues/293
            # Ignore abc's that declares a class attribute that must be set
            if isinstance(stmt, ast.AnnAssign) and stmt.value is None:
                has_abstract_method = True
                continue

            # only check function defs
            if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # but abstract methods can also be defined in an `if` or `try`,
                # or assigned as in `name = abc.abstractproperty()`
                for child in children_in_scope(stmt):
                    if isinstance(child, (ast.Assign, ast.AnnAssign)):
                        assigned_names = set(names_assigned_abstract(child))
                        has_abstract_method |= bool(assigned_names)
                        abstract_names |= assigned_names
                    elif isinstance(
                        child, (ast.FunctionDef, ast.AsyncFunctionDef)
                    ) and any(map(is_abstract_decorator, child.decorator_list)):
                        has_abstract_method = True
                        abstract_names.add(child.name)
                continue
            # `__subclasshook__` is how an ABC without abstract methods answers
            # isinstance() checks, and it must not be abstract itself
            if stmt.name != "__subclasshook__":
                has_method = True

            has_abstract_decorator = any(
                map(is_abstract_decorator, stmt.decorator_list)
            )

            has_abstract_method |= has_abstract_decorator
            if has_abstract_decorator:
                abstract_names.add(stmt.name)

            if (
                not has_abstract_decorator
                and empty_body(stmt.body)
                and not any(map(is_overload, stmt.decorator_list))
                and not any(map(is_accessor_of_abstract, stmt.decorator_list))
            ):
                self.add_error("B027", stmt, stmt.name)

        if has_method and not has_abstract_method:
            self.add_error("B024", node, node.name)

    def check_for_b026(self, call: ast.Call) -> None:
        if not call.keywords:
            return

        starreds = [arg for arg in call.args if isinstance(arg, ast.Starred)]
        if not starreds:
            return

        first_keyword = call.keywords[0].value
        for starred in starreds:
            if (starred.lineno, starred.col_offset) > (
                first_keyword.lineno,
                first_keyword.col_offset,
            ):
                self.add_error("B026", starred)

    def _is_b031_group_materialization(self, node: ast.AST, group_name: str) -> bool:
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)):
            targets = [node.target]
        else:
            return False

        if node.value is None:
            return False
        values = [
            value
            for target in targets
            for value in _values_bound_to(group_name, target, node.value)
        ]
        return bool(values) and not any(
            self._may_hold_b031_group(value, group_name) for value in values
        )

    def _may_hold_b031_group(self, value: ast.expr, group_name: str) -> bool:
        """Whether the result of ``value`` may be, contain or wrap the group.

        A new container doesn't, whatever it is built from, as in
        ``tuple(map(f, group))``, and neither does a part of one, as in
        ``list(group)[:5]``. Calls such as ``iter(group)`` or ``map(f, group)``
        may still wrap the original generator.
        """
        if isinstance(value, EAGER_COMPREHENSION_NODES):
            return False
        if isinstance(value, (ast.List, ast.Tuple, ast.Set, ast.Dict)):
            # `[*group]` is a copy, but `[group]` holds the original generator.
            return any(
                isinstance(child, ast.Name) and child.id == group_name
                for child in ast.iter_child_nodes(value)
            )
        if (
            isinstance(value, ast.Call)
            and isinstance(value.func, ast.Name)
            and value.func.id in {"list", "tuple", "set", "frozenset", "dict", "sorted"}
            # A parameter or module binding of that name need not build a container.
            and self._bare_name_is_from("builtins", value.func.id, module_level=True)
            and not self._is_locally_shadowed("builtins", value.func.id, value.func.id)
        ):
            return False
        # The result of these is one of the parts, or built from them.
        parts: list[ast.expr] | None = None
        if isinstance(value, ast.Subscript):
            parts = [value.value]
        elif isinstance(value, ast.BinOp):
            parts = [value.left, value.right]
        elif isinstance(value, ast.BoolOp):
            parts = value.values
        elif isinstance(value, ast.IfExp):
            parts = [value.body, value.orelse]
        if parts is not None:
            return any(self._may_hold_b031_group(part, group_name) for part in parts)
        return any(
            isinstance(child, ast.Name) and child.id == group_name
            for child in ast.walk(value)
        )

    def _check_b031_group_usages(
        self,
        nodes: Sequence[ast.AST],
        group_name: str,
        num_usages: int = 0,
        repeated: bool = False,
    ) -> int:
        for index, node in enumerate(nodes):
            if isinstance(node, ast.If):
                leaves = [_always_leaves(branch) for branch in (node.body, node.orelse)]
                if any(leaves) and not all(leaves):
                    # The rest only runs after the branch that doesn't leave, as if
                    # it were part of that branch.
                    rest = nodes[index + 1 :]
                    num_usages = self._check_b031_group_usage(
                        node.test, group_name, num_usages, repeated
                    )
                    leaving, staying = node.body, node.orelse
                    if leaves[1]:
                        leaving, staying = staying, leaving
                    left_usages = self._check_b031_group_usages(
                        leaving, group_name, num_usages, repeated
                    )
                    self._b031_left_usages = max(self._b031_left_usages, left_usages)
                    return self._check_b031_group_usages(
                        [*staying, *rest], group_name, num_usages, repeated
                    )
            num_usages = self._check_b031_group_usage(
                node, group_name, num_usages, repeated
            )
            if self._is_b031_group_materialization(node, group_name):
                # The RHS still consumes the generator. After the assignment,
                # a negative count marks a path where the name is reusable.
                return -1
        return num_usages

    def _check_b031_optional_usages(
        self,
        code: ast.AST | list[ast.stmt],
        group_name: str,
        num_usages: int,
        repeated: bool,
    ) -> int:
        """Check code that may not run to its end, such as the body of a nested loop.

        What follows it can also run after a path that left it early, for example
        with `break`, so the usages on those paths count too.
        """
        if num_usages < 0:
            return num_usages
        outer_left_usages, self._b031_left_usages = self._b031_left_usages, 0
        if isinstance(code, list):
            usages = self._check_b031_group_usages(
                code, group_name, num_usages, repeated
            )
        else:
            usages = self._check_b031_group_usage(
                code, group_name, num_usages, repeated
            )
        num_usages = max(num_usages, usages, self._b031_left_usages)
        if isinstance(code, list):
            # `break` and `continue` only leave the nested loop itself.
            self._b031_left_usages = outer_left_usages
        else:
            self._b031_left_usages = max(outer_left_usages, self._b031_left_usages)
        return num_usages

    def _check_b031_match_usages(
        self,
        node: ast.Match,
        group_name: str,
        num_usages: int,
        repeated: bool,
    ) -> int:
        num_usages = self._check_b031_group_usage(
            node.subject, group_name, num_usages, repeated
        )
        path_usages = []
        for case in node.cases:
            case_usages = num_usages
            if case.guard is not None:
                case_usages = self._check_b031_group_usage(
                    case.guard, group_name, num_usages, repeated
                )
                # If the guard is false, the next case is tried after it. If the
                # pattern doesn't match, the guard doesn't run.
                num_usages = max(num_usages, case_usages)
            path_usages.append(
                self._check_b031_group_usages(
                    case.body, group_name, case_usages, repeated
                )
            )
        # Only one case can execute, or none of them if no pattern matches.
        return max(num_usages, *path_usages)

    def _check_b031_group_usage(  # noqa: C901
        self,
        node: ast.AST,
        group_name: str,
        num_usages: int,
        repeated: bool,
    ) -> int:
        if num_usages < 0:
            return num_usages

        if isinstance(node, ast.Name):
            if node.id == group_name and isinstance(node.ctx, ast.Load):
                num_usages += 1
                if repeated or num_usages > 1:
                    self.add_error("B031", node, node.id)
            return num_usages

        if isinstance(node, (ast.If, ast.IfExp)):
            num_usages = self._check_b031_group_usage(
                node.test, group_name, num_usages, repeated
            )
            # Only one branch can execute, so keep the largest path count
            # instead of adding usages from mutually exclusive branches.
            return max(
                self._check_b031_group_usages(
                    branch if isinstance(branch, list) else [branch],
                    group_name,
                    num_usages,
                    repeated,
                )
                for branch in (node.body, node.orelse)
            )

        if isinstance(node, ast.Match):
            return self._check_b031_match_usages(node, group_name, num_usages, repeated)

        if isinstance(node, (ast.For, ast.AsyncFor)):
            num_usages = self._check_b031_group_usage(
                node.target, group_name, num_usages, repeated
            )
            num_usages = self._check_b031_group_usage(
                node.iter, group_name, num_usages, repeated
            )
            if any(n.id == group_name for n in _assignment_name_nodes(node.target)):
                # The nested loop rebinds the name, so references in its body
                # are to the new value, e.g. `for _, group in groupby(group)`.
                # A nested groupby() loop is checked on its own. If the loop
                # never runs, its else clause still sees the outer group.
                return self._check_b031_group_usages(
                    node.orelse, group_name, num_usages, repeated
                )
            # Any body reference may run once per nested loop iteration.
            # A nested loop may never run, so its assignments are not definite.
            num_usages = self._check_b031_optional_usages(
                node.body, group_name, num_usages, True
            )
            return self._check_b031_group_usages(
                node.orelse, group_name, num_usages, repeated
            )

        if isinstance(node, ast.While):
            num_usages = self._check_b031_group_usage(
                node.test, group_name, num_usages, repeated
            )
            # A while body can also consume the group on every iteration.
            num_usages = self._check_b031_optional_usages(
                node.body, group_name, num_usages, True
            )
            return self._check_b031_group_usages(
                node.orelse, group_name, num_usages, repeated
            )

        if isinstance(node, COMPREHENSION_NODES):
            return self._check_b031_nested_comprehension(
                node, group_name, num_usages, repeated
            )

        if isinstance(node, ast.NamedExpr):
            num_usages = self._check_b031_group_usage(
                node.value, group_name, num_usages, repeated
            )
            if self._is_b031_group_materialization(node, group_name):
                return -1
            return num_usages

        children: Iterable[ast.AST] = ast.iter_child_nodes(node)
        if (
            num_usages == 0
            and isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "next"
            and node.args
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == group_name
            and self._bare_name_is_from("builtins", "next", module_level=True)
            and not self._is_locally_shadowed("builtins", "next", "next")
        ):
            # `next()` takes a single item, so the rest of the group can still be
            # used once. After that use, `next()` finds nothing and is reported.
            children = node.args[1:]

        for child in children:
            if _always_evaluates(node, child):
                num_usages = self._check_b031_group_usage(
                    child, group_name, num_usages, repeated
                )
                continue
            # Other constructs may contain optional or deferred execution.
            # Keep usage counts, but do not assume their assignments ran.
            num_usages = self._check_b031_optional_usages(
                child, group_name, num_usages, repeated
            )
        return num_usages

    def _check_b031_nested_comprehension(
        self,
        node: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp,
        group_name: str,
        num_usages: int,
        repeated: bool,
    ) -> int:
        """Check a comprehension in code that can already use the group."""
        first = node.generators[0]
        num_usages = self._check_b031_group_usage(
            first.iter, group_name, num_usages, repeated
        )
        if any(
            name.id == group_name
            for generator in node.generators
            for name in _assignment_name_nodes(generator.target)
        ):
            # Apart from the first iterable, the name is the comprehension's own.
            return num_usages
        # It may have no items, so an assignment expression in it is not definite.
        return max(
            num_usages,
            self._check_b031_comprehension_usages(
                node, 0, group_name, num_usages, repeated or not _runs_once(first)
            ),
        )

    def _check_b031_comprehension_usages(
        self,
        node: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp,
        index: int,
        group_name: str,
        num_usages: int,
        repeated: bool,
    ) -> int:
        """Check what a comprehension runs for each item of `generators[index]`.

        The generators after it are nested loops, so anything after the first of
        those may use the group again for each of its items.
        """
        generators = node.generators[index:]
        for position, generator in enumerate(generators):
            if position > 0:
                runs_once = _runs_once(generator)
                rebinds_name = any(
                    name.id == group_name
                    for name in _assignment_name_nodes(generator.target)
                )
                num_usages = self._check_b031_group_usage(
                    generator.iter,
                    group_name,
                    num_usages,
                    # `for group in [list(group)]` replaces the group right away,
                    # so an outer loop finds the new value the next time.
                    repeated and not (rebinds_name and runs_once),
                )
                if rebinds_name:
                    return num_usages
                repeated = repeated or not runs_once
            for condition in generator.ifs:
                num_usages = self._check_b031_group_usage(
                    condition, group_name, num_usages, repeated
                )
        results = (
            (node.key, node.value) if isinstance(node, ast.DictComp) else (node.elt,)
        )
        for result in results:
            if result is not None:
                num_usages = self._check_b031_group_usage(
                    result, group_name, num_usages, repeated
                )
        return num_usages

    def _bare_name_is_from(
        self,
        source: str,
        name: str,
        module_level: bool = False,
        unbound: bool = True,
        local: str | None = None,
    ) -> bool:
        """Whether a bare ``local()`` in this module is ``<source>.<name>``.

        ``local`` is ``name`` unless given, as for ``from <source> import <name>
        as <local>``. With ``module_level``, only module-level statements can
        rebind it, so a method, class attribute or local variable of that name
        is ignored, and ``unbound`` is the result when nothing binds it. Another
        ``local`` needs that import, so it is never taken as unbound.
        """
        if local is None:
            local = name
        elif local != name:
            unbound = False
        key = (source, name, module_level, unbound, local)
        if key not in self._bare_names:
            module = self.contexts[0].node if self.contexts else None
            # No module to inspect: keep the historical report.
            if not isinstance(module, ast.Module):
                self._bare_names[key] = unbound
            elif module_level or local != name:
                self._bare_names[key] = _module_binding_is_from(
                    module, source, name, unbound=unbound, local=local
                )
            else:
                self._bare_names[key] = _module_name_is_from(module, source, name)
        return self._bare_names[key]

    def _imported_name(self, source: str, local: str) -> str:
        """The name that ``from <source> import <name> as <local>`` imports.

        ``<local> = <source>.<name>`` at module level counts too. ``local``
        itself if neither binds it.
        """
        if source not in self._from_import_aliases:
            module = self.contexts[0].node if self.contexts else None
            self._from_import_aliases[source] = (
                _module_from_import_aliases(module, source)
                if isinstance(module, ast.Module)
                else {}
            )
        return self._from_import_aliases[source].get(local, local)

    def _is_module_name(self, node: ast.expr, source: str) -> bool:
        """Whether ``node`` is ``<source>`` or a name it is imported as.

        ``it`` counts after ``import itertools as it``. ``<source>`` itself always
        counts, even without an import.
        """
        if not isinstance(node, ast.Name):
            return False
        if node.id == source:
            return True
        if source not in self._module_names:
            module = self.contexts[0].node if self.contexts else None
            self._module_names[source] = (
                _module_import_names(module, source)
                if isinstance(module, ast.Module)
                else set()
            )
        return node.id in self._module_names[source]

    def _active_scope_nodes(
        self,
        scope: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
        local: str,
        at: ast.AST | None,
    ) -> tuple[set[int] | None, ast.stmt | None]:
        """ids of the nodes from ``scope`` down to the call, and its statement.

        Both are ``None`` if nothing in ``scope`` binds ``local``, so that all calls
        share one scan.
        """
        if scope not in self._scope_binders:
            self._scope_binders[scope] = [
                node
                for stmt in scope.body
                for node in _scope_binding_nodes(stmt)
                if not isinstance(node, ast.expr)
                or (isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load))
            ]
        if not any(
            _node_binds_local(node, local) for node in self._scope_binders[scope]
        ):
            return None, None
        start = next(
            (i for i, node in enumerate(self.node_stack) if node is scope), None
        )
        if start is None:
            return None, None
        path = [*self.node_stack[start + 1 :], *([] if at is None else [at])]
        if not path or not any(stmt is path[0] for stmt in scope.body):
            return None, None
        statements = [node for node in path if isinstance(node, ast.stmt)]
        return {id(node) for node in path}, statements[-1]

    def _scope_header_shadows(self, scope: ast.AST, local: str) -> bool:
        if isinstance(
            scope, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
        ):
            return any(
                local in names_from_assignments(gen.target) for gen in scope.generators
            )
        if isinstance(scope, FUNCTION_NODES):
            return local in _function_arg_names(scope.args)
        return False

    def _is_locally_shadowed(
        self,
        source: str,
        name: str,
        local: str,
        shadowed: bool = False,
        at: ast.AST | None = None,
        skip_class_body: bool = False,
    ) -> bool:
        """Whether an enclosing scope rebinds ``local`` away from ``<source>.<name>``.

        ``shadowed`` is the state at module level, so a scope that imports it
        back from ``<source>``, as in ``from builtins import len``, clears it.
        ``skip_class_body`` is for a name in a generator expression, which doesn't
        see the names of the class body that it is in.
        """
        if len(self.contexts) <= 1:
            return shadowed
        module = self.contexts[0].node
        if isinstance(module, ast.Module):
            if source not in self._module_names:
                self._module_names[source] = _module_import_names(module, source)
            source_modules = self._module_names[source]
        else:
            source_modules = set()
        module_shadowed = shadowed
        last_idx = len(self.contexts) - 1
        for idx, context in enumerate(self.contexts[1:], start=1):
            scope = context.node
            if self._scope_header_shadows(scope, local):
                shadowed = True
            if not isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)) and not (
                idx == last_idx
                and isinstance(scope, ast.ClassDef)
                and not skip_class_body
            ):
                continue
            active_nodes: set[int] | None = None
            stop_stmt: ast.stmt | None = None
            if idx == last_idx:
                active_nodes, stop_stmt = self._active_scope_nodes(scope, local, at)
            key = (
                scope,
                stop_stmt,
                source,
                name,
                local,
                shadowed,
                module_shadowed,
            )
            if key not in self._body_shadows:
                self._body_shadows[key] = _body_shadow_state(
                    scope,
                    source,
                    name,
                    local,
                    source_modules,
                    shadowed,
                    module_shadowed=module_shadowed,
                    active_nodes=active_nodes,
                )
            shadowed = self._body_shadows[key]
        return shadowed

    def _is_b040_call_on_module_alias(self, func: ast.expr) -> bool:
        """Like ``tb.print_exc()`` after ``import traceback as tb``."""
        return (
            isinstance(func, ast.Attribute)
            and self._is_imported_module(func.value)
            and any(
                self._call_from_module(func, module, {name})
                for module, name in B040_HANDLED_EXCEPTION_CALLS
            )
        )

    def _call_from_module(
        self, func: ast.expr, source: str, names: set[str], *, unbound: bool = False
    ) -> str | None:
        """Name in ``names`` that ``func`` resolves to on ``source``, else ``None``.

        Matches ``<source>.<name>`` (including ``import <source> as ...``) and
        a bare ``<local>`` explicitly bound from ``<source>`` when neither a
        later module-level binding nor an enclosing scope replaces it.
        With ``unbound``, also accept the original name without an import.
        """
        if isinstance(func, ast.Attribute) and self._is_module_name(func.value, source):
            return func.attr if func.attr in names else None
        if isinstance(func, ast.Name):
            name = self._imported_name(source, func.id)
            if (
                name in names
                and self._bare_name_is_from(
                    source, name, module_level=True, unbound=unbound, local=func.id
                )
                and not self._is_locally_shadowed(source, name, func.id)
            ):
                return name
        return None

    def check_for_b031(
        self,
        node: ast.For | ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp,
    ) -> None:
        """Check that `itertools.groupby` isn't iterated over more than once.

        We emit a warning when the generator returned by `groupby()` is used
        more than once inside a loop body or when it's used in a nested loop.
        A comprehension counts as a loop, with its conditions and result as the body.
        """
        if isinstance(node, ast.For):
            group_name = self._b031_group_name(node.target, node.iter)
            if group_name is not None:
                self._b031_left_usages = 0
                self._check_b031_group_usages(node.body, group_name)
            return
        for index, generator in enumerate(node.generators):
            group_name = self._b031_group_name(generator.target, generator.iter)
            if group_name is not None:
                self._b031_left_usages = 0
                self._check_b031_comprehension_usages(node, index, group_name, 0, False)

    def _b031_group_name(self, target: ast.expr, node: ast.expr) -> str | None:
        """Name of the group in `for <key>, <group> in groupby(...)`, else ``None``.

        A bare ``groupby()`` counts only when that name is itertools or unbound,
        as does ``gb()`` after ``from itertools import groupby as gb``, unless
        an enclosing function or class rebinds it.
        """
        # for <index>, <target> in enumerate(<node>): ...
        if (
            isinstance(node, ast.Call)
            and self._call_from_module(
                node.func, "builtins", {"enumerate"}, unbound=True
            )
            and node.args
            and isinstance(target, (ast.Tuple, ast.List))
            and len(target.elts) == 2
        ):
            target = target.elts[1]
            node = node.args[0]
        if not isinstance(node, ast.Call):
            return None
        if (
            isinstance(node.func, ast.Name)
            and self._imported_name("itertools", node.func.id) == "groupby"
            and self._bare_name_is_from("itertools", "groupby", local=node.func.id)
            and not self._is_locally_shadowed("itertools", "groupby", node.func.id)
        ) or (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "groupby"
            and self._is_module_name(node.func.value, "itertools")
        ):
            # We have an invocation of groupby which is a simple unpacking
            if (
                isinstance(target, (ast.Tuple, ast.List))
                and len(target.elts) == 2
                and isinstance(target.elts[1], ast.Name)
            ):
                return target.elts[1].id
        # Ignore any `groupby()` invocation that isn't a 2-target unpacking
        return None

    def check_for_b048(self, node: ast.Call) -> None:
        # `str.find()`/`rfind()` return -1 when the substring is missing, which
        # is truthy, and 0 when it is found at the start, which is falsy. Testing
        # the result directly therefore inverts the intended logic, so require an
        # explicit comparison against the returned index instead.
        if not (
            isinstance(node.func, ast.Attribute)
            and node.func.attr in ("find", "rfind")
            and (node.args or node.keywords)
            and _fits_str_find(node)
            and self._is_used_as_boolean(node)
        ):
            return
        # BeautifulSoup accepts a compiled pattern as a tag filter.
        if node.args and self._is_compiled_regex(node.args[0]):
            return
        # A module's own `find()` doesn't return an index.
        if self._is_imported_module(node.func.value):
            return
        self.add_error("B048", node)

    def _is_imported_module(self, node: ast.expr) -> bool:
        """Whether ``node`` is a name that is only bound by one ``import`` here.

        ``from package import name`` doesn't count, as ``name`` can be a string.
        """
        module = self.contexts[0].node if self.contexts else None
        if not isinstance(node, ast.Name) or not isinstance(module, ast.Module):
            return False
        sources = {
            alias.name if alias.asname else alias.name.partition(".")[0]
            for statement in _import_statements(module)
            if isinstance(statement, ast.Import)
            for alias in statement.names
            if (alias.asname or alias.name.partition(".")[0]) == node.id
        }
        return (
            len(sources) == 1
            and not self._is_rebound(node.id, sources.pop())
            # `_is_rebound()` doesn't check lambdas and comprehensions.
            and not any(
                self._scope_header_shadows(context.node, node.id)
                for context in self.contexts
            )
        )

    def _b004_is_tested(self, node: ast.Call) -> bool:
        """Whether ``getattr(x, "__call__", ...)`` only asks if ``x`` is callable.

        It does when nothing but its truth is used, as in
        ``if getattr(x, "__call__", None):`` or ``bool(getattr(x, "__call__", None))``,
        and when it is compared with ``None`` or with its own default, as in
        ``getattr(x, "__call__", None) is not None``.

        Anywhere else the method itself is used, as in
        ``iscoroutinefunction(getattr(x, "__call__", x))`` or
        ``call = getattr(x, "__call__", None) or x``, which ``callable(x)``
        can't replace.
        """
        # A comprehension has a node stack of its own, so join them all.
        path = [parent for context in self.contexts for parent in context.stack]
        ancestors = path[-2::-1]
        # An operand of `and` or `or` and a branch of `a if b else c` can be
        # the result, so what counts is how that result is used.
        child: ast.AST = node
        for index, parent in enumerate(ancestors):
            if isinstance(parent, ast.BoolOp) or (
                isinstance(parent, ast.IfExp) and parent.test is not child
            ):
                child = parent
                continue
            return self._b004_tests(parent, child, node) or self._b004_truth_call(
                ancestors[index : index + 2], child
            )
        return False

    def _b004_truth_call(self, parents: list[ast.AST], value: ast.AST) -> bool:
        """Whether a builtin only tests the truth of `value`.

        `parents` has the parent of `value` and the parent of that one.
        ``bool(value)`` does, and so do ``any`` and ``all`` for an element of
        the list or of the comprehension that they get. ``any(value)`` iterates
        over the value and ``bool([value])`` tests the list.
        """
        names = {"bool"}
        call = parents[0]
        if isinstance(call, (ast.List, ast.Tuple, ast.Set)) or (
            isinstance(call, (ast.GeneratorExp, ast.ListComp, ast.SetComp))
            and call.elt is value
        ):
            names = {"any", "all"}
            value = call
            call = parents[-1]
        return (
            isinstance(call, ast.Call)
            and call.args == [value]
            and not call.keywords
            and self._b004_is_builtin(call, names)
        )

    def _b004_is_builtin(self, call: ast.Call, names: set[str]) -> bool:
        """Whether `call` calls one of the builtins `names`.

        The name is looked up in the scope of the call, which is outside of a
        comprehension that holds the value.
        """
        contexts = self.contexts
        index = max(
            position
            for position, context in enumerate(contexts)
            if any(parent is call for parent in context.stack)
        )
        # A default runs before its function has the parameters, so a parameter
        # with the name of the builtin doesn't hide it there.
        self.contexts = [
            context
            for context, inner in zip(
                contexts[: index + 1], [*contexts[1 : index + 1], None], strict=True
            )
            if not self._b004_runs_outside(context, inner)
        ]
        # A class reads its names in order, so the statement that the call is
        # a default or a decorator of stays the place where the class is read.
        last = self.contexts[-1]
        if isinstance(last.node, ast.ClassDef) and last is not contexts[index]:
            position = next(i for i, context in enumerate(contexts) if context is last)
            inner = contexts[position + 1].node
            if isinstance(inner, ast.stmt):
                self.contexts[-1] = Context(last.node, [*last.stack, inner])
        try:
            return (
                self._call_from_module(call.func, "builtins", names, unbound=True)
                is not None
            )
        finally:
            self.contexts = contexts

    @staticmethod
    def _b004_runs_outside(context: Context, inner: Context | None) -> bool:
        """Whether the visitor is in a part of `context` that runs around it.

        A default, a decorator, an annotation and a base class run in the scope
        that holds the function or the class, and so does the first iterable
        of a comprehension. `inner` is the next context on the way down.
        """
        scope = context.node
        path = [*context.stack[1:3], *([inner.node] if inner else [])]
        if not path:
            return False
        if isinstance(scope, COMPREHENSION_NODES):
            first = scope.generators[0]
            return path[0] is first and len(path) > 1 and path[1] is first.iter
        if isinstance(scope, ast.Lambda):
            return path[0] is not scope.body
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return all(path[0] is not statement for statement in scope.body)
        return False

    @staticmethod
    def _b004_tests(parent: ast.AST, child: ast.AST, node: ast.Call) -> bool:
        """Whether `parent` only tests `child`, which gives the value of `node`."""
        if isinstance(parent, ast.UnaryOp):
            return isinstance(parent.op, ast.Not)
        if isinstance(parent, (ast.If, ast.While, ast.Assert, ast.IfExp)):
            return parent.test is child
        if isinstance(parent, ast.match_case):
            return parent.guard is child
        if isinstance(parent, ast.comprehension):
            return child in parent.ifs
        if not isinstance(parent, ast.Compare) or child is not node:
            return False
        # A comparison with `None` or with the default of the call checks that
        # the method was found. One with another value, as in
        # `getattr(x, "__call__", None) is handler`, uses the method.
        default = ast.dump(node.args[2]) if len(node.args) > 2 else None
        operands = [parent.left, *parent.comparators]
        index = operands.index(node)
        links = []
        if index > 0:
            links.append((parent.ops[index - 1], operands[index - 1]))
        if index < len(parent.ops):
            links.append((parent.ops[index], operands[index + 1]))
        return all(
            isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq))
            and (
                (isinstance(other, ast.Constant) and other.value is None)
                or ast.dump(other) == default
            )
            for op, other in links
        )

    def _is_compiled_regex(self, node: ast.expr) -> bool:
        if not isinstance(node, ast.Call):
            return False
        func = node.func
        if not self._call_from_module(func, "re", {"compile"}):
            return False
        # The resolver checks shadowing for bare names, but not module aliases.
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            module = func.value.id
            return not any(
                isinstance(ctx.node, FUNCTION_NODES)
                and module in _function_arg_names(ctx.node.args)
                for ctx in self.contexts
            )
        return True

    def _is_used_as_boolean(self, node: ast.expr) -> bool:
        # node is the node currently being visited, so it sits on top of the
        # stack. Walk the ancestors, stepping through wrappers that keep
        # testing the value's truthiness (`not`/`and`/`or`, and a walrus
        # whose value is itself tested that way), and report if we reach a
        # place that uses it as a boolean. `not` and any non-final `and`/`or`
        # operand are themselves such a place: ``x = s.find(y) or -1`` and
        # ``x = not s.find(y)`` test the truthiness even outside an ``if``,
        # while ``x = y and s.find(z)`` just returns the index. Anything
        # else (comparison, arithmetic, plain assignment/return of the
        # index, ``bool(...)`` call, ...) uses the value as an index, not
        # as a boolean, so we stop without reporting.
        child: ast.AST = node
        for parent in reversed(self.node_stack[:-1]):
            if isinstance(parent, ast.BoolOp):
                # Every operand but the last is tested. The last one is the
                # result of the expression, so it is only tested if that is.
                if child is not parent.values[-1]:
                    return True
                child = parent
            elif isinstance(parent, ast.UnaryOp) and isinstance(parent.op, ast.Not):
                return True
            elif isinstance(parent, ast.NamedExpr):
                child = parent
            elif isinstance(parent, ast.IfExp):
                # Its condition is always tested. The selected branch supplies
                # a value whose use depends on the enclosing expression.
                if parent.test is child:
                    return True
                child = parent
            elif isinstance(parent, ast.match_case):
                return parent.guard is child
            elif isinstance(parent, (ast.If, ast.While, ast.Assert)):
                return parent.test is child
            elif isinstance(parent, ast.comprehension):
                return child in parent.ifs
            else:
                return False
        return False

    def _get_dict_comp_loop_and_named_expr_var_names(
        self, node: ast.DictComp
    ) -> Iterator[str]:
        finder = NamedExprFinder()
        if node.value is not None:
            finder.visit(node.value)
        for gen in node.generators:
            yield from names_from_assignments(gen.target)
            finder.visit(gen.ifs)

        yield from finder.names.keys()

    def check_for_b035(self, node: ast.DictComp) -> None:
        """Check that a static key isn't used in a dict comprehension.

        Emit a warning if a likely unchanging key is used - either a constant,
        or a variable that isn't coming from the generator expression.
        """
        # `{**d for d in ...}` has no key on Python 3.15+, only an unpacked
        # expression, so there is no static key to report.
        if node.value is None:
            return

        is_static, value = _literal_value(node.key)
        if is_static:
            self.add_error("B035", node.key, value)
        elif all(isinstance(part, B035_STATIC_NODES) for part in ast.walk(node.key)):
            own_names = set(self._get_dict_comp_loop_and_named_expr_var_names(node))
            key_names = {n.id for n in ast.walk(node.key) if isinstance(n, ast.Name)}
            if not key_names & own_names and not self._b035_key_may_change(node):
                self.add_error("B035", node.key, ast.unparse(node.key))

    def _b035_key_may_change(self, node: ast.DictComp) -> bool:
        """Whether running the comprehension can change an attribute or item that
        the key reads: it iterates over that object, like `reader` for the key
        `reader.line_num`, or the object is part of a call."""
        owners = {
            ast.unparse(part.value)
            for part in ast.walk(node.key)
            if isinstance(part, (ast.Attribute, ast.Subscript))
        }
        for part in ast.walk(node) if owners else ():
            if isinstance(part, ast.comprehension):
                used: Iterable[ast.AST] = [part.iter]
            elif isinstance(part, ast.Call):
                used = ast.walk(part)
            else:
                continue
            if any(isinstance(n, ast.expr) and ast.unparse(n) in owners for n in used):
                return True
        return False

    def _b040_use_current_exception(self) -> None:
        if not self.b040_caught_exceptions:
            return
        # A nested bare except leaves the outer name in scope, but a bare
        # raise or logger.exception() refers to the innermost exception.
        for context in reversed(self.contexts):
            for node in reversed(context.stack):
                if isinstance(node, ast.ExceptHandler):
                    if node.name is not None:
                        self._b040_use_exceptions({node.name})
                    return

    def _b040_use_exceptions(self, names: set[str]) -> None:
        self.b040_caught_exceptions = {
            name: exception
            for name, exception in self.b040_caught_exceptions.items()
            if name not in names
        }

    def check_for_b040_add_note(self, node: ast.Attribute) -> str | None:
        """Name of the caught exception that `node` adds a note to, if it does."""
        if (
            node.attr == "add_note"
            and isinstance(node.value, ast.Name)
            and node.value.id in self.b040_caught_exceptions
        ):
            self.b040_caught_exceptions[node.value.id].has_note = True
            return node.value.id
        return None

    def check_for_b040_usage(
        self, node: ast.expr | list[ast.expr] | list[ast.keyword] | None
    ) -> None:
        def superwalk(
            node: ast.AST | list[ast.AST] | list[ast.expr] | list[ast.keyword],
        ) -> Iterator[ast.AST]:
            if isinstance(node, list):
                for n in node:
                    yield from ast.walk(n)
            else:
                yield from ast.walk(node)

        if not self.b040_caught_exceptions or node is None:
            return

        self._b040_use_exceptions(
            {n.id for n in superwalk(node) if isinstance(n, ast.Name)}
        )

    def _get_assigned_names(
        self, loop_node: ast.For | ast.AsyncFor | ast.While
    ) -> Iterator[str]:
        # A while test runs on every iteration. A for iterable and a loop's
        # else suite run at most once.
        repeated: list[ast.AST] = list(loop_node.body)
        if isinstance(loop_node, ast.While):
            repeated.append(loop_node.test)
        else:
            yield from names_from_assignments(loop_node.target)
        loop_targets = (ast.For, ast.AsyncFor, ast.comprehension, ast.NamedExpr)
        for node in itertools.chain.from_iterable(map(children_in_scope, repeated)):
            if isinstance(node, ast.Assign):
                for child in node.targets:
                    yield from names_from_assignments(child)
            if isinstance(node, loop_targets + (ast.AnnAssign, ast.AugAssign)):
                yield from names_from_assignments(node.target)
            if isinstance(node, ast.withitem) and node.optional_vars:
                yield from names_from_assignments(node.optional_vars)
            if capture := _match_capture_name(node):
                yield capture

    def check_for_b904(self, node: ast.Raise) -> None:
        """Checks `raise` without `from` inside an `except` clause.

        In these cases, you should use explicit exception chaining from the
        earlier error, or suppress it with `raise ... from None`.  See
        https://docs.python.org/3/tutorial/errors.html#exception-chaining
        """
        handlers = [n for n in self.node_stack if isinstance(n, ast.ExceptHandler)]
        exc = node.exc
        if (
            isinstance(exc, ast.Call)
            and isinstance(exc.func, ast.Attribute)
            and exc.func.attr == "with_traceback"
            and isinstance(exc.func.value, ast.Name)
            and any(handler.name == exc.func.value.id for handler in handlers)
        ):
            # `err.with_traceback(tb)` returns the caught `err` itself
            return
        if (
            node.cause is None
            and exc is not None
            and not (
                isinstance(exc, ast.Name)
                and (
                    exc.id.islower()
                    or any(handler.name == exc.id for handler in handlers)
                )
            )
            and handlers
        ):
            self.add_error("B904", node, self.in_trystar)

    def walk_function_body(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> Iterator[tuple[ast.AST, ast.AST]]:
        def _loop(parent: ast.AST, node: ast.AST) -> Iterator[tuple[ast.AST, ast.AST]]:
            if isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)):
                return
            yield parent, node
            for child in ast.iter_child_nodes(node):
                yield from _loop(node, child)

        for child in node.body:
            yield from _loop(node, child)

    def _is_coroutine_decorator(self, decorator: ast.expr) -> bool:
        """Whether ``decorator`` makes a generator's return value reach its caller."""
        # The value a `types.coroutine` generator returns is the result of awaiting
        # it. It can't be an `async def`, which can't both yield and return a value.
        if self._call_from_module(decorator, "types", {"coroutine"}):
            return True
        for package, module, name in B901_COROUTINE_DECORATORS:
            # "inlineCallbacks", or "defer.inlineCallbacks" after
            # "import twisted.internet.defer as defer"
            if self._call_from_module(decorator, f"{package}.{module}", {name}):
                return True
            if isinstance(decorator, ast.Attribute) and decorator.attr == name:
                # "defer.inlineCallbacks" after "from twisted.internet import defer"
                if self._call_from_module(decorator.value, package, {module}):
                    return True
                # "twisted.internet.defer.inlineCallbacks"
                if _dotted_name(decorator.value) == f"{package}.{module}":
                    return True
        return False

    def check_for_b901(self, node: ast.FunctionDef) -> None:
        if node.name == "__await__":
            return

        if any(map(self._is_coroutine_decorator, node.decorator_list)):
            return

        # If the user explicitly wrote the 3-argument version of Generator as the
        # return annotation, they probably know what they were doing.
        returns = node.returns
        if isinstance(returns, ast.Constant) and isinstance(returns.value, str):
            try:
                returns = ast.parse(returns.value.strip(), mode="eval").body
            except (SyntaxError, ValueError):  # ValueError: null bytes on 3.11
                pass
        if (
            isinstance(returns, ast.Subscript)
            and isinstance(returns.slice, ast.Tuple)
            and len(returns.slice.elts) == 3
            and (
                is_name(returns.value, "Generator")
                # "collections.abc.Generator", or "abc.Generator" if imported so
                or (
                    isinstance(returns.value, ast.Attribute)
                    and returns.value.attr == "Generator"
                    and self._call_from_module(
                        returns.value.value, "collections", {"abc"}
                    )
                )
                or self._call_from_module(returns.value, "typing", {"Generator"})
                or self._call_from_module(
                    returns.value, "collections.abc", {"Generator"}
                )
            )
        ):
            return

        has_yield = False
        return_node = None

        for parent, x in self.walk_function_body(node):
            # Only consider yield when it is part of an Expr statement.
            if isinstance(parent, ast.Expr) and isinstance(
                x, (ast.Yield, ast.YieldFrom)
            ):
                has_yield = True

            # `return None` does the same as `return`, it returns no value.
            if (
                isinstance(x, ast.Return)
                and x.value is not None
                and not (isinstance(x.value, ast.Constant) and x.value.value is None)
            ):
                return_node = x

        if has_yield and return_node is not None:
            self.add_error("B901", return_node)

    # taken from pep8-naming
    @classmethod
    def find_decorator_name(cls, d: ast.expr) -> str | None:
        if isinstance(d, ast.Name):
            return d.id
        elif isinstance(d, ast.Attribute):
            return d.attr
        elif isinstance(d, ast.Call):
            return cls.find_decorator_name(d.func)
        return None

    def _b902_assigned_wrappers(self, cls: ast.ClassDef) -> dict[ast.AST, str]:
        """Functions of `cls` that its body wraps with ``name = wrapper(name)``.

        The value is the name of the wrapper, as for a decorator. This is how a
        class method was written before decorators, as in
        ``create = classmethod(create)``. Only an assignment in the class body
        itself counts, and only when the body does nothing else with the name
        that could keep the plain function, as ``alias = create`` does, or
        give the name another value.
        """
        wrappers: dict[ast.AST, str] = {}
        functions: dict[str, ast.AST] = {}
        for statement in cls.body:
            wrapping = _b902_wrapping(statement)
            taken = set(_b902_names_taken(statement, wrapping[:2] if wrapping else ()))
            if wrapping is not None and wrapping[0].id not in taken:
                function = functions.get(wrapping[0].id)
                wrapper = self.find_decorator_name(wrapping[2])
                if function is not None and function not in wrappers and wrapper:
                    wrappers[function] = wrapper
                else:
                    taken.add(wrapping[0].id)
            for name in taken:
                function = functions.pop(name, None)
                if function is not None:
                    wrappers.pop(function, None)
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions[statement.name] = statement
        return wrappers

    def _b902_is_metaclass(
        self, node: ast.ClassDef, seen: frozenset[str] = frozenset()
    ) -> bool:
        """Whether ``node`` inherits from a known metaclass.

        A base defined in this module is resolved through its own bases.
        """
        for base in node.bases:
            if isinstance(base, ast.Attribute):
                if base.attr in B902_METACLASS_BASES:
                    return True
            elif isinstance(base, ast.Name):
                if base.id in B902_METACLASS_BASES:
                    return True
                if base.id in seen:
                    continue
                local = self._module_class_defs().get(base.id)
                if (
                    local is not None
                    and not self._is_locally_shadowed("builtins", base.id, base.id)
                    and self._b902_is_metaclass(local, seen | {base.id})
                ):
                    return True
        return False

    def check_for_b902(  # noqa: C901 (too complex)
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> None:
        def is_classmethod(decorators: set[str]) -> bool:
            return (
                any(name in decorators for name in self.b902_classmethod_decorators)
                or "abstractclassmethod" in decorators
                or node.name in B902_IMPLICIT_CLASSMETHODS
            )

        if len(self.contexts) < 2 or not isinstance(
            self.contexts[-2].node, ast.ClassDef
        ):
            return

        cls = self.contexts[-2].node

        decorators: set[str] = {
            d
            for d in (self.find_decorator_name(dec) for dec in node.decorator_list)
            if d is not None
        }
        # `name = classmethod(name)` after the function works like the decorator.
        if id(cls) not in self._b902_wrappers:
            self._b902_wrappers[id(cls)] = self._b902_assigned_wrappers(cls)
        if node in self._b902_wrappers[id(cls)]:
            decorators.add(self._b902_wrappers[id(cls)][node])

        if "staticmethod" in decorators or "abstractstaticmethod" in decorators:
            # TODO: maybe warn if the first argument is surprisingly `self` or
            # `cls`?
            return

        if node.name == "_generate_next_value_":
            # `enum` calls this as a static method, with or without the decorator.
            return

        if self._b902_is_metaclass(cls):
            if is_classmethod(decorators):
                expected_first_args = B902_METACLS
                kind = "metaclass class"
            else:
                expected_first_args = B902_CLS
                kind = "metaclass instance"
        else:
            if is_classmethod(decorators):
                expected_first_args = B902_CLS
                kind = "class"
            else:
                expected_first_args = B902_SELF
                kind = "instance"

        if node.name == "__init_subclass__":
            expected_first_args = expected_first_args + ["subcls", "submetacls"]
        elif node.name == "__new__" and kind == "class":
            # A metaclass whose base is imported from another module isn't
            # recognized, yet its `__new__` often names the class `metacls`.
            expected_first_args = expected_first_args + ["metacls"]

        allowed_first_args = set(expected_first_args) | {
            "_" + arg for arg in expected_first_args
        }

        args = getattr(node.args, "posonlyargs", []) + node.args.args
        vararg = node.args.vararg
        kwarg = node.args.kwarg
        kwonlyargs = node.args.kwonlyargs

        if args:
            actual_first_arg = args[0].arg
            err_node = args[0]
        elif vararg:
            actual_first_arg = "*" + vararg.arg
            err_node = vararg
        elif kwarg:
            actual_first_arg = "**" + kwarg.arg
            err_node = kwarg
        elif kwonlyargs:
            actual_first_arg = "*, " + kwonlyargs[0].arg
            err_node = kwonlyargs[0]
        else:
            actual_first_arg = "(none)"
            err_node = node

        if actual_first_arg not in allowed_first_args:
            if id(cls) not in self._b902_helpers:
                self._b902_helpers[id(cls)] = _class_body_helpers(cls)
            if node in self._b902_helpers[id(cls)]:
                # A helper that only the class body calls, as in
                # `x = make_property("x")`, gets its arguments from that call.
                return
            if not actual_first_arg.startswith(("(", "*")):
                actual_first_arg = repr(actual_first_arg)
            self.add_error(
                "B902", err_node, actual_first_arg, kind, expected_first_args[0]
            )

    def check_for_b903(self, node: ast.ClassDef) -> None:
        # a namedtuple can't stand in for a subclass of something else, like an
        # exception or a dict, or for a class with a metaclass
        if node.keywords or any(
            not (isinstance(b, ast.Name) and b.id == "object") for b in node.bases
        ):
            return

        body = node.body
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            # Ignore the docstring
            body = body[1:]

        if (
            len(body) != 1
            or not isinstance(body[0], ast.FunctionDef)
            or body[0].name != "__init__"
        ):
            # only classes with *just* an __init__ method are interesting
            return

        init = body[0]
        positional = init.args.posonlyargs or init.args.args
        if not positional or any(
            self.find_decorator_name(d) in {"staticmethod", "classmethod"}
            for d in init.decorator_list
        ):
            return
        # a namedtuple can't take a variable number of arguments
        if init.args.vararg or init.args.kwarg:
            return
        # Only direct assignments to the new instance describe its stored fields.
        for stmt in init.body:
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                target = stmt.targets[0]
            elif isinstance(stmt, ast.AnnAssign):
                target = stmt.target
            else:
                return
            if not isinstance(target, ast.Attribute):
                return
            receiver = target.value
            if not isinstance(receiver, ast.Name) or receiver.id != positional[0].arg:
                return
            if not isinstance(stmt.value, ast.Name):
                return

        self.add_error("B903", node)

    def check_for_b018(self, node: ast.AST) -> None:
        if not isinstance(node, ast.Expr):
            return
        # directly in a `try` or `with` block, an expression may be there only to
        # see it raise
        in_raising_block = bool(self.node_stack) and isinstance(
            self.node_stack[-1], B018_RAISING_BLOCKS
        )
        if (
            (
                isinstance(node.value, B018_DISPLAYS)
                # `os.fork, os.waitpid` in a `try` checks that both exist, but
                # `f(),` is a call with a dangling comma, wherever it is
                and not (
                    in_raising_block
                    and _is_useless_operation(node.value)
                    and not _is_constant_display(node.value)
                    # `a == b, "message"` is likely missing its `assert`
                    and not any(
                        isinstance(child, ast.Compare) for child in ast.walk(node.value)
                    )
                )
            ) or (
                isinstance(node.value, ast.Constant)
                and (
                    isinstance(node.value.value, (int, float, complex, bytes, bool))
                    or node.value.value is None
                )
            )
            # a lambda that is neither assigned nor passed anywhere is never called
            or (isinstance(node.value, ast.Lambda) and not _lambda_defaults(node.value))
            or (
                (
                    (
                        (
                            isinstance(node.value, (ast.UnaryOp, ast.BinOp))
                            or _is_plain_boolean_operation(node.value)
                        )
                        and _is_useless_operation(node.value)
                    )
                    # a generator expression is lazy, so its body never runs, but
                    # its first iterable is evaluated right away: `(x for x in f())`
                    # still calls `f`
                    or (
                        isinstance(node.value, ast.GeneratorExp)
                        and _is_useless_operation(node.value.generators[0].iter)
                    )
                    # and so are the defaults of a lambda: `lambda x=f(): x`
                    or (
                        isinstance(node.value, ast.Lambda)
                        and all(
                            map(_is_useless_operation, _lambda_defaults(node.value))
                        )
                    )
                    # `map()`, `filter()` and the like are lazy too, so the
                    # function or loop they were meant for never runs. Only the
                    # builtins count: a module's own `def map()` or one imported
                    # from elsewhere may well run it
                    or (
                        isinstance(node.value, ast.Call)
                        and isinstance(node.value.func, ast.Name)
                        and (
                            node.value.func.id in B018_LAZY_FUNCTIONS
                            or node.value.func.id in FUNCTIONS_WITHOUT_SIDE_EFFECTS
                        )
                        # The builtin unless the nearest scope binding it says otherwise.
                        and self._b018_is_builtin(node.value.func.id, node)
                        # `any(f(x) for x in items)` calls `f` for the items
                        and not self._b018_runs_generator(node.value, node)
                    )
                )
                # directly in a `try` or `with` block, an operation or a call is
                # often run only to see it raise: `with pytest.raises(TypeError):
                # "1" + 1` or `len(1)`. The same goes for the first iterable of a
                # generator expression, which `iter()` is called on, the defaults
                # of a lambda, and the arguments of a lazy builtin, which it checks
                # right away: `(x for x in 1)`, `lambda x=1 / 0: x` or `zip(1)`
                and not in_raising_block
            )
        ):
            self.add_error("B018", node, node.value.__class__.__name__)

    def _b018_is_builtin(
        self, name: str, at: ast.AST, in_generator: bool = False
    ) -> bool:
        return not self._is_locally_shadowed(
            "builtins",
            name,
            name,
            shadowed=not self._bare_name_is_from("builtins", name, module_level=True),
            at=at,
            skip_class_body=in_generator,
        )

    def _b018_runs_generator(
        self, call: ast.Call, at: ast.AST, bound: frozenset[str] = frozenset()
    ) -> bool:
        """Whether a builtin goes through a generator expression that does something.

        `any(f(x) for x in items)` calls `f` for the items, which the generator
        expression alone never does. Its first iterable is left out: that one is
        evaluated before the builtin runs, like the argument of `len(f())`.
        `bound` has the names that the comprehensions around the call bind.
        """
        if not (
            isinstance(call.func, ast.Name)
            and call.func.id in B018_ITERATING_FUNCTIONS
            and len(call.args) == 1
            and isinstance(call.args[0], ast.GeneratorExp)
        ):
            return False
        generator = call.args[0]
        # the builtins raise for an asynchronous generator expression
        if any(comprehension.is_async for comprehension in generator.generators) or any(
            isinstance(node, ast.Await)
            or isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp))
            and any(comprehension.is_async for comprehension in node.generators)
            for part, _ in _comprehension_parts(generator, bound, prune=False)
            for node, _ in _evaluated_nodes(part, bound, prune=False)
        ):
            return False
        for part, names in _comprehension_parts(generator, bound):
            for node, local in _evaluated_nodes(part, names):
                if isinstance(node, ast.NamedExpr):
                    return True
                if isinstance(node, ast.Call) and (
                    # a builtin that B018 reports does nothing by being called
                    not isinstance(node.func, ast.Name)
                    or node.func.id in local
                    or node.func.id not in (
                        *B018_LAZY_FUNCTIONS,
                        *FUNCTIONS_WITHOUT_SIDE_EFFECTS,
                    )
                    or not self._b018_is_builtin(node.func.id, at, in_generator=True)
                    or self._b018_runs_generator(node, at, local)
                ):
                    return True
        return False

    def check_for_b021(
        self, node: ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
    ) -> None:
        if (
            node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.JoinedStr)
        ):
            self.add_error("B021", node.body[0].value)

    def _suppress_call(self, item: ast.withitem) -> ast.Call | None:
        """The ``contextlib.suppress(...)`` call that `item` enters, if any."""
        call = item.context_expr
        if isinstance(call, ast.Call) and self._call_from_module(
            call.func, "contextlib", {"suppress"}
        ):
            return call
        return None

    def check_for_b022(self, node: ast.With) -> None:
        for item in node.items:
            call = self._suppress_call(item)
            if call is not None and not call.args:
                self.add_error("B022", node)
                return

    def _is_assertRaises_like(self, node: ast.withitem) -> bool:
        if not isinstance(node.context_expr, ast.Call):
            return False
        func = node.context_expr.func
        if self._call_from_module(func, "pytest", B908_pytest_functions, unbound=True):
            return True
        return (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "self"
            and func.attr in B908_unittest_methods
        )

    def check_for_b908(self, node: ast.With) -> None:
        if len(node.body) < 2:
            return
        for node_item in node.items:
            if self._is_assertRaises_like(node_item):
                self.add_error("B908", node)
                return

    def check_for_b025(self, node: ast.Try | ast.TryStar) -> None:
        seen: list[str] = []
        for handler in node.handlers:
            # to avoid checking the same as B014, remove duplicates per except
            uniques: set[str] = set()
            for entry in _flatten_excepthandler(handler.type):
                name = _dotted_name(entry) if entry is not None else None
                if name is not None:
                    uniques.add(name)
            seen.extend(uniques)
        # sort to have a deterministic output
        duplicates = sorted({x for x in seen if seen.count(x) > 1})
        for duplicate in duplicates:
            self.add_error("B025", node, duplicate, self.in_trystar)

    def check_for_b047(self, node: ast.Try | ast.TryStar) -> None:
        # Only builtin exceptions are checked, since we can't know the class
        # hierarchy of anything else from the AST.
        caught: list[tuple[str, type]] = []
        for handler in node.handlers:
            if handler.type is None:
                # a bare `except:` catches the same as `except BaseException:`
                names = ["BaseException"]
            else:
                names = [
                    e.id
                    for e in _flatten_excepthandler(handler.type)
                    if isinstance(e, ast.Name)
                ]

            current = []
            for name in names:
                builtin_name = (
                    self._imported_name("builtins", name)
                    if handler.type is not None
                    else name
                )
                exc = getattr(builtins, builtin_name, None)
                if not (
                    isinstance(exc, type) and _typesafe_issubclass(exc, BaseException)
                ):
                    continue
                # The module's own class or import of the same name, as in
                # `from mylib import TimeoutError`, is not the builtin.
                if handler.type is not None and (
                    not self._bare_name_is_from(
                        "builtins", builtin_name, module_level=True, local=name
                    )
                    or self._is_locally_shadowed("builtins", builtin_name, name)
                ):
                    continue
                for caught_name, caught_exc in caught:
                    # the same name caught twice is reported by B025
                    if (
                        name != caught_name or handler.type is None
                    ) and _typesafe_issubclass(exc, caught_exc):
                        self.add_error(
                            "B047", handler, name, caught_name, self.in_trystar
                        )
                        break
                current.append((name, exc))
            caught.extend(current)

    def _is_infinite_iterator(self, node: ast.expr) -> bool:
        """Whether ``node`` is an infinite ``itertools`` call.

        A bare ``count()``, ``cycle()`` or ``repeat()`` counts only when that
        name is imported from itertools, possibly under another name.
        """
        if not isinstance(node, ast.Call):
            return False
        name = self._call_from_module(
            node.func, "itertools", {"count", "cycle", "repeat"}
        )
        if name is None:
            return False
        if name in {"cycle", "count"}:
            return True
        elif name == "repeat":
            if (
                len(node.args) == 1
                and not isinstance(node.args[0], ast.Starred)
                and not node.keywords
            ):
                # itertools.repeat(iterable), an unpacked argument may include times
                return True
            if (
                not node.args
                and len(node.keywords) == 1
                and node.keywords[0].arg == "object"
            ):
                # itertools.repeat(object=value)
                return True
            if (
                len(node.args) == 2
                and isinstance(node.args[1], ast.Constant)
                and node.args[1].value is None
            ):
                # itertools.repeat(iterable, None)
                return True
            for kw in node.keywords:
                # itertools.repeat(iterable, times=None)
                if (
                    kw.arg == "times"
                    and isinstance(kw.value, ast.Constant)
                    and kw.value.value is None
                ):
                    return True

        return False

    def check_for_b905(self, node: ast.Call) -> None:
        if not (
            isinstance(node.func, ast.Name)
            and self._call_from_module(node.func, "builtins", {"zip"}, unbound=True)
        ):
            return
        # Fewer than two iterables have no lengths to compare. An unpacked
        # argument can stand for any number of them.
        if len(node.args) < 2 and not any(
            isinstance(arg, ast.Starred) for arg in node.args
        ):
            return
        for arg in node.args:
            if self._is_infinite_iterator(arg):
                return
        if not _has_explicit_strict(node):
            self.add_error("B905", node)

    def check_for_b912(self, node: ast.Call) -> None:
        # `map(strict=...)` was added in Python 3.14; emitting on older
        # interpreters would flag valid code.
        if sys.version_info < (3, 14):
            return
        if not (
            isinstance(node.func, ast.Name)
            and self._call_from_module(node.func, "builtins", {"map"}, unbound=True)
        ):
            return
        # Expand literal unpacking to avoid reporting a known single iterable.
        # Other unpacked arguments can stand for multiple iterables, as in zip().
        args = [
            item
            for arg in node.args
            for item in (
                arg.value.elts
                if isinstance(arg, ast.Starred)
                and isinstance(arg.value, (ast.List, ast.Tuple))
                else [arg]
            )
        ]
        if len(args) <= 2 and not any(isinstance(arg, ast.Starred) for arg in args):
            return
        if any(map(self._is_infinite_iterator, args[1:])):
            return
        if not _has_explicit_strict(node):
            self.add_error("B912", node)

    def check_for_b917(self, node: ast.Call) -> None:
        # `re.match` implicitly anchors the pattern at the start of the string,
        # which often surprises people who meant `re.search`'s behaviour.
        # Opinionated and off by default: select B917 to enable it.
        if self._call_from_module(node.func, "re", {"match"}):
            self.add_error("B917", node)

    def check_for_b913(self, node: ast.For) -> None:
        if not (
            isinstance(node.target, (ast.Tuple, ast.List))
            and isinstance(node.iter, ast.Call)
            and isinstance(node.iter.func, ast.Name)
            and self._call_from_module(
                node.iter.func, "builtins", {"zip"}, unbound=True
            )
        ):
            return

        targets = node.target.elts
        arguments = node.iter.args
        if (
            len(targets) != len(arguments)
            or any(isinstance(target, ast.Starred) for target in targets)
            or any(isinstance(argument, ast.Starred) for argument in arguments)
            or node.iter.keywords
        ):
            return

        if any(not isinstance(target, ast.Name) for target in targets):
            return

        underscore_indexes = [
            index
            for index, target in enumerate(targets)
            if isinstance(target, ast.Name) and target.id == "_"
        ]
        if not underscore_indexes or len(underscore_indexes) == len(targets):
            return

        # A single direct target has an unambiguous argument mapping wherever it
        # appears.  For repeated ``_`` targets, retain the conservative original
        # rule and only report a contiguous trailing group.
        if len(underscore_indexes) > 1 and underscore_indexes != list(
            range(underscore_indexes[0], len(targets))
        ):
            return

        if len(underscore_indexes) == 1:
            body_names = B913UsageFinder()
            body_names.visit(node.body + node.orelse)
            if "_" in body_names.names:
                return

        first_discarded = targets[underscore_indexes[0]]
        self.add_error("B913", first_discarded)

    def check_for_b906(self, node: ast.FunctionDef) -> None:
        if not node.name.startswith("visit_"):
            return

        if self._b906_in_libcst_visitor():
            return

        # extract what's visited
        class_name = node.name[len("visit_") :]

        # silence any DeprecationWarnings
        # that might come from accessing a deprecated AST node
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=DeprecationWarning)
            class_type = getattr(ast, class_name, None)

        if (
            # not a valid ast subclass
            class_type is None
            # doesn't have a non-empty '_fields' attribute - which is what's
            # iterated over in ast.NodeVisitor.generic_visit
            or not getattr(class_type, "_fields", None)
            # or can't contain any ast subnodes that could be visited
            # See https://docs.python.org/3/library/ast.html#abstract-grammar
            or class_type.__name__ in (
                "alias",
                "Constant",
                "Global",
                "MatchSingleton",
                "MatchStar",
                "Nonlocal",
                "TypeIgnore",
                # These ast nodes are deprecated, but some codebases may still use them
                # for backwards-compatibility with Python 3.7
                "Bytes",
                "Num",
                "Str",
            )
        ):
            return

        for n in itertools.chain.from_iterable(ast.walk(nn) for nn in node.body):
            if isinstance(n, ast.Call) and (
                (isinstance(n.func, ast.Attribute) and "visit" in n.func.attr)
                or (isinstance(n.func, ast.Name) and "visit" in n.func.id)
                # passed on to be called there: `map(self.visit, node.args)`
                or any(
                    _is_visit_function(arg)
                    for arg in (*n.args, *(kw.value for kw in n.keywords))
                )
            ):
                break
        else:
            self.add_error("B906", node)

    def _b906_libcst_bindings_for(
        self, class_node: ast.ClassDef
    ) -> dict[str, str | None]:
        """Libcst bindings visible where ``class_node`` is defined.

        The class's bases are evaluated in the enclosing scope, so resolve
        them sequentially: module bindings up to the outermost enclosing
        class, then each enclosing class body up to the next class. The
        class's own body is not consulted -- it is not in scope for its
        bases. Classes inside functions/lambdas/comprehensions are left
        unresolved (still checked): their bases see function locals, which
        we do not model, so a local ``libcst = other`` must not be credited
        as the import (the shadowing issue raised on #590).
        """
        empty: dict[str, str | None] = {}
        if len(self.contexts) < 2 or not isinstance(self.contexts[0].node, ast.Module):
            return empty
        if not all(
            isinstance(context.node, (ast.Module, ast.ClassDef))
            for context in self.contexts[:-2]
        ):
            return empty
        module = self.contexts[0].node
        # Enclosing classes only: ``contexts[-2]`` is the class itself and
        # ``contexts[-1]`` is the method, neither is an enclosing scope for
        # the class's bases (its own body is not in scope for them).
        enclosing = [
            cast(ast.ClassDef, context.node) for context in self.contexts[1:-2]
        ]
        if self._b906_module_libcst is None:
            cache: dict[int, dict[str, str | None]] = {}

            def module_bindings(cutoff: ast.AST) -> dict[str, str | None]:
                key = id(cutoff)
                if key not in cache:
                    cache[key] = _b906_scope_bindings(module.body, cutoff, {})
                return cache[key]

            self._b906_module_libcst = module_bindings
        bindings = self._b906_module_libcst(enclosing[0] if enclosing else class_node)
        for index, outer in enumerate(enclosing):
            cutoff = enclosing[index + 1] if index + 1 < len(enclosing) else class_node
            bindings = _b906_scope_bindings(outer.body, cutoff, bindings)
        return bindings

    def _b906_in_libcst_visitor(self) -> bool:
        """Whether the function is a method of a class that directly inherits from
        libcst (e.g. ``libcst.CSTVisitor``). libcst visitors have no
        ``generic_visit`` and visit children automatically, so B906 does not apply.

        The base names must resolve to a libcst import in the scope where
        the class is defined; a name shadowed or rebound there (the Copilot
        review on #590) does not count.
        """
        if len(self.contexts) < 2 or not isinstance(
            self.contexts[-2].node, ast.ClassDef
        ):
            return False
        class_node = self.contexts[-2].node
        bindings = self._b906_libcst_bindings_for(class_node)
        if not bindings:
            return False
        for base in class_node.bases:
            root = base
            while isinstance(root, ast.Attribute):
                root = root.value
            if not isinstance(root, ast.Name):
                continue
            if root is base and bindings.get(root.id) == "name":
                return True
            if root is not base and bindings.get(root.id) == "module":
                return True
        return False

    def check_for_b907(self, node: ast.JoinedStr) -> None:  # noqa: C901
        quote_marks = "'\""
        current_mark = None
        variable = None
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                if not value.value:
                    continue

                # check for quote mark after pre-marked variable
                if (
                    current_mark is not None
                    and variable is not None
                    and value.value[0] == current_mark
                ):
                    self.add_error("B907", variable, ast.unparse(variable.value))
                    current_mark = variable = None
                    # don't continue with length>1, so we can detect a new pre-mark
                    # in the same string as a post-mark, e.g. `"{foo}" "{bar}"`
                    if len(value.value) == 1:
                        continue

                # detect pre-mark
                if value.value[-1] in quote_marks:
                    current_mark = value.value[-1]
                    variable = None
                    continue

            # detect variable, if there's a pre-mark
            if (
                current_mark is not None
                and variable is None
                and isinstance(value, ast.FormattedValue)
                and value.conversion != ord("r")
            ):
                # check if the format spec shows that this is numeric
                # or otherwise hard/impossible to convert to `!r`
                if (
                    isinstance(value.format_spec, ast.JoinedStr)
                    and value.format_spec.values  # empty format spec is fine
                ):
                    if (
                        # if there's variables in the format_spec, skip
                        len(value.format_spec.values) > 1
                        or not isinstance(value.format_spec.values[0], ast.Constant)
                        or not isinstance(value.format_spec.values[0].value, str)
                    ):
                        current_mark = variable = None
                        continue
                    format_specifier = value.format_spec.values[0].value

                    # if second character is an align, first character is a fill
                    # char - strip it
                    if len(format_specifier) > 1 and format_specifier[1] in "<>=^":
                        format_specifier = format_specifier[1:]

                    # strip out precision digits, so the only remaining ones are
                    # width digits, which will misplace the quotes
                    format_specifier = re.sub(r"\.\d*", "", format_specifier)

                    # skip if any invalid characters in format spec
                    invalid_characters = "".join((
                        "=",  # align character only valid for numerics
                        "+- ",  # sign
                        "0123456789",  # width digits
                        "z",  # coerce negative zero floating point to positive
                        "#",  # alternate form
                        "_,",  # thousands grouping
                        "bcdeEfFgGnoxX%",  # various number specifiers
                    ))
                    if set(format_specifier).intersection(invalid_characters):
                        current_mark = variable = None
                        continue

                # otherwise save value as variable
                variable = value
                continue

            # if no pre-mark or variable detected, reset state
            current_mark = variable = None

    def check_for_b028(self, node: ast.Call) -> None:
        if (
            self._call_from_module(node.func, "warnings", {"warn"}) == "warn"
            and not any(kw.arg == "stacklevel" for kw in node.keywords)
            and all(
                kw.arg != "skip_file_prefixes"
                or (isinstance(kw.value, ast.Tuple) and not kw.value.elts)
                for kw in node.keywords
            )
            and len(node.args) < 3
            and not any(isinstance(a, ast.Starred) for a in node.args)
            and not any(kw.arg is None for kw in node.keywords)
        ):
            self.add_error("B028", node)

    def check_for_b032(self, node: ast.AnnAssign) -> None:
        if node.value is not None:
            return
        if isinstance(node.target, ast.Subscript) or (
            isinstance(node.target, ast.Attribute)
            and not is_name(node.target.value, "self")
        ):
            self.add_error("B032", node)

    def check_for_b033(self, node: ast.Set) -> None:
        seen = set()
        for elt in node.elts:
            is_static, value = _literal_value(elt)
            if not is_static:
                continue
            if value in seen:
                # quote a signed number as written: `-1j`, not `(-0-1j)`
                shown = (
                    repr(elt.value)
                    if isinstance(elt, ast.Constant)
                    else ast.unparse(elt)
                )
                self.add_error("B033", elt, shown)
            else:
                seen.add(value)

    def _is_in_annotation(self, node: ast.expr) -> bool:
        """Whether `node` is in a type expression, where ``|`` makes a union."""
        if self._b050_annotation_nodes is None:
            roots: list[ast.expr] = []
            for parent in ast.walk(self.contexts[0].node):
                for annotation in (
                    getattr(parent, "annotation", None),
                    getattr(parent, "returns", None),
                ):
                    if annotation is not None:
                        roots.append(annotation)
                # PEP 695 bounds and defaults are type expressions too:
                # ``def f[T: int | int](): ...``.
                for type_param in getattr(parent, "type_params", []):
                    bound = getattr(type_param, "bound", None)
                    if isinstance(bound, ast.expr):
                        roots.append(bound)
                    default = getattr(type_param, "default_value", None)
                    if isinstance(default, ast.expr):
                        roots.append(default)
                # ``type X = int | int`` (3.12+) and ``X: TypeAlias = int | int``
                # are type expressions too, even though the union is the value.
                value = getattr(parent, "value", None)
                if isinstance(value, ast.expr) and (
                    type(parent).__name__ == "TypeAlias"
                    or (
                        isinstance(parent, ast.AnnAssign)
                        and (
                            (
                                isinstance(parent.annotation, ast.Name)
                                and parent.annotation.id == "TypeAlias"
                            )
                            or (
                                isinstance(parent.annotation, ast.Attribute)
                                and parent.annotation.attr == "TypeAlias"
                            )
                        )
                    )
                ):
                    roots.append(value)
            self._b050_annotation_nodes = {
                id(child) for root in roots for child in ast.walk(root)
            }
        return id(node) in self._b050_annotation_nodes

    def _is_b050_union(self, node: ast.expr) -> bool:
        if not isinstance(node, ast.Subscript):
            return False
        # Cheap pre-check: only ``Union[...]`` / ``typing.Union[...]`` (or an
        # import alias of them) can match, so most subscripts skip resolving.
        if isinstance(node.value, ast.Attribute) and node.value.attr != "Union":
            return False
        return any(
            self._call_from_module(node.value, module, {"Union"})
            for module in ("typing", "typing_extensions")
        )

    def _b050_members(self, node: ast.expr) -> list[ast.expr]:
        """Flatten a union into its members.

        ``X | Y`` chains and nested ``Union[...]`` are expanded, so a
        duplicate is found however the union is spelled. ``Optional[X]`` is
        deliberately not expanded into ``X | None``: overlapping with an
        ``Optional`` is left to other linters for now.
        """
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            self._b050_processed.add(id(node))
            return self._b050_members(node.left) + self._b050_members(node.right)
        if self._is_b050_union(node):
            assert isinstance(node, ast.Subscript)
            self._b050_processed.add(id(node))
            elts = (
                node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
            )
            return [member for elt in elts for member in self._b050_members(elt)]
        return [node]

    def _b050_member_key(
        self, node: ast.expr, *, in_subscript: bool = False
    ) -> tuple[Any, ...] | None:
        """A hashable key for a union member, or ``None`` to skip it.

        Only pure, structurally comparable members are keyed: names,
        attributes, subscripts such as ``list[int]``, and constants such as
        ``None``. Calls are skipped, since repeating one may have side
        effects or return something different. String annotations are
        skipped too, except inside a subscript, where a string is metadata
        or a ``Literal`` value rather than a quoted annotation.
        """
        if isinstance(node, ast.Name):
            return ("name", node.id)
        if isinstance(node, ast.Attribute):
            base = self._b050_member_key(node.value, in_subscript=in_subscript)
            return ("attribute", base, node.attr) if base is not None else None
        if isinstance(node, ast.Subscript):
            value = self._b050_member_key(node.value, in_subscript=in_subscript)
            slice_key = self._b050_member_key(node.slice, in_subscript=True)
            if value is None or slice_key is None:
                return None
            return ("subscript", value, slice_key)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            # Keep a union in a type argument inside its enclosing generic.
            left = self._b050_member_key(node.left, in_subscript=in_subscript)
            right = self._b050_member_key(node.right, in_subscript=in_subscript)
            return None if left is None or right is None else ("union", left, right)
        if isinstance(node, (ast.Tuple, ast.List)):
            keys = tuple(
                self._b050_member_key(elt, in_subscript=in_subscript)
                for elt in node.elts
            )
            if any(key is None for key in keys):
                return None
            return (type(node).__name__, keys)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str) and not in_subscript:
                return None
            return ("constant", type(node.value).__name__, node.value)
        if (
            isinstance(node, ast.UnaryOp)
            and isinstance(node.op, (ast.USub, ast.UAdd))
            and isinstance(node.operand, ast.Constant)
            and isinstance(node.operand.value, (int, float, complex))
            and not isinstance(node.operand.value, bool)
        ):
            number = node.operand.value
            if isinstance(node.op, ast.USub):
                number = -number
            return ("constant", type(number).__name__, number)
        return None

    def check_for_b050(self, node: ast.expr) -> None:
        seen: set[tuple[Any, ...]] = set()
        for member in self._b050_members(node):
            key = self._b050_member_key(member)
            if key is None:
                continue
            if key in seen:
                self.add_error("B050", member, ast.unparse(member))
            else:
                seen.add(key)

    def check_for_b034(self, node: ast.Call) -> None:
        name = self._call_from_module(node.func, "re", {"sub", "subn", "split"})
        if name is None:
            return

        def check(num_args: int, param_name: str) -> None:
            if len(node.args) > num_args:
                arg = node.args[num_args]
                self.add_error("B034", arg, name, param_name)

        if name in ("sub", "subn"):
            check(3, "count")
        elif name == "split":
            check(2, "maxsplit")

    def _module_class_defs(self) -> dict[str, ast.ClassDef | None]:
        if self._module_classes is None:
            classes: dict[str, ast.ClassDef | None] = {}
            module = self.contexts[0].node if self.contexts else None
            if isinstance(module, ast.Module):
                for stmt in module.body:
                    if isinstance(stmt, ast.ClassDef):
                        # A walrus in the decorators or bases binds at
                        # module level before the class name itself does.
                        for name in _module_bound_names(stmt):
                            if name != stmt.name:
                                classes[name] = None
                        classes[stmt.name] = stmt if stmt.name not in classes else None
                    else:
                        for name in _module_bound_names(stmt):
                            if name in classes:
                                classes[name] = None
                            else:
                                classes.setdefault(name, None)
            self._module_classes = classes
        return self._module_classes

    def _b042_base_kind(
        self, base: ast.expr, seen: frozenset[str] = frozenset()
    ) -> bool | None:
        """Whether ``base`` is an exception class: True, False, or unknown.

        Builtin exceptions are recognised however they are spelled, as long
        as they are not shadowed, including the ones whose names do not end
        in ``Exception``/``Error``/``Warning``/``ExceptionGroup``, such as
        ``KeyboardInterrupt`` and ``SystemExit``. A base defined in this
        module is resolved through its own bases. Anything else falls back
        to the name heuristic, with known non-exception bases returning
        False.
        """
        if isinstance(base, ast.Subscript):
            # A parameterized generic base is not an exception class unless
            # the generic itself is one, as in `MyError[int]`.
            return self._b042_base_kind(base.value, seen) is True
        if self._call_from_module(
            base, "builtins", set(BUILTIN_EXCEPTION_NAMES), unbound=True
        ):
            return True
        if isinstance(base, ast.Name) and base.id not in seen:
            local = self._module_class_defs().get(base.id)
            if local is not None and not self._is_locally_shadowed(
                "builtins", base.id, base.id
            ):
                return self._b042_class_kind(local, seen | {base.id})
        name = _dotted_name(base)
        if name is None:
            return None
        leaf = name.rpartition(".")[2]
        if leaf.endswith(B042_EXCEPTION_SUFFIXES):
            return True
        if leaf in B042_NON_EXCEPTION_BASES:
            return False
        return None

    def _b042_class_kind(
        self, node: ast.ClassDef, seen: frozenset[str] = frozenset()
    ) -> bool | None:
        """Whether ``node`` is an exception class: True, False, or unknown."""
        kinds = [self._b042_base_kind(base, seen) for base in node.bases]
        if any(kind is True for kind in kinds):
            return True
        if all(kind is False for kind in kinds):
            # No bases at all, or only bases known not to be exceptions,
            # such as `object`, `Enum`, or a plain class from this module.
            return False
        # Unknown bases: keep the historical heuristic that a class named
        # like an exception, inheriting from something concrete, is one.
        if node.name.endswith(B042_EXCEPTION_SUFFIXES) and any(
            kind is not False for kind in kinds
        ):
            return True
        return None

    def _b042_adds_args(self, node: ast.ClassDef, fun: ast.FunctionDef) -> bool:
        """Whether `fun`, an `__init__` that only takes `self`, sets `self.args`.

        `BaseException.__reduce__` calls the class with them, which then raises
        a TypeError.
        """
        if not node.bases or len(fun.args.posonlyargs + fun.args.args) != 1:
            return False
        self_name = (fun.args.posonlyargs + fun.args.args)[0].arg
        if _assigns_attribute(fun, f"{self_name}.args"):
            return False
        for statement in fun.body:
            if not (
                isinstance(statement, ast.Expr)
                and isinstance(statement.value, ast.Call)
                and isinstance(statement.value.func, ast.Attribute)
                and statement.value.func.attr == "__init__"
            ):
                continue
            call = statement.value
            owner = statement.value.func.value
            if (
                isinstance(owner, ast.Call)
                and isinstance(owner.func, ast.Name)
                and owner.func.id == "super"
            ):
                # the first base's `__init__` comes first in the MRO
                base, args = node.bases[0], call.args
            elif (
                call.args
                and isinstance(call.args[0], ast.Name)
                and call.args[0].id == self_name
            ):
                # a base class's `__init__`, like `Exception.__init__(self, ...)`
                name = _dotted_name(owner)
                bases = [base for base in node.bases if _dotted_name(base) == name]
                if name is None or not bases:
                    continue
                base, args = bases[0], call.args[1:]
            else:
                continue
            if self._b042_base_kind(base) is True:
                # `*args` may be empty
                return any(
                    not isinstance(arg, ast.Starred) for arg in args
                ) and self._b042_keeps_args(base)
        return False

    def _b042_keeps_args(
        self, base: ast.expr, seen: frozenset[str] = frozenset()
    ) -> bool:
        """Whether what the `__init__` of an exception class gets ends up in `args`.

        It does for the builtin ones. A class from this module has to pass something
        on and not say itself how to pickle it. One from elsewhere may do either,
        like `HTTPException` of werkzeug and starlette, which leaves `args` empty.
        """
        if self._call_from_module(
            base, "builtins", set(BUILTIN_EXCEPTION_NAMES), unbound=True
        ):
            return True
        if (
            not isinstance(base, ast.Name)
            or base.id in seen
            or (local := self._module_class_defs().get(base.id)) is None
            or not local.bases
            or self._is_locally_shadowed("builtins", base.id, base.id)
        ):
            return False
        methods = {
            statement.name: statement
            for statement in local.body
            if isinstance(statement, ast.FunctionDef)
        }
        if (
            "__reduce__" in methods
            or "__reduce_ex__" in methods
            or not self._b042_keeps_args(local.bases[0], seen | {base.id})
        ):
            return False
        init = methods.get("__init__")
        if init is None:
            return True
        positional = init.args.posonlyargs + init.args.args
        if positional and _assigns_attribute(init, f"{positional[0].arg}.args"):
            return _sets_own_args(init)
        return any(
            # `super().__init__(message)` or `Exception.__init__(self, message)`
            isinstance(child, ast.Call)
            and isinstance(child.func, ast.Attribute)
            and child.func.attr == "__init__"
            and (
                bool(child.args)
                if isinstance(child.func.value, ast.Call)
                else len(child.args) > 1
                and _dotted_name(child.func.value) == _dotted_name(local.bases[0])
            )
            for child in ast.walk(init)
        )

    def check_for_b042(self, node: ast.ClassDef) -> None:  # noqa: C901 # too-complex
        if self._b042_class_kind(node) is not True:
            return

        # if the user defines __str__ + a pickle dunder they're probably in the clear.
        has_pickle_dunder = False
        has_str = False
        # A custom __reduce__ or __reduce_ex__ takes over pickling and copying, so
        # passing *some* message to super().__init__() is enough for __str__, and
        # keyword arguments are fine.
        has_reduce = False
        for fun in node.body:
            if isinstance(fun, ast.FunctionDef) and fun.name in (
                "__getnewargs_ex__",
                "__getnewargs__",
                "__getstate__",
                "__setstate__",
                "__reduce__",
                "__reduce_ex__",
            ):
                if has_str:
                    return
                has_pickle_dunder = True
                has_reduce = has_reduce or fun.name in ("__reduce__", "__reduce_ex__")
            elif isinstance(fun, ast.FunctionDef) and fun.name == "__str__":
                if has_pickle_dunder:
                    return
                has_str = True

        # iterate body nodes looking for __init__
        for fun in node.body:
            if not (isinstance(fun, ast.FunctionDef) and fun.name == "__init__"):
                continue
            if any(
                (isinstance(decorator, ast.Name) and decorator.id == "overload")
                or (
                    isinstance(decorator, ast.Attribute)
                    and decorator.attr == "overload"
                )
                for decorator in fun.decorator_list
            ):
                continue
            keyword_arg_count = len(fun.args.kwonlyargs) + bool(fun.args.kwarg)
            if keyword_arg_count and not has_reduce:
                # kwargs cannot be passed to super().__init__()
                self.add_error("B042", fun)
                return
            # -1 to exclude the `self` argument
            expected_arg_count = (
                len(fun.args.posonlyargs)
                + len(fun.args.args)
                - 1
                + (1 if fun.args.vararg else 0)
                + keyword_arg_count
            )
            if expected_arg_count == 0:
                # no arguments, don't need to call super().__init__(), but if it gets
                # any, `copy` and `pickle` pass them to this `__init__` as well
                if not has_reduce and self._b042_adds_args(node, fun):
                    self.add_error("B042", fun)
                return

            if _sets_own_args(fun):
                # `copy` and `pickle` get the arguments from `self.args`
                return

            # Look for super().__init__(), or a direct base class's __init__ called
            # explicitly, like `Exception.__init__(self, ...)`.
            # We only check top-level nodes instead of doing an `ast.walk`.
            # Small risk of false alarm if the user does something weird.
            positional = fun.args.posonlyargs + fun.args.args
            self_name = positional[0].arg if positional else None
            # Only a base that is an exception class sets `args`, so a
            # mixin's __init__ doesn't count even if it gets the same arguments.
            # A builtin exception may be written as `builtins.KeyboardInterrupt`,
            # but `other.KeyboardInterrupt` isn't the builtin one.
            base_names = {
                name
                for base in node.bases
                if (name := _dotted_name(base)) is not None
                and self._b042_base_kind(base) is True
            }
            for b in fun.body:
                if not (
                    isinstance(b, ast.Expr)
                    and isinstance(b.value, ast.Call)
                    and isinstance(b.value.func, ast.Attribute)
                    and b.value.func.attr == "__init__"
                ):
                    continue
                init_owner = b.value.func.value
                if (
                    isinstance(init_owner, ast.Call)
                    and isinstance(init_owner.func, ast.Name)
                    and init_owner.func.id == "super"
                ):
                    if has_reduce and b.value.args:
                        return
                    if len(b.value.args) != expected_arg_count:
                        self.add_error("B042", fun)
                    elif fun.args.vararg:
                        for arg in b.value.args:
                            if isinstance(arg, ast.Starred):
                                return
                        else:
                            # no Starred argument despite vararg
                            self.add_error("B042", fun)
                    return
                # A base class __init__ call that doesn't forward the arguments,
                # like a mixin's, may be followed by one that does.
                if (
                    _dotted_name(init_owner) in base_names
                    and b.value.args
                    and isinstance(b.value.args[0], ast.Name)
                    and b.value.args[0].id == self_name
                    and (
                        (has_reduce and len(b.value.args) > 1)
                        or (
                            not b.value.keywords
                            and _forwards_own_args(
                                fun, b.value.args[1:], fun.body[: fun.body.index(b)]
                            )
                        )
                    )
                ):
                    return
            else:
                # no super().__init__() or forwarding base class __init__() call found
                self.add_error("B042", fun)
                return
        # no `def __init__` found, which is fine

    def check_for_b045(self, node: ast.For | ast.AsyncFor) -> None:
        # The stack belongs to the current scope: nested functions, classes,
        # and comprehensions cannot overwrite an enclosing loop's binding.
        outer_names: set[str] = set()
        for ancestor, child in zip(self.node_stack, self.node_stack[1:], strict=False):
            if isinstance(ancestor, (ast.For, ast.AsyncFor)) and child in ancestor.body:
                outer_names.update(names_from_assignments(ancestor.target))
        for name in _assignment_name_nodes(node.target):
            if name.id in outer_names and not name.id.startswith("_"):
                self.add_error("B045", name, name.id)
                outer_names.remove(name.id)

    def check_for_b044(self, node: ast.Assert) -> None:
        test = node.test
        while isinstance(test, ast.NamedExpr):
            test = test.value
        if isinstance(test, ast.GeneratorExp):
            self.add_error("B044", node, "generator_expression", "`all()`")
        elif isinstance(test, ast.Lambda):
            self.add_error("B044", node, "lambda", "to call it")
        elif kind := _truthy_constant_kind(test):
            self.add_error("B044", node, kind, "the condition")
        elif sys.version_info >= (3, 14) and isinstance(test, ast.TemplateStr):
            # Even t"" creates a truthy Template object.
            self.add_error("B044", node, "t-string", "the condition")
        elif isinstance(test, ast.JoinedStr):
            if any(
                isinstance(part, ast.Constant) and part.value for part in test.values
            ):
                self.add_error("B044", node, "f-string", "the condition")
        elif isinstance(test, (ast.List, ast.Set)):
            # a starred element like `[*a]` could be empty
            if any(not isinstance(elt, ast.Starred) for elt in test.elts):
                kind = f"non-empty {type(test).__name__.lower()}"
                self.add_error("B044", node, kind, "the condition")
        elif isinstance(test, ast.Dict):
            # a `None` key is a `**a` unpacking, which could be empty
            if any(key is not None for key in test.keys):
                self.add_error("B044", node, "non-empty dict", "the condition")
        # non-empty tuples are already reported by pyflakes (F631)

    def _is_fromkeys_receiver(self, receiver: ast.expr) -> bool:
        if isinstance(receiver, (ast.Dict, ast.DictComp)):
            return True
        if isinstance(receiver, ast.Call):
            receiver = receiver.func
        if isinstance(receiver, ast.Subscript):
            receiver = receiver.value
        mappings = {"ChainMap", "OrderedDict", "defaultdict"}
        if isinstance(receiver, ast.Name) and (
            receiver.id == "dict" or receiver.id in mappings
        ):
            name = receiver.id
            source = "builtins" if name == "dict" else "collections"
            return not self._is_locally_shadowed(
                source,
                name,
                name,
                shadowed=not self._bare_name_is_from(source, name, module_level=True),
            )
        return (
            self._call_from_module(receiver, "builtins", {"dict"}) is not None
            or self._call_from_module(receiver, "collections", mappings) is not None
        )

    def check_for_b046(self, node: ast.Call) -> None:
        if not isinstance(node.func, ast.Attribute) or node.func.attr != "fromkeys":
            return
        if not self._is_fromkeys_receiver(node.func.value):
            return

        if len(node.args) == 2:
            value = node.args[1]
        elif len(node.args) == 1 or (
            not node.args and any(kw.arg == "iterable" for kw in node.keywords)
        ):
            # OrderedDict.fromkeys() accepts both iterable and value by keyword.
            kw_value = next(
                (kw.value for kw in node.keywords if kw.arg == "value"), None
            )
            if kw_value is None:
                return
            value = kw_value
        else:
            return

        if _contains_mutable_literal(value):
            self.add_error("B046", value)
            return
        if not isinstance(value, ast.Call):
            return

        func = value.func.value if isinstance(value.func, ast.Subscript) else value.func
        if self._call_from_module(
            func, "builtins", {"bytearray", "dict", "list", "set"}, unbound=True
        ) or self._call_from_module(
            func,
            "collections",
            {"ChainMap", "Counter", "OrderedDict", "defaultdict", "deque"},
            unbound=True,
        ):
            self.add_error("B046", value)

    def _b909_is_builtin(self, func: ast.Name) -> bool:
        name = func.id
        if len(self.contexts) == 1 and isinstance(
            module := self.contexts[0].node, ast.Module
        ):
            return _module_binding_is_from(
                module, "builtins", name, unbound=True, before=func
            )
        return not self._is_locally_shadowed(
            "builtins",
            name,
            name,
            shadowed=not self._bare_name_is_from("builtins", name, module_level=True),
        )

    def _b909_unwrap(self, expr: ast.expr) -> tuple[ast.expr, bool]:
        """Find the underlying iterable and whether the loop target isn't its item."""
        iterable = expr
        enumerated = False
        while isinstance(iterable, ast.Call) and iterable.args:
            func = iterable.func
            if (
                len(iterable.args) == 2
                and self._call_from_module(func, "itertools", {"filterfalse"})
                and not (
                    isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and self._is_rebound(func.value.id, "itertools")
                )
            ):
                # Like filter(), filterfalse() yields the original items.
                iterable = iterable.args[1]
                continue
            if not (
                isinstance(func, ast.Name)
                and func.id in {"iter", "enumerate", "reversed", "filter", "map"}
                and self._b909_is_builtin(func)
            ):
                # Keep the existing alias lookup for a single enumerate() call.
                if iterable is expr and self._call_from_module(
                    func, "builtins", {"enumerate"}
                ):
                    return iterable.args[0], True
                break
            if func.id in {"filter", "map"}:
                if len(iterable.args) != 2:
                    break
                # filter() yields the items, map() what the function returns for them
                enumerated |= func.id == "map"
                iterable = iterable.args[1]
                continue
            if func.id == "enumerate":
                enumerated = True
            elif len(iterable.args) != 1 or iterable.keywords:
                # iter(callable, sentinel) does not iterate over the callable.
                break
            iterable = iterable.args[0]
        return iterable, enumerated

    def check_for_b909(self, node: ast.For) -> None:
        for mutation in self._b909_mutations(node, node.iter):
            self.add_error("B909", mutation)

    def _b909_mutations(
        self, node: ast.For, expr: ast.expr, zipped: bool = False
    ) -> dict[ast.stmt | ast.Call, None]:
        """Find mutations of what `expr`, the loop's iterable or a part of it, reads."""
        iterable, enumerated = self._b909_unwrap(expr)
        if (
            isinstance(iterable, ast.Call)
            and isinstance(iterable.func, ast.Name)
            and iterable.func.id == "zip"
            and self._b909_is_builtin(iterable.func)
        ):
            # zip() reads each of its arguments while the loop runs
            mutations: dict[ast.stmt | ast.Call, None] = {}
            for arg in iterable.args:
                mutations |= self._b909_mutations(node, arg, zipped=True)
            return mutations
        # As with enumerate(), the loop target of zip() isn't an item of `iterable`.
        enumerated |= zipped
        # Removing or appending items is safe in a loop over `reversed(some_list)`,
        # so only report what must be a dictionary there.
        maybe_reversed_list = any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "reversed"
            for call in ast.walk(expr)
        )
        # the loop variable holding a key of the iterable, if there is one
        target: ast.expr | None = None if enumerated else node.target
        # `d.keys()`, `d.values()` and `d.items()` are views of `d`, not copies
        if (
            isinstance(iterable, ast.Call)
            and isinstance(iterable.func, ast.Attribute)
            and iterable.func.attr in ("keys", "values", "items")
            and not iterable.args
            and not iterable.keywords
        ):
            if (
                iterable.func.attr == "items"
                and isinstance(target, (ast.Tuple, ast.List))
                and len(target.elts) == 2
            ):
                target = target.elts[0]
            elif iterable.func.attr != "keys":
                # a value or a (key, value) pair, so `d[target] = ...` can add a key
                target = None
            iterable = iterable.func.value
            maybe_reversed_list = False

        if not isinstance(iterable, (ast.Name, ast.Attribute)):
            return {}

        name = _to_name_str(iterable)
        if name is None:
            return {}

        key = _to_name_str(target)
        # `x[index] = ...` with the index of `enumerate(x)` replaces an item
        check_subscript_assignments = not enumerated and (
            target is None or key is not None
        )

        # Any part of the original loop target can replace the iterable or its
        # receiver, including the value in "for key, mapping in mapping.items()".
        bound_names = (
            _to_name_str(binding)
            for binding in ast.walk(node.target)
            if isinstance(binding, (ast.Name, ast.Attribute))
            and isinstance(binding.ctx, ast.Store)
        )
        if any(
            bound_name is not None
            and (name == bound_name or name.startswith(f"{bound_name}."))
            for bound_name in bound_names
        ):
            return {}

        # a key that the body rebinds is no longer known to be in the iterable
        if isinstance(target, ast.Name) and any(
            target.id in _names_bound_in_scope(statement)
            or any(
                not isinstance(child, ast.Name) and _node_binds_local(child, target.id)
                for child in ast.walk(statement)
            )
            for statement in node.body
        ):
            target = None

        # An unpacked key or a key stored in a subscript can be reused in
        # an index. Still check slices, method calls and deletions.
        checker = B909Checker(
            name,
            key,
            is_builtin=self._b909_is_builtin,
            check_subscript_assignments=check_subscript_assignments,
            compare_key=isinstance(target, ast.Name),
        )
        checker.visit(node.body)
        return {
            mutation: None
            for mutation in checker.mutations | checker._live
            if not maybe_reversed_list or _removes_key(mutation, key)
        }

    def check_for_b910(self, node: ast.Call) -> None:
        if (
            node.args
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "int"
            and self._call_from_module(
                node.func, "collections", {"defaultdict"}, unbound=True
            )
            and self._bare_name_is_from("builtins", "int", module_level=True)
            and not self._is_locally_shadowed("builtins", "int", "int")
        ):
            self.add_error("B910", node)

    def check_for_b911(self, node: ast.Call) -> None:
        if (
            (
                isinstance(node.func, ast.Name)
                and self._imported_name("itertools", node.func.id) == "batched"
                and self._bare_name_is_from("itertools", "batched", local=node.func.id)
                and not self._is_locally_shadowed("itertools", "batched", node.func.id)
            )
            or (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "batched"
                and self._is_module_name(node.func.value, "itertools")
            )
        ) and not _has_explicit_strict(node):
            # Every batch of an infinite iterator is complete.
            iterables = node.args[:1] or [
                kw.value for kw in node.keywords if kw.arg == "iterable"
            ]
            if any(map(self._is_infinite_iterator, iterables)):
                return
            self.add_error("B911", node)


def _removes_key(node: ast.stmt | ast.Call, key: str | None) -> bool:
    """Whether `node` is `del x[key]` or `x.pop(key)`."""
    if key is None:
        return False
    if isinstance(node, ast.Delete):
        return any(
            isinstance(target, ast.Subscript) and _to_name_str(target.slice) == key
            for target in node.targets
        )
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "pop"
        and bool(node.args)
        and _to_name_str(node.args[0]) == key
    )


def _lru_cache_disabled(node: ast.Call) -> bool:
    # functools clamps negative sizes to zero, which stores no keys.
    maxsize = (
        node.args[0]
        if node.args
        else next((kw.value for kw in node.keywords if kw.arg == "maxsize"), None)
    )
    if maxsize is None:
        return False
    _, size = _literal_value(maxsize)
    return isinstance(size, int) and size <= 0


def _has_explicit_strict(node: ast.Call) -> bool:
    for kw in node.keywords:
        if kw.arg == "strict":
            return True
        if kw.arg is None and isinstance(kw.value, ast.Dict):
            if any(
                isinstance(key, ast.Constant) and key.value == "strict"
                for key in kw.value.keys
            ):
                return True
    return False


def compose_call_path(node: ast.expr) -> Iterator[str]:
    if isinstance(node, ast.Attribute):
        yield from compose_call_path(node.value)
        yield node.attr
    elif isinstance(node, ast.Call):
        yield from compose_call_path(node.func)
    elif isinstance(node, ast.Name):
        yield node.id


def is_name(node: ast.expr, name: str) -> bool:
    if "." not in name:
        return isinstance(node, ast.Name) and node.id == name
    else:
        if not isinstance(node, ast.Attribute):
            return False
        rest, attr = name.rsplit(".", maxsplit=1)
        return node.attr == attr and is_name(node.value, rest)


class B909Checker(ast.NodeVisitor):
    # https://docs.python.org/3/library/stdtypes.html#mutable-sequence-types
    MUTATING_FUNCTIONS = (
        "append",
        "sort",
        "reverse",
        "remove",
        "clear",
        "extend",
        "insert",
        "pop",
        "popitem",
        "move_to_end",
        "setdefault",
        "update",
        "intersection_update",
        "difference_update",
        "symmetric_difference_update",
        "add",
        "discard",
        # https://docs.python.org/3/library/collections.html#collections.deque
        "appendleft",
        "extendleft",
        "popleft",
        "rotate",
    )

    def __init__(
        self,
        name: str,
        key: str | None,
        *,
        is_builtin: Callable[[ast.Name], bool],
        check_subscript_assignments: bool = True,
        compare_key: bool = False,
    ) -> None:
        self.name = name
        self.is_builtin = is_builtin
        # Assigning to an existing key doesn't change the dictionary's size.
        self.key = key
        self.check_subscript_assignments = check_subscript_assignments
        # whether a comparison with the key shows that a literal is an existing key
        self.compare_key = compare_key
        # literals the key was found to be equal to in the current block
        self._existing_keys: list[Any] = []
        # mutations that reach the next iteration, in source order
        self.mutations: dict[ast.stmt | ast.Call, None] = {}
        # mutations on a path that reaches the current statement
        self._live: dict[ast.stmt | ast.Call, None] = {}
        # mutations on a path that left the current inner loop with `break`,
        # or None if it has none
        self._loop_breaks: dict[ast.stmt | ast.Call, None] | None = None
        # the same for `continue`, which can still run the loop's else clause
        self._loop_continues: dict[ast.stmt | ast.Call, None] = {}
        # depth of active try bodies with except/except* handlers
        self._in_try_body = 0
        # depth of loops inside the checked one, which a `break` can belong to
        self._inner_loops = 0
        # whether the name now refers to another object than the loop's iterable
        self._iterable_rebound = False

    def _add_mutation(
        self, node: ast.Assign | ast.AnnAssign | ast.AugAssign | ast.Delete | ast.Call
    ) -> None:
        if not self._iterable_rebound:
            self._live[node] = None

    def _rebinds_iterable(self, targets: list[ast.expr], value: ast.expr) -> bool:
        if not any(_to_name_str(target) == self.name for target in targets):
            return False
        # only a new container is known not to be the iterable itself
        return isinstance(
            value,
            (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp),
        ) or (
            isinstance(value, ast.Call)
            and isinstance(value.func, ast.Name)
            and value.func.id in ("list", "dict", "set", "sorted")
            and self.is_builtin(value.func)
        )

    def generic_visit(self, node: ast.AST) -> None:
        # a rebinding in a nested block may not run, so it ends with the block
        iterable_rebound = self._iterable_rebound
        super().generic_visit(node)
        self._iterable_rebound = iterable_rebound

    def visit_Assign(self, node: ast.Assign) -> None:
        self._track_subscript_assignments(node, node.targets)
        self.generic_visit(node)
        if self._rebinds_iterable(node.targets, node.value):
            self._iterable_rebound = True

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None:
            self._track_subscript_assignments(node, [node.target])
        self.generic_visit(node)
        if node.value is not None and self._rebinds_iterable([node.target], node.value):
            self._iterable_rebound = True

    def _track_subscript_assignments(
        self, node: ast.Assign | ast.AnnAssign | ast.AugAssign, targets: list[ast.expr]
    ) -> None:
        iterable_rebound = False
        for target in targets:
            for assignment_target in self._unpack_targets(target):
                bound_name = _to_name_str(assignment_target)
                if bound_name is not None and (
                    self.name == bound_name or self.name.startswith(f"{bound_name}.")
                ):
                    iterable_rebound = True
                # A rebinding can redirect later unpacked targets. Preserve the
                # existing checks for direct targets, including chained assignment.
                if iterable_rebound and assignment_target is not target:
                    continue
                if (
                    isinstance(assignment_target, ast.Subscript)
                    and _to_name_str(assignment_target.value) == self.name
                    and (
                        self.check_subscript_assignments
                        or isinstance(assignment_target.slice, ast.Slice)
                    )
                    and (
                        self.key is None
                        or _to_name_str(assignment_target.slice) != self.key
                    )
                    and not self._is_existing_key(assignment_target.slice)
                ):
                    # report the statement once, however many targets it mutates
                    self._add_mutation(node)
                    return

    def _is_existing_key(self, node: ast.expr) -> bool:
        is_literal, value = _literal_value(node)
        return is_literal and value in self._existing_keys

    def _literals_equal_to_key(self, test: ast.expr) -> Iterator[Any]:
        """The literals that the key equals if `test` is true."""
        if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
            for value in test.values:
                yield from self._literals_equal_to_key(value)
        elif (
            self.compare_key
            and isinstance(test, ast.Compare)
            and len(test.ops) == 1
            and isinstance(test.ops[0], (ast.Eq, ast.Is))
        ):
            left, right = test.left, test.comparators[0]
            for name, literal in ((left, right), (right, left)):
                if isinstance(name, ast.Name) and name.id == self.key:
                    is_literal, value = _literal_value(literal)
                    if is_literal:
                        yield value

    def _unpack_targets(self, target: ast.expr) -> Iterator[ast.expr]:
        if isinstance(target, (ast.Tuple, ast.List)):
            for element in target.elts:
                yield from self._unpack_targets(element)
        elif isinstance(target, ast.Starred):
            yield from self._unpack_targets(target.value)
        else:
            yield target

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        if _to_name_str(node.target) == self.name:
            self._add_mutation(node)
        else:
            self._track_subscript_assignments(node, [node.target])
        self.generic_visit(node)

    def visit_Delete(self, node: ast.Delete) -> None:
        # report the statement once, however many targets it deletes from
        if any(
            isinstance(delete_target, ast.Subscript)
            and _to_name_str(delete_target.value) == self.name
            for target in node.targets
            for delete_target in self._unpack_targets(target)
        ):
            self._add_mutation(node)
        self.generic_visit(node)

    def visit_FunctionDef(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda
    ) -> None:
        # Defining a function does not execute its body.
        for expression in _definition_expressions(node):
            self.visit(expression)

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute):
            name = _to_name_str(node.func.value)
            function_object = name
            function_name = node.func.attr

            if (
                function_object == self.name
                and function_name in self.MUTATING_FUNCTIONS
            ):
                self._add_mutation(node)

        self.generic_visit(node)
        if isinstance(node.func, ast.Lambda):
            # Check the body of a directly invoked lambda.
            self.visit(node.func.body)

    def visit_For(self, node: ast.For | ast.AsyncFor | ast.While) -> None:
        if isinstance(node, ast.While):
            self.visit(node.test)
        else:
            self.visit(node.target)
            self.visit(node.iter)
        outer = self._loop_breaks, self._loop_continues
        self._loop_breaks, self._loop_continues = None, {}
        self._inner_loops += 1
        self._visit_optional_block(node.body)
        self._inner_loops -= 1
        breaks = self._loop_breaks
        self._live |= self._loop_continues
        if breaks is not None:
            # an earlier iteration may have run before the one that breaks
            breaks |= self._live
        self._loop_breaks, self._loop_continues = outer
        # a `break` in the else clause belongs to the outer loop
        self._visit_branch(node.orelse)
        self._live |= breaks or {}

    visit_AsyncFor = visit_For
    visit_While = visit_For

    def visit_With(self, node: ast.With | ast.AsyncWith) -> None:
        iterable_rebound = self._iterable_rebound
        for item in node.items:
            self.visit(item)
        # these context managers swallow an exception, so a `raise` may not exit
        swallows = any(
            isinstance(item.context_expr, ast.Call)
            and (_to_name_str(item.context_expr.func) or "").rpartition(".")[2]
            in {"suppress", "raises", "assertRaises", "assertRaisesRegex"}
            for item in node.items
        )
        self._in_try_body += swallows
        self.visit(node.body)
        self._in_try_body -= swallows
        self._iterable_rebound = iterable_rebound

    visit_AsyncWith = visit_With

    def visit_Match(self, node: ast.Match) -> None:
        self.visit(node.subject)
        before = self._live
        after = dict(before)
        for case in node.cases:
            self._live = dict(before)
            if case.guard is not None:
                self.visit(case.guard)
            self._visit_branch(case.body)
            after |= self._live
        self._live = after

    def _visit_branch(self, body: list[ast.stmt]) -> None:
        """Visit a block whose rebinding of the iterable ends with it."""
        iterable_rebound = self._iterable_rebound
        self.visit(body)
        self._iterable_rebound = iterable_rebound

    def _visit_optional_block(self, body: list[ast.stmt]) -> None:
        """Visit a block that may not run."""
        before = dict(self._live)
        self._visit_branch(body)
        self._live = before | self._live

    def visit_If(self, node: ast.If) -> None:
        self.visit(node.test)
        before = dict(self._live)
        existing_keys = self._existing_keys
        self._existing_keys = [*existing_keys, *self._literals_equal_to_key(node.test)]
        self._visit_branch(node.body)
        self._existing_keys = existing_keys
        after_body, self._live = self._live, before
        self._visit_branch(node.orelse)
        self._live = after_body | self._live

    def visit_Try(self, node: ast.Try | ast.TryStar) -> None:
        before = dict(self._live)
        if node.handlers:
            self._in_try_body += 1
        try:
            self._visit_branch(node.body)
        finally:
            if node.handlers:
                self._in_try_body -= 1
        # the body can raise before or after any of its mutations
        raised = before | self._live
        self._visit_branch(node.orelse)
        after = self._live
        for handler in node.handlers:
            self._live = dict(raised)
            if handler.type is not None:
                self.visit(handler.type)
            self._visit_branch(handler.body)
            after = after | self._live
        self._live = after
        self._visit_branch(node.finalbody)

    visit_TryStar = visit_Try

    def visit(self, node: ast.AST | list[ast.stmt]) -> ast.AST | list[ast.stmt] | None:
        """Like super-visit but supports iteration over lists."""
        if not isinstance(node, list):
            return super().visit(node)  # type: ignore[no-any-return]

        for elem in node:
            self.visit(elem)
            if isinstance(elem, ast.Continue) and self._inner_loops == 0:
                self.mutations |= self._live
                self._live = {}
            elif isinstance(elem, (ast.Break, ast.Continue)) and self._inner_loops:
                if isinstance(elem, ast.Break):
                    self._loop_breaks = (self._loop_breaks or {}) | self._live
                else:
                    self._loop_continues |= self._live
                self._live = {}
            elif isinstance(elem, (ast.Return, ast.Break)) or (
                isinstance(elem, ast.Raise) and self._in_try_body == 0
            ):
                self._live = {}
        return node


_STRING_START_TOKENS = {
    getattr(tokenize, name)
    for name in ("FSTRING_START", "TSTRING_START")
    if hasattr(tokenize, name)
}
_STRING_END_TOKENS = {
    getattr(tokenize, name)
    for name in ("FSTRING_END", "TSTRING_END")
    if hasattr(tokenize, name)
}


class _Bracket:
    """An open bracket, while looking for B914."""

    def __init__(self, char: str, is_call: bool) -> None:
        self.char = char
        # `f(...)`, as opposed to `(...)`, which groups an expression or is a tuple
        self.is_call = is_call
        self.has_content = False


class _ImplicitConcatenationFinder:
    """Find the string literals that are implicitly concatenated, see B914."""

    def __init__(self) -> None:
        self.brackets: list[_Bracket] = []
        # (start, end) of the strings that follow each other, with only newlines
        # and comments between them
        self.run: list[tuple[tuple[int, int], tuple[int, int]]] = []
        # whether the parentheses the run is in held anything before it
        self.run_after_content = False
        # nesting of f-strings and t-strings
        self.string_depth = 0
        # the last token that is not a NL or a COMMENT
        self.previous: tokenize.TokenInfo | None = None
        # whether `previous` is the first token of a statement
        self.previous_starts_statement = False

    def find(self, tokens: Iterable[tokenize.TokenInfo]) -> Iterator[tuple[int, int]]:
        for token in tokens:
            if token.type in (tokenize.NL, tokenize.COMMENT):
                continue
            if self._in_string(token):
                continue
            if token.type == tokenize.STRING or token.type in _STRING_START_TOKENS:
                if not self.run and self.brackets:
                    self.run_after_content = self.brackets[-1].has_content
                self.run.append((token.start, token.end))
            else:
                if self.run:
                    position = self._end_run(token)
                    if position is not None:
                        yield position
                self._track_brackets(token)
            self._set_previous(token)

    def _set_previous(self, token: tokenize.TokenInfo) -> None:
        previous = self.previous
        self.previous_starts_statement = previous is None or previous.type in (
            tokenize.NEWLINE,
            tokenize.INDENT,
            tokenize.DEDENT,
        )
        self.previous = token

    def _in_string(self, token: tokenize.TokenInfo) -> bool:
        """Whether `token` is part of an f-string, other than its start. Keep the end
        of the outermost one as the end of the last string of the run."""
        if token.type in _STRING_START_TOKENS:
            self.string_depth += 1
            return self.string_depth > 1
        if token.type in _STRING_END_TOKENS:
            self.string_depth -= 1
            if self.string_depth == 0:
                self.run[-1] = (self.run[-1][0], token.end)
                self._set_previous(token)
            return True
        return self.string_depth > 0

    def _end_run(self, token: tokenize.TokenInfo) -> tuple[int, int] | None:
        """The start of the run, if it is to be reported. `token` follows it."""
        run, self.run = self.run, []
        if self.brackets:
            self.brackets[-1].has_content = True
        if not self.brackets:
            return None
        # strings on the same line, as in `["a", "b" "c"]`: report the first of them
        # (the run may start lines before) so that `# noqa` goes on that line
        position = next(
            (
                first[0]
                for first, second in itertools.pairwise(run)
                if first[1][0] == second[0][0]
            ),
            None,
        )
        if position is None:
            return None
        bracket = self.brackets[-1]
        # `("a" "b")` is written that way on purpose
        if (
            bracket.char == "("
            and not bracket.is_call
            and not self.run_after_content
            and token.type == tokenize.OP
            and token.string == ")"
        ):
            return None
        return position

    def _track_brackets(self, token: tokenize.TokenInfo) -> None:
        if token.type != tokenize.OP:
            if self.brackets and token.type not in (tokenize.INDENT, tokenize.DEDENT):
                self.brackets[-1].has_content = True
            return
        if token.string in ("(", "[", "{"):
            if self.brackets:
                self.brackets[-1].has_content = True
            self.brackets.append(_Bracket(token.string, self._follows_expression()))
        elif token.string in (")", "]", "}"):
            if self.brackets:
                self.brackets.pop()
            if self.brackets:
                self.brackets[-1].has_content = True
        elif self.brackets:
            self.brackets[-1].has_content = True

    def _follows_expression(self) -> bool:
        """Whether the bracket that opens now is a call or a subscript, as opposed
        to one that starts a display or groups an expression."""
        previous = self.previous
        if previous is None:
            return False
        if previous.type == tokenize.NAME:
            # `match (x):` and `case (x):` are statements, not calls. This misses a
            # call to a function named `match` that is a statement of its own.
            if previous.string in ("match", "case") and self.previous_starts_statement:
                return False
            return not iskeyword(previous.string)
        return previous.type == tokenize.OP and previous.string in (")", "]")


def _implicit_string_concatenations(source: str) -> Iterator[tuple[int, int]]:
    """Yield the position of string literals that are implicitly concatenated on a
    line, inside brackets, as in `["a", "b" "c"]`: a comma is probably missing.

    A concatenation that is the only thing between a pair of parentheses is
    written that way on purpose, so it is skipped: `("a" "b")`. The same goes for
    one that is not in brackets at all.
    """
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError):
        return
    yield from _ImplicitConcatenationFinder().find(tokens)


def _class_scope_blocks(statement: ast.stmt) -> list[list[ast.stmt]]:
    """The blocks of `statement` that can run while a class body runs.

    Those are the blocks of an `if`, a loop, a `with`, a `try` or a `match`,
    apart from a branch that a constant test rules out. The body of a function
    or of a nested class runs later or in another scope.
    """
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return []
    dead = None
    if isinstance(statement, (ast.If, ast.While)) and isinstance(
        statement.test, ast.Constant
    ):
        # The `else` of `while True` never runs, a `break` skips it.
        dead = statement.orelse if statement.test.value else statement.body
    blocks = [getattr(statement, "body", [])]
    blocks += [handler.body for handler in getattr(statement, "handlers", [])]
    blocks += [case.body for case in getattr(statement, "cases", [])]
    blocks += [getattr(statement, "orelse", []), getattr(statement, "finalbody", [])]
    return [block for block in blocks if block and block is not dead]


def _class_scope_statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """Yield the statements of `body` and of the blocks nested in them."""
    for statement in body:
        yield statement
        for block in _class_scope_blocks(statement):
            yield from _class_scope_statements(block)


def _class_scope_nodes(statement: ast.stmt) -> Iterator[ast.AST]:
    """Yield what `statement` itself evaluates or binds while a class body runs.

    Left out are the statements nested in it, see `_class_scope_blocks`, and
    what runs later or in another scope: the body of a function, of a lambda
    or of a nested class, a comprehension apart from its first iterable,
    annotations and the value of a `type` alias.
    """
    todo: list[ast.AST] = [statement]
    while todo:
        node = todo.pop()
        if node is not statement:
            yield node
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            todo += [*getattr(node, "decorator_list", []), *node.args.defaults]
            todo += [d for d in node.args.kw_defaults if d is not None]
        elif isinstance(node, ast.ClassDef):
            todo += [*node.decorator_list, *node.bases]
            todo += [keyword.value for keyword in node.keywords]
        elif isinstance(
            node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
        ):
            todo.append(node.generators[0].iter)
        elif isinstance(node, ast.AnnAssign):
            if node.value is not None:
                todo += [node.target, node.value]
        elif sys.version_info >= (3, 12) and isinstance(node, ast.TypeAlias):
            todo.append(node.name)
        else:
            todo += _live_children(node)


def _live_children(node: ast.AST) -> Iterator[ast.AST]:
    """Yield the parts of `node` that can run, without the nested statements."""
    if isinstance(node, ast.IfExp) and isinstance(node.test, ast.Constant):
        yield node.body if node.test.value else node.orelse
    elif isinstance(node, ast.BoolOp):
        for value in node.values:
            yield value
            # `False and x` and `True or x` never get to `x`.
            if isinstance(value, ast.Constant) and bool(value.value) is isinstance(
                node.op, ast.Or
            ):
                break
    else:
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, ast.stmt):
                yield child


def _bound_name(node: ast.AST) -> str | None:
    """The name that `node` binds or deletes in its scope, if it does that."""
    if isinstance(node, ast.Name):
        return None if isinstance(node.ctx, ast.Load) else node.id
    if isinstance(node, ast.alias):
        return node.asname or node.name.partition(".")[0]
    # A function, a class, an `except ... as name` or a `match` pattern.
    name = getattr(node, "name", None) or getattr(node, "rest", None)
    return name if isinstance(name, str) else None


class _ClassBodyScan(NamedTuple):
    """What a class body does with the functions that it defines.

    `holds` maps a name to the functions that it may hold where a statement
    runs, and `sure` has the names that hold their one function for sure.
    """

    holds: dict[str, frozenset[ast.FunctionDef | ast.AsyncFunctionDef]]
    sure: set[str]
    called: set[ast.FunctionDef | ast.AsyncFunctionDef]
    used_as_value: set[ast.FunctionDef | ast.AsyncFunctionDef]


def _may_bind(statement: ast.stmt, nodes: list[ast.AST]) -> list[ast.AST]:
    """The nodes that bind a name only if they run while `statement` does.

    That is `:=`, and for a statement with blocks everything in it, because a
    block, the target of a loop or the name of an `except` may not run.
    """
    nested = [
        inner
        for block in _class_scope_blocks(statement)
        for inner in _class_scope_statements(block)
    ]
    if not nested:
        return [node.target for node in nodes if isinstance(node, ast.NamedExpr)]
    return [*nodes, *nested, *(n for s in nested for n in _class_scope_nodes(s))]


def _scan_class_loads(
    statement: ast.stmt, nodes: list[ast.AST], scan: _ClassBodyScan
) -> None:
    """Record the functions that `statement` calls and the ones that it reads."""
    callees = {id(node.func) for node in nodes if isinstance(node, ast.Call)}
    callees.update(map(id, getattr(statement, "decorator_list", ())))
    for node in nodes:
        if not isinstance(node, ast.Name) or not isinstance(node.ctx, ast.Load):
            continue
        functions = scan.holds.get(node.id, frozenset())
        if id(node) not in callees:
            scan.used_as_value.update(functions)
        elif node.id in scan.sure:
            scan.called.update(functions)


def _scan_class_block(body: list[ast.stmt], scan: _ClassBodyScan) -> None:
    """Record in `scan` what the statements of `body` do with the functions."""
    for statement in body:
        nodes = list(_class_scope_nodes(statement))
        # What may not run leaves its names unsure from here on, and in the
        # blocks of the statement too because a loop can run them again.
        unsure = set()
        for node in _may_bind(statement, nodes):
            name = _bound_name(node) or ""
            unsure.add(name)
            scan.sure.discard(name)
            functions = scan.holds.get(name, frozenset())
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions |= {node}
            if functions:
                scan.holds[name] = functions
        _scan_class_loads(statement, nodes, scan)
        for node in (*nodes, statement):
            name = _bound_name(node) or ""
            if name not in unsure:
                scan.holds.pop(name, None)
                scan.sure.discard(name)
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            scan.holds[statement.name] = frozenset({statement})
            scan.sure.add(statement.name)
        for block in _class_scope_blocks(statement):
            inner = scan._replace(holds=dict(scan.holds), sure=set(scan.sure))
            _scan_class_block(block, inner)
        if isinstance(statement, (ast.Raise, ast.Break, ast.Continue)):
            # The rest of the block never runs.
            break


def _class_body_helpers(cls: ast.ClassDef) -> frozenset[ast.AST]:
    """The functions of `cls` that only its own body calls.

    Such a call runs while the class is created, with the plain function and
    with the arguments written there, as in `x = make_property("x")` or a
    method decorated with `@make_wrapper`. So the function is a helper of the
    class body and not a method.

    A call only counts where the name is sure to hold the function. The
    function is no helper when the class body may also use it as a value, as
    in `alias = helper`, or when the class reads an attribute of that name, as
    in `self.helper()`, unless the name can't hold the function any more when
    the class body ends, as after `value = property(**value())`.
    """
    scan = _ClassBodyScan({}, set(), set(), set())
    _scan_class_block(cls.body, scan)
    kept: set[ast.AST] = set().union(*scan.holds.values())
    attributes = {
        node.attr for node in ast.walk(cls) if isinstance(node, ast.Attribute)
    }
    return frozenset(
        function
        for function in scan.called - scan.used_as_value
        if function not in kept or function.name not in attributes
    )


def _is_useless_operation(node: ast.expr) -> bool:
    """Whether a unary, arithmetic or boolean operation does nothing.

    Every binary operator in it has to be arithmetic, and no operand may call,
    await, yield or assign: `f() + 1` still calls `f`. This also checks what a
    generator expression or a lambda evaluates right away.
    """
    for child in ast.walk(node):
        if isinstance(child, ast.BinOp) and not isinstance(
            child.op, B018_ARITHMETIC_OPERATORS
        ):
            return False
        if isinstance(
            child, (ast.Call, ast.Await, ast.Yield, ast.YieldFrom, ast.NamedExpr)
        ):
            return False
    return True


def _is_plain_boolean_operation(node: ast.expr) -> bool:
    """Whether `and` or `or` only combines names, constants and comparisons.

    Any other operand may be there to run conditionally: `debug and obj.attr` may
    call a property getter, and a comprehension runs its loop.
    """
    return (
        isinstance(node, ast.BoolOp)
        and all(
            isinstance(operand, (ast.Name, ast.Constant, ast.Compare))
            for operand in _boolean_operands(node)
        )
        and not any(isinstance(child, ast.comprehension) for child in ast.walk(node))
    )


def _boolean_operands(node: ast.expr) -> list[ast.expr]:
    """The operands of nested `and`, `or` and `not`."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return _boolean_operands(node.operand)
    if isinstance(node, ast.BoolOp):
        return [
            operand for value in node.values for operand in _boolean_operands(value)
        ]
    return [node]


def _constant_truth(node: ast.expr) -> bool | None:
    """Whether an expression is true or false no matter what the names in it are."""
    if isinstance(node, ast.Constant):
        return bool(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        truth = _constant_truth(node.operand)
        return None if truth is None else not truth
    if isinstance(node, ast.BoolOp):
        # one false value decides an `and`, one true value an `or`
        deciding = isinstance(node.op, ast.Or)
        truths = [_constant_truth(value) for value in node.values]
        if deciding in truths:
            return deciding
        return None if None in truths else not deciding
    if isinstance(node, ast.IfExp):
        truth = _constant_truth(node.test)
        if truth is not None:
            return _constant_truth(node.body if truth else node.orelse)
    return None


def _comprehension_parts(
    node: ast.GeneratorExp | ast.ListComp | ast.SetComp | ast.DictComp,
    bound: frozenset[str],
    prune: bool = True,
) -> Iterator[tuple[ast.expr, frozenset[str]]]:
    """What a comprehension evaluates for an item, in that order.

    The first iterable isn't one of them: it is evaluated once and outside of
    the comprehension. Each part comes with the names that are bound around it,
    `bound` and the targets of the comprehension. With `prune`, nothing comes
    after a filter that is never true.
    """
    bound = bound.union(
        *(names_from_assignments(clause.target) for clause in node.generators)
    )
    for index, clause in enumerate(node.generators):
        if index:
            yield clause.iter, bound
        for condition in clause.ifs:
            yield condition, bound
            if prune and _constant_truth(condition) is False:
                return
    if isinstance(node, ast.DictComp):
        yield node.key, bound
        # `{**item for item in items}` has no value
        if node.value is not None:
            yield node.value, bound
    else:
        yield node.elt, bound


def _evaluated_nodes(
    node: ast.AST, bound: frozenset[str], prune: bool = True
) -> Iterator[tuple[ast.AST, frozenset[str]]]:
    """The nodes that evaluating an expression reaches, with the names bound there.

    The body of a lambda isn't run then, and neither is a generator expression
    past its first iterable. With `prune`, a constant also decides how far an
    `and` or `or` goes and which branch of a conditional expression is taken.
    """
    yield node, bound
    children: Iterable[ast.AST]
    if isinstance(node, ast.Lambda):
        children = _lambda_defaults(node)
    elif isinstance(node, ast.GeneratorExp):
        children = [node.generators[0].iter]
    elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp)):
        yield from _evaluated_nodes(node.generators[0].iter, bound, prune)
        for part, names in _comprehension_parts(node, bound, prune):
            yield from _evaluated_nodes(part, names, prune)
        return
    elif prune and isinstance(node, ast.BoolOp):
        children = []
        for value in node.values:
            children.append(value)
            if _constant_truth(value) is isinstance(node.op, ast.Or):
                break
    elif prune and isinstance(node, ast.IfExp):
        truth = _constant_truth(node.test)
        if truth is None:
            children = [node.test, node.body, node.orelse]
        else:
            children = [node.test, node.body if truth else node.orelse]
    else:
        children = ast.iter_child_nodes(node)
    for child in children:
        yield from _evaluated_nodes(child, bound, prune)


def _is_named_like_class(node: ast.expr) -> bool:
    """Whether the name is in CapWords, like `Table` or `exp.Table`, but not `TABLE`."""
    if isinstance(node, ast.Attribute):
        name = node.attr
    elif isinstance(node, ast.Name):
        name = node.id
    else:
        return False
    return name.lstrip("_")[:1].isupper() and not name.isupper()


def _is_visit_function(node: ast.expr) -> bool:
    """Whether this names a visit function, as in `self.visit` or `_visit_node`.

    `visit` must be a word of its own, as `self.visited` is likely a collection.
    """
    if isinstance(node, ast.Attribute):
        name = node.attr
    elif isinstance(node, ast.Name):
        name = node.id
    else:
        return False
    return "visit" in name.split("_")


def _is_constant_display(node: ast.expr) -> bool:
    """Whether a list, set, dict or tuple display only holds constants."""
    return all(
        isinstance(
            child,
            (*B018_DISPLAYS, ast.Constant, ast.UnaryOp, ast.unaryop, ast.expr_context),
        )
        for child in ast.walk(node)
    )


def _fits_str_find(node: ast.Call) -> bool:
    """Whether `str.find(sub[, start[, end]])` could take these arguments.

    It can't in `soup.find("div", class_="x")`, `soup.find("div", {"id": "x"})`,
    `collection.find({"id": 1})` or `tree.find(exp.Table)`, so those search something
    else than a string.
    """
    if len(node.args) > 3 or any(
        keyword.arg not in B048_PARAMETERS for keyword in node.keywords
    ):
        return False
    for position, arg in enumerate(node.args):
        if isinstance(arg, ast.Starred):
            break  # the positions of the arguments after it are unknown
        if isinstance(arg, B048_OTHER_ARGUMENTS) or _is_named_like_class(arg):
            return False
        # `start` and `end` are numbers or None
        if position > 0 and (
            isinstance(arg, ast.JoinedStr)
            or (isinstance(arg, ast.Constant) and isinstance(arg.value, (str, bytes)))
        ):
            return False
    return True


def _lambda_defaults(node: ast.Lambda) -> list[ast.expr]:
    """The defaults of a lambda, which are evaluated when it is created."""
    return [d for d in node.args.defaults + node.args.kw_defaults if d is not None]


def _dotted_name(node: ast.AST) -> str | None:
    """Return `"self.a.b"` for an attribute chain rooted in a name, else None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(node.id)
    return ".".join(reversed(parts))


def _always_leaves(body: list[ast.stmt]) -> bool:
    """Whether `body` ends in a statement that skips whatever follows it."""
    if not body:
        return False
    last = body[-1]
    if isinstance(last, ast.If):
        return _always_leaves(last.body) and _always_leaves(last.orelse)
    return isinstance(last, (ast.Return, ast.Raise, ast.Continue, ast.Break))


def _assigns_attribute(node: ast.AST, name: str) -> bool:
    """Whether something in `node` binds a dotted name like `self.args`."""
    return any(
        isinstance(child, ast.Attribute)
        and isinstance(child.ctx, ast.Store)
        and _dotted_name(child) == name
        for child in ast.walk(node)
    )


def _sets_own_args(fun: ast.FunctionDef) -> bool:
    """Whether `fun`, the `__init__` of an exception, assigns its own arguments to
    `self.args`, like `self.args = (foo, bar)`. An `__init__()` call after that
    replaces them."""
    positional = fun.args.posonlyargs + fun.args.args
    self_name = positional[0].arg if positional else None
    for index, statement in reversed(list(enumerate(fun.body))):
        if (
            isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Call)
            and isinstance(statement.value.func, ast.Attribute)
            and statement.value.func.attr == "__init__"
        ):
            return False
        if (
            isinstance(statement, ast.Assign)
            and len(statement.targets) == 1
            and _dotted_name(statement.targets[0]) == f"{self_name}.args"
        ):
            value = statement.value
            args: list[ast.expr] = [ast.Starred(value)]
            if isinstance(value, (ast.Tuple, ast.List)):
                args = value.elts
            return _forwards_own_args(fun, args, fun.body[:index])
    return False


def _forwards_own_args(
    fun: ast.FunctionDef, args: list[ast.expr], earlier: list[ast.stmt]
) -> bool:
    """Whether `args` are the positional parameters of `fun` after `self` unchanged
    and in order, with its `*args` (if any) forwarded as `*args`. If any of the
    `earlier` statements binds or deletes `self` or one of those parameters in `fun`'s
    scope, they don't count as unchanged."""
    positional = fun.args.posonlyargs + fun.args.args
    expected = [arg.arg for arg in positional[1:]]
    if fun.args.vararg:
        expected.append("*" + fun.args.vararg.arg)
    forwarded = []
    for arg in args:
        if isinstance(arg, ast.Name):
            forwarded.append(arg.id)
        elif isinstance(arg, ast.Starred) and isinstance(arg.value, ast.Name):
            forwarded.append("*" + arg.value.id)
        else:
            return False
    if forwarded != expected:
        return False
    params = {arg.arg for arg in positional}
    if fun.args.vararg:
        params.add(fun.args.vararg.arg)
    return not any(
        name in params
        for statement in earlier
        for name in _names_bound_in_scope(statement)
    )


def _names_bound_in_scope(
    node: ast.AST, in_comprehension: bool = False
) -> Iterator[str]:
    """Names that `node` binds or deletes in the scope it runs in.

    The bodies of nested functions, lambdas and classes are scopes of their own,
    but their name and the expressions evaluated when they are defined belong to
    this one. Comprehension targets are local to the comprehension, but an
    assignment expression inside a comprehension binds the enclosing scope."""
    if isinstance(node, (*FUNCTION_NODES, ast.ClassDef)):
        if not isinstance(node, ast.Lambda):
            yield node.name
        for expression in _definition_expressions(node):
            yield from _names_bound_in_scope(expression, in_comprehension)
        return
    if isinstance(node, ast.NamedExpr) and isinstance(node.target, ast.Name):
        yield node.target.id
    elif (
        isinstance(node, ast.Name)
        and isinstance(node.ctx, (ast.Store, ast.Del))
        and not in_comprehension
    ):
        yield node.id
    in_comprehension = in_comprehension or isinstance(
        node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    )
    for child in ast.iter_child_nodes(node):
        yield from _names_bound_in_scope(child, in_comprehension)


def _definition_expressions(
    node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda | ast.ClassDef,
) -> list[ast.expr]:
    """The expressions evaluated in the enclosing scope when `node` is defined:
    decorators, class bases and keywords, defaults and annotations."""
    if isinstance(node, ast.ClassDef):
        return [*node.decorator_list, *node.bases, *(kw.value for kw in node.keywords)]
    args = node.args
    expressions = [*args.defaults, *(d for d in args.kw_defaults if d is not None)]
    if isinstance(node, ast.Lambda):
        return expressions
    params = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
    expressions += node.decorator_list
    expressions += [p.annotation for p in params if p and p.annotation]
    if node.returns:
        expressions.append(node.returns)
    return expressions


def _b918_errors(tree: ast.Module) -> list[error]:
    eager_annotations = sys.version_info < (3, 14) and not any(
        isinstance(stmt, ast.ImportFrom)
        and stmt.level == 0
        and stmt.module == "__future__"
        and any(alias.name == "annotations" for alias in stmt.names)
        for stmt in tree.body
    )
    scopes = [_B918Scope(tree, eager_annotations)]
    index = 0
    while index < len(scopes):
        scope = scopes[index]
        index += 1
        scope.visit_statements(scope.node.body)
        scopes.extend(scope.children)
        for name in scope.nonlocals:
            owner = scope.parent
            while owner is not None:
                if isinstance(owner.node, FUNCTION_NODES):
                    if name in owner.globals:
                        break
                    if name not in owner.nonlocals and (
                        name in owner.bound or name in owner.loop_targets
                    ):
                        owner.excluded.add(name)
                        break
                owner = owner.parent
        scopes[0].excluded.update(scope.globals)

    return [
        error_codes["B918"](node.lineno, node.col_offset, vars=(node.id,))
        for scope in scopes
        for name, node in scope.reads
        if name not in scope.bound and name not in scope.excluded
    ]


class _B918Scope(ast.NodeVisitor):
    def __init__(
        self,
        node: ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
        eager_annotations: bool,
        parent: _B918Scope | None = None,
    ) -> None:
        self.node = node
        self.eager_annotations = eager_annotations
        self.parent = parent
        self.class_name: str = parent.class_name if parent is not None else ""
        if isinstance(node, ast.ClassDef):
            self.class_name = node.name.lstrip("_")
        self.children: list[_B918Scope] = []
        self.bound: set[str] = set()
        self.globals: set[str] = set()
        self.nonlocals: set[str] = set()
        self.excluded: set[str] = set()
        self.loop_targets: set[str] = set()
        self.completed: set[str] = set()
        self.branch_additions: set[str] | None = None
        self.active_targets: Counter[str] = Counter()
        self.comprehension_depth = 0
        self.reads: list[tuple[str, ast.Name]] = []
        self.bound.update(
            self.name(param.name) for param in getattr(node, "type_params", ())
        )
        if isinstance(node, FUNCTION_NODES):
            self.bound.update(map(self.name, _function_arg_names(node.args)))

    def name(self, name: str) -> str:
        if self.class_name and name.startswith("__") and not name.endswith("__"):
            return f"_{self.class_name}{name}"
        return name

    def visit_statements(self, statements: Iterable[ast.AST]) -> None:
        for statement in statements:
            self.visit(statement)

    def finish_loops(self, names: set[str]) -> None:
        if self.branch_additions is not None:
            self.branch_additions.update(names - self.completed)
        self.completed.update(names)

    def visit_branches(self, branches: Sequence[Sequence[ast.AST]]) -> None:
        # Keep the incoming state shared. Only names added by a branch need
        # rolling back before visiting its siblings and merging at the join.
        parent_additions = self.branch_additions
        merged: set[str] = set()
        for branch in branches[:-1]:
            self.branch_additions = set()
            self.visit_statements(branch)
            merged.update(self.branch_additions)
            self.completed.difference_update(self.branch_additions)
        self.branch_additions = parent_additions
        self.visit_statements(branches[-1])
        self.finish_loops(merged)

    def visit_If(self, node: ast.If) -> None:
        parent_additions = self.branch_additions
        merged: set[str] = set()
        while True:
            self.visit(node.test)
            if not node.orelse:
                final_branch = node.body
                break

            # The next test runs only when this body was skipped.
            self.branch_additions = set()
            self.visit_statements(node.body)
            merged.update(self.branch_additions)
            self.completed.difference_update(self.branch_additions)
            if len(node.orelse) == 1 and isinstance(next_if := node.orelse[0], ast.If):
                node = next_if
            else:
                final_branch = node.orelse
                break

        self.branch_additions = parent_additions
        self.visit_statements(final_branch)
        self.finish_loops(merged)

    def visit_Match(self, node: ast.Match) -> None:
        self.visit(node.subject)
        self.visit_branches([(case,) for case in node.cases])

    def visit_Try(self, node: ast.Try) -> None:
        self.visit_statements(node.body)
        self.visit_branches([*((handler,) for handler in node.handlers), node.orelse])
        self.visit_statements(node.finalbody)

    def visit_TryStar(self, node: ast.TryStar) -> None:
        self.visit_statements(node.body)
        # Several except* handlers can run, but the else is exclusive with them.
        self.visit_branches((node.handlers, node.orelse))
        self.visit_statements(node.finalbody)

    def visit_For(self, node: ast.For | ast.AsyncFor) -> None:
        self.visit(node.iter)
        names = {self.name(name) for name in names_from_assignments(node.target)}
        self.loop_targets.update(names)
        self.active_targets.update(names)
        self.visit_target(node.target)
        self.visit_statements(node.body)
        self.visit_statements(node.orelse)
        self.active_targets.subtract(names)
        self.finish_loops(names)

    visit_AsyncFor = visit_For

    def visit_target(self, target: ast.expr) -> None:
        # A subscript or attribute target can still read a loop variable.
        if isinstance(target, (ast.List, ast.Tuple)):
            for element in target.elts:
                self.visit_target(element)
        elif isinstance(target, ast.Starred):
            self.visit_target(target.value)
        elif not isinstance(target, ast.Name):
            self.visit(target)

    def visit_Name(self, node: ast.Name) -> None:  # noqa: B906
        name = self.name(node.id)
        if isinstance(node.ctx, ast.Load):
            if (
                name in self.completed
                and not self.active_targets.get(name)
                and not (
                    self.comprehension_depth and isinstance(self.node, ast.ClassDef)
                )
            ):
                self.reads.append((name, node))
        else:
            self.bound.add(name)

    def visit_Global(self, node: ast.Global) -> None:  # noqa: B906
        self.globals.update(map(self.name, node.names))
        self.excluded.update(map(self.name, node.names))

    def visit_Nonlocal(self, node: ast.Nonlocal) -> None:  # noqa: B906
        self.nonlocals.update(map(self.name, node.names))
        self.excluded.update(map(self.name, node.names))

    def visit_Import(self, node: ast.Import | ast.ImportFrom) -> None:  # noqa: B906
        self.bound.update(
            self.name(alias.asname or alias.name.partition(".")[0])
            for alias in node.names
        )

    visit_ImportFrom = visit_Import

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.name:
            self.bound.add(self.name(node.name))
        self.generic_visit(node)

    def visit_MatchAs(
        self, node: ast.MatchAs | ast.MatchStar | ast.MatchMapping
    ) -> None:
        if name := _match_capture_name(node):
            self.bound.add(self.name(name))
        self.generic_visit(node)

    visit_MatchStar = visit_MatchMapping = visit_MatchAs

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self.visit(node.target)
        if node.value is not None:
            self.visit(node.value)
        if self.eager_annotations and not isinstance(self.node, FUNCTION_NODES):
            self.visit(node.annotation)

    if sys.version_info >= (3, 12):

        def visit_TypeAlias(self, node: ast.TypeAlias) -> None:
            self.visit(node.name)

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.bound.add(self.name(node.name))
        if self.eager_annotations and not getattr(node, "type_params", ()):
            self.visit_statements(_definition_expressions(node))
        else:
            self.visit_statements(node.decorator_list)
            self.visit_Lambda(node)
        self.children.append(_B918Scope(node, self.eager_annotations, self))

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(
        self, node: ast.Lambda | ast.FunctionDef | ast.AsyncFunctionDef
    ) -> None:
        self.visit_statements(node.args.defaults)
        self.visit_statements(d for d in node.args.kw_defaults if d is not None)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.bound.add(self.name(node.name))
        self.visit_statements(node.decorator_list)
        class_name = self.class_name
        type_params = getattr(node, "type_params", ())
        names = {param.name for param in type_params}
        if names:
            # A generic class header only mangles its own type parameters.
            self.class_name = node.name.lstrip("_")
            names.update(self.name(param.name) for param in type_params)
            self.class_name = ""
        self.active_targets.update(names)
        self.visit_statements(node.bases)
        self.visit_statements(node.keywords)
        self.active_targets.subtract(names)
        self.class_name = class_name
        self.children.append(_B918Scope(node, self.eager_annotations, self))

    def visit_ListComp(
        self, node: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp
    ) -> None:
        first, *rest = node.generators
        self.visit(first.iter)
        names = {
            self.name(name)
            for generator in node.generators
            for name in names_from_assignments(generator.target)
        }
        self.active_targets.update(names)
        self.comprehension_depth += 1
        self.visit_target(first.target)
        self.visit_statements(first.ifs)
        for generator in rest:
            self.visit(generator.iter)
            self.visit_target(generator.target)
            self.visit_statements(generator.ifs)
        if isinstance(node, ast.DictComp):
            self.visit(node.key)
            if node.value is not None:
                self.visit(node.value)
        else:
            self.visit(node.elt)
        self.comprehension_depth -= 1
        self.active_targets.subtract(names)

    visit_SetComp = visit_DictComp = visit_GeneratorExp = visit_ListComp


def _dotted_targets(target: ast.AST) -> Iterator[tuple[str, ast.Attribute]]:
    """Yield the attribute paths bound by an assignment or loop target."""
    if isinstance(target, (ast.Tuple, ast.List)):
        for element in target.elts:
            yield from _dotted_targets(element)
    elif isinstance(target, ast.Starred):
        yield from _dotted_targets(target.value)
    elif isinstance(target, ast.Attribute):
        name = _dotted_name(target)
        if name is not None:
            yield name, target


@define
class NameFinder(ast.NodeVisitor):
    """Finds a name within a tree of nodes.

    After `.visit(node)` is called, `found` is a dict with all name nodes inside,
    key is name string, value is the node (useful for location purposes).
    """

    names: dict[str, list[ast.Name]] = field(factory=dict)

    def visit_Name(  # noqa: B906 # names don't contain other names
        self, node: ast.Name
    ) -> None:
        self.names.setdefault(node.id, []).append(node)

    def visit(self, node: ast.AST | list[Any]) -> list[Any] | None:
        """Like super-visit but supports iteration over lists."""
        if not isinstance(node, list):
            return super().visit(node)  # type: ignore[no-any-return]

        for elem in node:
            super().visit(elem)
        return node


class B913UsageFinder(NameFinder):
    """Find loads of ``_`` that refer to a surrounding loop target."""

    @staticmethod
    def _binds_underscore(node: ast.expr) -> bool:
        return "_" in names_from_assignments(node)

    def visit_Name(self, node: ast.Name) -> None:  # noqa: B906
        if node.id == "_" and isinstance(node.ctx, ast.Load):
            super().visit_Name(node)

    def visit_FunctionDef(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda
    ) -> None:
        # Defaults and decorators can read the loop target before parameters bind.
        self.visit(_definition_expressions(node))
        if "_" not in _function_arg_names(node.args):
            self.visit(node.body)

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef

    def _visit_comprehension(
        self,
        generators: list[ast.comprehension],
        values: list[ast.expr],
    ) -> None:
        shadowed = False
        for index, generator in enumerate(generators):
            if index == 0 or not shadowed:
                self.visit(generator.iter)
            if not shadowed:
                self.visit(generator.target)
            if self._binds_underscore(generator.target):
                shadowed = True
            if not shadowed:
                self.visit(generator.ifs)
        if not shadowed:
            self.visit(values)

    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self._visit_comprehension(node.generators, [node.elt])

    def visit_ListComp(self, node: ast.ListComp) -> None:
        self._visit_comprehension(node.generators, [node.elt])

    def visit_SetComp(self, node: ast.SetComp) -> None:
        self._visit_comprehension(node.generators, [node.elt])

    def visit_DictComp(self, node: ast.DictComp) -> None:
        # `node.value` is None for `{**d for d in ...}` on Python 3.15+.
        values = [node.key] if node.value is None else [node.key, node.value]
        self._visit_comprehension(node.generators, values)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self.visit(node.value)
        if isinstance(node.target, ast.Name) and node.target.id == "_":
            self.names.setdefault("_", []).append(node.target)
        else:
            self.visit(node.target)


@define(frozen=True)
class NamedExprFinder(ast.NodeVisitor):
    """Finds names defined through an ast.NamedExpr.

    After `.visit(node)` is called, `found` is a dict with all name nodes inside,
    key is name string, value is the node (useful for location purposes).
    """

    names: dict[str, list[ast.Name]] = field(factory=dict)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        self.names.setdefault(node.target.id, []).append(node.target)
        self.generic_visit(node)

    def visit(self, node: ast.AST | list[Any]) -> list[Any] | None:
        """Like super-visit but supports iteration over lists."""
        if not isinstance(node, list):
            return super().visit(node)  # type: ignore[no-any-return]

        for elem in node:
            super().visit(elem)
        return node


class B008NamedExprFinder(NamedExprFinder):
    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self.visit(node.generators[0].iter)

    def visit_Lambda(self, node: ast.Lambda) -> None:  # noqa: B906
        self.visit(node.args.defaults)
        self.visit(
            [default for default in node.args.kw_defaults if default is not None]
        )


class FunctionDefDefaultsVisitor(ast.NodeVisitor):
    """Used by B006, B008, and B039. B039 is essentially B006+B008 but for ContextVar."""

    def __init__(
        self,
        error_code_calls: "Error",  # B006 or B039
        error_code_literals: "Error",  # B008 or B039
        b008_b039_extend_immutable_calls: set[str] | None = None,
        imported_names: dict[str, str | None] | None = None,
    ) -> None:
        self.b008_b039_extend_immutable_calls = (
            b008_b039_extend_immutable_calls or set()
        )
        self.error_code_calls = error_code_calls
        self.error_code_literals = error_code_literals
        self.imported_names = imported_names or {}
        for node in B006_MUTABLE_LITERALS + B006_MUTABLE_COMPREHENSIONS:
            setattr(self, f"visit_{node}", self.visit_mutable_literal_or_comprehension)
        self.errors: list[error] = []
        self.arg_depth = 0
        self.lambda_ids: set[int] = set()
        super().__init__()

    def visit_mutable_literal_or_comprehension(self, node: ast.expr) -> None:
        # Flag B006 iff mutable literal/comprehension is not nested.
        # We only flag these at the top level of the expression as we
        # cannot easily guarantee that nested mutable structures are not
        # made immutable by outer operations, so we prefer no false positives.
        # e.g.
        # >>> def this_is_fine(a=frozenset({"a", "b", "c"})): ...
        #
        # >>> def this_is_not_fine_but_hard_to_detect(a=(lambda x: x)([1, 2, 3]))
        #
        # We do still search for cases of B008 within mutable structures though.
        if self.arg_depth == 1:
            self.errors.append(self.error_code_calls(node.lineno, node.col_offset))
        # Check for nested functions.
        self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        """Treat ``[0] * 3`` and ``[1] + [2]`` like the list that they create."""
        if self.arg_depth == 1 and _is_list_expression(node):
            self.errors.append(self.error_code_calls(node.lineno, node.col_offset))
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        # `list[int]()` creates the same as `list()`
        func = node.func.value if isinstance(node.func, ast.Subscript) else node.func
        call_path = ".".join(compose_call_path(func))
        if call_path in B006_MUTABLE_CALLS:
            self.errors.append(self.error_code_calls(node.lineno, node.col_offset))
            self.generic_visit(node)
            return

        if call_path in B008_IMMUTABLE_CALLS:
            self.generic_visit(node)
            return

        head, separator, tail = call_path.partition(".")
        if head not in self.imported_names:
            extended_call_paths = {call_path}
        elif (qualified_name := self.imported_names[head]) is None:
            extended_call_paths = set()
        else:
            resolved_call_path = qualified_name
            if separator:
                resolved_call_path = f"{resolved_call_path}.{tail}"
            extended_call_paths = {call_path, resolved_call_path}
            # A module named ``tuple`` is not the builtin function. Match only
            # qualified entries of the built-in list against resolved imports.
            if "." in resolved_call_path and resolved_call_path in B008_IMMUTABLE_CALLS:
                self.generic_visit(node)
                return

        if extended_call_paths & self.b008_b039_extend_immutable_calls:
            self.generic_visit(node)
            return

        # Check if function call is actually a float infinity/NaN literal
        if call_path == "float" and len(node.args) == 1:
            try:
                value = float(ast.literal_eval(node.args[0]))
            except Exception:
                pass
            else:
                if math.isfinite(value):
                    self.errors.append(
                        self.error_code_literals(node.lineno, node.col_offset)
                    )
        else:
            self.errors.append(self.error_code_literals(node.lineno, node.col_offset))

        # Check for nested functions.
        self.generic_visit(node)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        if isinstance(node.target, ast.Name) and node.target.id in self.imported_names:
            self.imported_names[node.target.id] = None
        self.visit(node.target)
        self._visit_result(node.value)

    def visit_IfExp(self, node: ast.IfExp) -> None:  # noqa: B906
        self.visit(node.test)
        self._visit_result(node.body)
        self._visit_result(node.orelse)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:  # noqa: B906
        # An empty literal before the last operand of `or` is never the result,
        # so only the last operand counts.
        for value in node.values[:-1]:
            self.visit(value)
        self._visit_result(node.values[-1])

    def _visit_result(self, node: ast.expr) -> None:
        """Visit an expression whose value can become the default itself."""
        self.arg_depth -= 1
        self.visit(node)
        self.arg_depth += 1

    def visit_Lambda(self, node: ast.Lambda) -> None:  # noqa: B906
        self.lambda_ids.add(id(node))
        # The lambda's own defaults are top-level defaults of the lambda,
        # however deeply the lambda itself is nested in another default,
        # so a mutable literal there is a B006 like in a function.
        outer_depth = self.arg_depth
        self.arg_depth = 0
        self.visit(node.args.defaults)
        self.visit(
            [default for default in node.args.kw_defaults if default is not None]
        )
        self.arg_depth = outer_depth

    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self.visit(node.generators[0].iter)

    def visit(self, node: ast.AST | list[Any] | None) -> None:
        """Like super-visit but supports iteration over lists."""
        self.arg_depth += 1
        if isinstance(node, list):
            for elem in node:
                if elem is not None:
                    super().visit(elem)
        elif node is not None:
            super().visit(node)
        self.arg_depth -= 1


class B020NameFinder(NameFinder):
    """Ignore names defined within the local scope of a comprehension."""

    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self._visit_generators(node.generators)

    def visit_ListComp(self, node: ast.ListComp) -> None:
        self._visit_generators(node.generators)

    def visit_SetComp(self, node: ast.SetComp) -> None:
        self._visit_generators(node.generators)

    def visit_DictComp(self, node: ast.DictComp) -> None:
        self._visit_generators(node.generators)

    def _visit_generators(self, generators: list[ast.comprehension]) -> None:
        # Only the first iterable is evaluated in the enclosing scope. The later
        # ones run in the comprehension's own scope, where the names bound by its
        # targets are not the enclosing ones: in
        # `for node in [c for node in nodes for c in node.children]` the second
        # `node` is the comprehension's, not the name the loop rebinds.
        self.visit(generators[0].iter)
        inner = type(self)()
        inner.visit([generator.iter for generator in generators[1:]])
        bound = {
            name
            for generator in generators
            for name in names_from_assignments(generator.target)
        }
        self._merge_unbound(inner, bound)

    def _merge_unbound(self, inner: Self, bound: set[str]) -> None:
        for name, nodes in inner.names.items():
            if name not in bound:
                self.names.setdefault(name, []).extend(nodes)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        # Default values are evaluated in the enclosing scope. The parameters, and
        # any name the body assigns with `:=`, are local to the body.
        self.visit(list(_scope_header_nodes(node)))
        inner = type(self)()
        inner.visit(node.body)
        bound = _function_arg_names(node.args)
        bound.update(_module_bound_names(ast.Expr(node.body)))
        self._merge_unbound(inner, bound)


@define
class B020AttributeFinder(B020NameFinder):
    """Dotted attribute paths, under the scope rules B020NameFinder uses for names.

    Collecting the paths with a plain `ast.walk` would ignore lexical scope: in
    `for obj.value in [obj.value for obj in objects]` the two `obj` bindings are
    different objects, and the comprehension-local one must not be matched
    against the loop target.
    """

    paths: set[str] = field(factory=set)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        path = _dotted_name(node)
        if path is not None:
            self.paths.add(path)
        self.generic_visit(node)

    def _merge_unbound(self, inner: Self, bound: set[str]) -> None:
        super()._merge_unbound(inner, bound)
        self.paths.update(
            path for path in inner.paths if path.split(".", 1)[0] not in bound
        )


B005_METHODS = {"lstrip", "rstrip", "strip"}

# Note: these are also used by B039
B006_MUTABLE_LITERALS = ("Dict", "List", "Set")
B006_MUTABLE_COMPREHENSIONS = ("ListComp", "DictComp", "SetComp")
B006_MUTABLE_CALLS = {
    "Counter",
    "OrderedDict",
    "bytearray",
    "collections.Counter",
    "collections.OrderedDict",
    "collections.defaultdict",
    "collections.deque",
    "defaultdict",
    "deque",
    "dict",
    "list",
    "set",
}
# Note: these are also used by B039
B008_IMMUTABLE_CALLS = {
    "tuple",
    "frozenset",
    "types.MappingProxyType",
    "MappingProxyType",
    "re.compile",
    "operator.attrgetter",
    "operator.itemgetter",
    "operator.methodcaller",
    "attrgetter",
    "itemgetter",
    "methodcaller",
}
B014_REDUNDANT_EXCEPTIONS = {
    "OSError": {
        # All of these are actually aliases of OSError since Python 3.3
        "IOError",
        "EnvironmentError",
        "WindowsError",
        "mmap.error",
        "os.error",
        "resource.error",
        "socket.error",
        "select.error",
        # and these are subclasses of it
        "io.UnsupportedOperation",
        "shutil.Error",
        "signal.ItimerError",
        "smtplib.SMTPException",
        "socket.gaierror",
        "socket.herror",
        "socket.timeout",
        "ssl.SSLError",
        "urllib.error.HTTPError",
        "urllib.error.URLError",
    },
    "ValueError": {
        "binascii.Error",
        "io.UnsupportedOperation",
        "ipaddress.AddressValueError",
        "ipaddress.NetmaskValueError",
        "json.JSONDecodeError",
        "json.decoder.JSONDecodeError",
        "statistics.StatisticsError",
        "tomllib.TOMLDecodeError",
    },
    "AttributeError": {"dataclasses.FrozenInstanceError"},
    "ConnectionResetError": {"http.client.RemoteDisconnected"},
    "EOFError": {"asyncio.IncompleteReadError"},
    "ImportError": {"zipimport.ZipImportError"},
    "KeyError": {"zoneinfo.ZoneInfoNotFoundError"},
    "ModuleNotFoundError": {"importlib.metadata.PackageNotFoundError"},
    "RuntimeError": {
        "concurrent.futures.BrokenExecutor",
        "threading.BrokenBarrierError",
    },
    "ZeroDivisionError": {"decimal.DivisionByZero"},
}
# A name listed above is just as redundant next to a builtin base of its key,
# as in `except (Exception, json.JSONDecodeError):`.
for _primary, _covered in tuple(B014_REDUNDANT_EXCEPTIONS.items()):
    for _base in getattr(builtins, _primary).__mro__[1:-2]:
        B014_REDUNDANT_EXCEPTIONS.setdefault(_base.__name__, set()).update(_covered)
# Expressions in an `except` clause whose value is only known at runtime.
B030_RUNTIME_HANDLERS = (
    ast.Call,
    ast.Starred,
    ast.Subscript,
    ast.IfExp,
    ast.NamedExpr,
    ast.Await,
)
# The parameters of `str.find()`. None stands for `**kwargs`, which may hold them.
B048_PARAMETERS = {"sub", "start", "end", None}
# Expressions that are neither a string nor a number.
B048_OTHER_ARGUMENTS = (
    ast.Dict,
    ast.DictComp,
    ast.GeneratorExp,
    ast.Lambda,
    ast.List,
    ast.ListComp,
    ast.Set,
    ast.SetComp,
    ast.Tuple,
)
# Objects whose `__isabstractmethod__` is read-only, so `@abstractmethod` can't be
# applied on top of them (B049).
B049_DESCRIPTORS = {"property", "classmethod", "staticmethod"}
B049_PROPERTY_ACCESSORS = {"setter", "getter", "deleter"}
B902_IMPLICIT_CLASSMETHODS = {"__new__", "__init_subclass__", "__class_getitem__"}
B902_METACLASS_BASES = {"type", "ABCMeta", "EnumMeta", "EnumType"}
B902_SELF = ["self"]  # it's a list because the first is preferred
B902_CLS = ["cls", "klass"]  # ditto.
B902_METACLS = ["metacls", "metaclass", "typ", "mcs", "mcls"]  # ditto.


class error(NamedTuple):
    lineno: int
    col: int
    message: str
    type: type
    vars: tuple[object, ...]


class Error:
    def __init__(self, message: str) -> None:
        self.message = message

    def __call__(self, lineno: int, col: int, vars: tuple[object, ...] = ()) -> error:
        return error(lineno, col, self.message, BugBearChecker, vars=vars)


error_codes = {
    # note: bare except* is a syntax error, so B001 does not need to handle it
    "B001": Error(
        message=(
            "B001 Do not use bare `except:`, it also catches unexpected "
            "events like memory errors, interrupts, system exit, and so on.  "
            "Prefer excepting specific exceptions  If you're sure what you're "
            "doing, be explicit and write `except BaseException:`."
        )
    ),
    "B002": Error(
        message=(
            "B002 Python does not support the unary prefix increment. Writing "
            "++n is equivalent to +(+(n)), which equals n. You meant n += 1."
        )
    ),
    "B003": Error(
        message=(
            "B003 Assigning to `os.environ` doesn't clear the environment. "
            "Subprocesses are going to see outdated variables, in disagreement "
            "with the current process. Use `os.environ.clear()` or the `env=` "
            "argument to Popen."
        )
    ),
    "B004": Error(
        message=(
            "B004 Using `hasattr(x, '__call__')` to test if `x` is callable "
            "is unreliable. If `x` implements custom `__getattr__` or its "
            "`__call__` is itself not callable, you might get misleading "
            "results. Use `callable(x)` for consistent results."
        )
    ),
    "B005": Error(
        message=(
            "B005 Using .strip() with a multi-character string that repeats "
            "characters is misleading the reader. It looks like stripping a "
            "substring, but the argument is treated as a set of characters. "
            "Move your character set to a constant if this is deliberate. Use "
            ".replace(), .removeprefix(), .removesuffix(), or regular "
            "expressions to remove string fragments."
        )
    ),
    "B006": Error(
        message=(
            "B006 Do not use mutable data structures for argument defaults.  They "
            "are created during function definition time. All calls to the function "
            "reuse this one instance of that data structure, persisting changes "
            "between them."
        )
    ),
    "B007": Error(
        message=(
            "B007 Loop control variable {!r} not used within the loop body. "
            "If this is intended, start the name with an underscore."
        )
    ),
    "B008": Error(
        message=(
            "B008 Do not perform function calls in argument defaults.  The call is "
            "performed only once at function definition time. All calls to your "
            "function will reuse the result of that definition-time function call.  If "
            "this is intended, assign the function call to a module-level variable and "
            "use that variable as a default value."
        )
    ),
    "B009": Error(
        message=(
            "B009 Do not call getattr with a constant attribute value, "
            "it is not any safer than normal property access."
        )
    ),
    "B010": Error(
        message=(
            "B010 Do not call setattr with a constant attribute value, "
            "it is not any safer than normal property access."
        )
    ),
    "B011": Error(
        message=(
            "B011 Do not call assert False since python -O removes these calls. "
            "Instead callers should raise AssertionError()."
        )
    ),
    "B012": Error(
        message=(
            "B012 return/continue/break inside finally blocks cause exceptions "
            "to be silenced. Exceptions should be silenced in except{0} blocks. Control "
            "statements can be moved outside the finally block."
        )
    ),
    "B013": Error(
        message=(
            "B013 A length-one tuple literal is redundant.  "
            "Write `except{1} {0}:` instead of `except{1} ({0},):`."
        )
    ),
    "B014": Error(
        message=(
            "B014 Redundant exception types in `except{3} ({0}){1}:`.  "
            "Write `except{3} {2}{1}:`, which catches exactly the same exceptions."
        )
    ),
    "B015": Error(
        message=(
            "B015 Result of comparison is not used. This line doesn't do "
            "anything. Did you intend to prepend it with assert?"
        )
    ),
    "B016": Error(
        message=(
            "B016 Cannot raise a literal. Did you intend to return it or raise "
            "an Exception?"
        )
    ),
    "B017": Error(
        message=(
            "B017 `assertRaises(Exception)` and `pytest.raises(Exception)` should "
            "be considered evil. They can lead to your test passing even if the "
            "code being tested is never executed due to a typo. Assert for a more "
            "specific exception (builtin or custom), or use `assertRaisesRegex` "
            "(if using `assertRaises`), or add a `match` or `check` filter (if "
            "using `pytest.raises`), or use the context manager form with a target."
        )
    ),
    "B018": Error(
        message=(
            "B018 Found useless {} expression. Consider either assigning it to a "
            "variable or removing it."
        )
    ),
    "B019": Error(
        message=(
            "B019 Use of `functools.lru_cache`, `functools.cache` or "
            "`async_lru.alru_cache` on methods can lead to memory leaks. The cache "
            "may retain instance references, preventing garbage collection."
        )
    ),
    "B020": Error(
        message=(
            "B020 Found for loop that reassigns the iterable it is iterating "
            + "with each iterable value."
        )
    ),
    "B021": Error(
        message=(
            "B021 f-string used as docstring. "
            "This will be interpreted by python as a joined string rather than a docstring."
        )
    ),
    "B022": Error(
        message=(
            "B022 No arguments passed to `contextlib.suppress`. "
            "No exceptions will be suppressed and therefore this "
            "context manager is redundant."
        )
    ),
    "B023": Error(message="B023 Function definition does not bind loop variable {!r}."),
    "B024": Error(
        message=(
            "B024 {} is an abstract base class, but none of the methods it defines are"
            " abstract. This is not necessarily an error, but you might have forgotten to"
            " add the @abstractmethod decorator, potentially in conjunction with"
            " @classmethod, @property and/or @staticmethod."
        )
    ),
    "B025": Error(
        message=(
            "B025 Exception `{0}` has been caught multiple times. Only the first"
            " except{1} {0} will be considered and all other except{1} {0} catches can be"
            " safely removed."
        )
    ),
    "B026": Error(
        message=(
            "B026 Star-arg unpacking after a keyword argument is strongly discouraged, "
            "because it only works when the keyword parameter is declared after all "
            "parameters supplied by the unpacked sequence, and this change of ordering can "
            "surprise and mislead readers."
        )
    ),
    "B027": Error(
        message=(
            "B027 {} is an empty method in an abstract base class, but has no abstract"
            " decorator. Consider adding @abstractmethod."
        )
    ),
    "B028": Error(
        message=(
            "B028 No explicit stacklevel argument found. The warn method from the"
            " warnings module uses a stacklevel of 1 by default. This will only show a"
            " stack trace for the line on which the warn method is called."
            " It is therefore recommended to use a stacklevel of 2 or"
            " greater to provide more information to the user."
        )
    ),
    "B029": Error(
        message=(
            "B029 Using `except{0} ():` with an empty tuple does not handle/catch "
            "anything. Add exceptions to handle."
        )
    ),
    "B030": Error(
        message="B030 Except handlers should only be names of exception classes"
    ),
    "B031": Error(
        message=(
            "B031 Using the generator returned from `itertools.groupby()` more than once"
            " will do nothing on the second usage. Save the result to a list, if the"
            " result is needed multiple times."
        )
    ),
    "B032": Error(
        message=(
            "B032 Possible unintentional type annotation (using `:`). Did you mean to"
            " assign (using `=`)?"
        )
    ),
    "B033": Error(
        message=(
            "B033 Set should not contain duplicate item {}. Duplicate items will be"
            " replaced with a single item at runtime."
        )
    ),
    "B034": Error(
        message=(
            "B034 {} should pass `{}` and `flags` as keyword arguments to avoid confusion"
            " due to unintuitive argument positions."
        )
    ),
    "B035": Error(message="B035 Static key in dict comprehension {!r}."),
    "B036": Error(
        message="B036 Don't except `BaseException` unless you plan to re-raise it."
    ),
    "B037": Error(
        message="B037 Class `__init__` methods must not return or yield any values."
    ),
    "B039": Error(
        message=(
            "B039 ContextVar with mutable literal or function call as default. "
            "This is only evaluated once, and all subsequent calls to `.get()` "
            "will return the same instance of the default."
        )
    ),
    "B040": Error(
        message="B040 Exception with added note not used. Did you forget to raise it?"
    ),
    "B041": Error(message=("B041 Repeated key-value pair in dictionary literal.")),
    "B042": Error(
        message=(
            "B042 Exception class with `__init__` should pass its args, and only "
            "those, to `super().__init__()` to work in edge cases of `pickle` and "
            "`copy.copy()`. "
            "It should also not take any kwargs."
        )
    ),
    "B043": Error(
        message=(
            "B043 Do not call delattr with a constant attribute value, "
            "it is not any safer than normal property access."
        )
    ),
    "B044": Error(message="B044 `assert <{0}>` is always true. Did you forget {1}?"),
    "B045": Error(
        message=(
            "B045 Loop control variable {} overrides a variable in an enclosing loop. "
            "Use a different name for the inner loop variable."
        )
    ),
    "B046": Error(
        message=(
            "B046 Mutable value passed to `dict.fromkeys()`. The same object is "
            "shared by every key, so changing it for one key changes it for all of "
            "them. Use a dict comprehension instead, e.g. `{{key: [] for key in keys}}`."
        )
    ),
    "B047": Error(
        message=(
            "B047 `{0}` is never caught by this handler, since the earlier "
            "`except{2} {1}` already catches it. Reorder the handlers or remove "
            "the unreachable one."
        )
    ),
    "B048": Error(
        message=(
            "B048 Using the result of `.find()`/`.rfind()` as a boolean is "
            "misleading: it returns -1 (truthy) when the substring is missing and "
            "0 (falsy) when it is found at the start. Compare the returned index "
            "explicitly instead."
        )
    ),
    "B049": Error(
        message=(
            "B049 `@abstractmethod` is applied to the result of `@{0}`, which raises "
            "`AttributeError`. `@abstractmethod` must be the innermost decorator, "
            "listed after `@{0}`."
        )
    ),
    "B050": Error(
        message=(
            "B050 Union should not contain duplicate type {}. Duplicate types "
            "will be replaced with a single type at runtime."
        )
    ),
    # Warnings disabled by default.
    "B901": Error(
        message=(
            "B901 Using `yield` together with `return x`. Use native "
            "`async def` coroutines or put a `# noqa` comment on this "
            "line if this was intentional."
        )
    ),
    "B902": Error(
        message=(
            "B902 Invalid first argument {} used for {} method. Use the "
            "canonical first argument name in methods, i.e. {}."
        )
    ),
    "B903": Error(
        message=(
            "B903 Data class should either be immutable or use __slots__ to "
            "save memory. Use collections.namedtuple to generate an immutable "
            "class, or enumerate the attributes in a __slots__ declaration in "
            "the class to leave attributes mutable."
        )
    ),
    "B904": Error(
        message=(
            "B904 Within an `except{0}` clause, raise exceptions with `raise ... from err` or"
            " `raise ... from None` to distinguish them from errors in exception handling. "
            " See https://docs.python.org/3/tutorial/errors.html#exception-chaining for"
            " details."
        )
    ),
    "B905": Error(message="B905 `zip()` without an explicit `strict=` parameter."),
    "B906": Error(
        message=(
            "B906 `visit_` function with no further calls to a visit function, which might"
            " prevent the `ast` visitor from properly visiting all nodes."
            " Consider adding a call to `self.generic_visit(node)`."
        )
    ),
    "B907": Error(
        message=(
            "B907 {!r} is manually surrounded by quotes, consider using the `!r` conversion"
            " flag."
        )
    ),
    "B908": Error(
        message=(
            "B908 assertRaises-type context should not contain more than one top-level"
            " statement."
        )
    ),
    "B909": Error(
        message=(
            "B909 editing a loop's mutable iterable often leads to unexpected results/bugs"
        )
    ),
    "B910": Error(
        message="B910 Use Counter() instead of defaultdict(int) to avoid excessive memory use"
    ),
    "B911": Error(
        message="B911 `itertools.batched()` without an explicit `strict=` parameter."
    ),
    "B912": Error(message="B912 `map()` without an explicit `strict=` parameter."),
    "B913": Error(
        message=(
            "B913 `zip()` values are discarded by unused `_` targets. "
            "If those iterables intentionally control loop length, use named "
            "variables; otherwise remove the arguments and targets."
        )
    ),
    "B914": Error(
        message=(
            "B914 Implicit string concatenation inside brackets. Is a comma missing? "
            "Join the strings with `+`, or wrap them in parentheses if this is intended."
        )
    ),
    "B915": Error(
        message=(
            "B915 Repeated mutable element in a list or tuple. "
            "Use a comprehension to create independent elements."
        )
    ),
    "B916": Error(
        message=(
            "B916 Mutable value assigned to module constant `{}`. "
            "Consider `{}`, or use a non-constant name."
        )
    ),
    "B917": Error(
        message=(
            "B917 `re.match` implicitly anchors the pattern at the start of the "
            "string. Did you mean `re.search` (search anywhere) or `re.fullmatch` "
            "(match the whole string)?"
        )
    ),
    "B918": Error(message="B918 Loop variable `{}` used after the loop."),
    "B950": Error(message="B950 line too long ({} > {} characters)"),
}


disabled_by_default = [
    "B901",
    "B902",
    "B903",
    "B904",
    "B905",
    "B906",
    "B908",
    "B909",
    "B910",
    "B911",
    "B912",
    "B913",
    "B914",
    "B915",
    "B916",
    "B917",
    "B918",
    "B950",
]
