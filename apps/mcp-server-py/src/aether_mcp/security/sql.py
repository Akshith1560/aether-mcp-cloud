"""Validate the PostgreSQL parse tree against an explicit reporting subset."""

from pglast import ast, parse_sql
from pglast.parser import ParseError

type Tables = frozenset[tuple[str, str]]
_ALLOWED = (
    ast.SelectStmt,
    ast.ResTarget,
    ast.ColumnRef,
    ast.String,
    ast.Integer,
    ast.Float,
    ast.Boolean,
    ast.A_Const,
    ast.A_Star,
    ast.RangeVar,
    ast.Alias,
    ast.SortBy,
    ast.ParamRef,
    ast.A_Expr,
    ast.BoolExpr,
    ast.NullTest,
    ast.BooleanTest,
    ast.FuncCall,
    ast.JoinExpr,
    ast.RangeSubselect,
    ast.SubLink,
)
_FUNCTIONS = {"count", "min", "max", "sum", "avg", "lower", "upper", "length"}
_OPERATORS = {"=", "<>", "<", ">", "<=", ">=", "+", "-", "*", "/", "%"}


class InvalidQuery(ValueError):
    def __init__(self) -> None:
        super().__init__("Expected one permitted SELECT or plain EXPLAIN SELECT")


def validate(statement: str, tables: Tables, parameter_count: int) -> bool:
    """Return whether this is a plain EXPLAIN. Never include SQL in errors."""
    if (
        not 0 < len(statement) <= 16384
        or not 0 <= parameter_count <= 64
        or "\x00" in statement
        or ";" in statement
    ):
        raise InvalidQuery()
    try:
        parsed = parse_sql(statement)
    except (ParseError, ValueError, RecursionError):
        raise InvalidQuery() from None
    if len(parsed) != 1:
        raise InvalidQuery()
    root = parsed[0].stmt
    explain = isinstance(root, ast.ExplainStmt)
    if isinstance(root, ast.ExplainStmt):
        if root.options:
            raise InvalidQuery()
        root = root.query
    if not isinstance(root, ast.SelectStmt):
        raise InvalidQuery()
    params = set()
    pending: list[object] = [root]
    while pending:
        node = pending.pop()
        if isinstance(node, tuple):
            pending.extend(node)
            continue
        if not isinstance(node, ast.Node):
            continue
        if isinstance(node, ast.SelectStmt) and not node.targetList:
            raise InvalidQuery()
        if not isinstance(node, _ALLOWED):
            raise InvalidQuery()
        if isinstance(node, ast.RangeVar) and (
            node.catalogname
            or not node.schemaname
            or not node.relname
            or (node.schemaname, node.relname) not in tables
        ):
            raise InvalidQuery()
        if isinstance(node, ast.FuncCall):
            names = node.funcname or ()
            if len(names) != 1 or names[0].sval not in _FUNCTIONS:
                raise InvalidQuery()
        if isinstance(node, ast.A_Expr):
            op = node.name or ()
            if len(op) != 1 or op[0].sval not in _OPERATORS:
                raise InvalidQuery()
        if isinstance(node, ast.SortBy) and node.useOp:
            raise InvalidQuery()
        if isinstance(node, ast.SubLink) and node.operName:
            raise InvalidQuery()
        if isinstance(node, ast.ParamRef):
            params.add(node.number)
        pending.extend(getattr(node, attr) for attr in node)
    if params != set(range(1, parameter_count + 1)):
        raise InvalidQuery()
    return explain
