"""Bounded arithmetic with explicit AST operations."""

import ast
import math
import operator

from pydantic import Field

from aether_mcp.tools.registry import Arguments


class Expression(Arguments):
    expression: str = Field(max_length=512, min_length=1)


def arithmetic(node: ast.expr) -> float:
    match node:
        case ast.Constant(value=n) if isinstance(n, (int, float)) and not isinstance(
            n, bool
        ):
            value = float(n)
        case ast.UnaryOp(op=ast.USub(), operand=child):
            value = -arithmetic(child)
        case ast.BinOp(left=a, op=op, right=b):
            operations = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
            }
            if type(op) not in operations:
                raise ValueError("Unsupported operator")
            value = operations[type(op)](arithmetic(a), arithmetic(b))
        case _:
            raise ValueError("Unsupported expression")
    if not math.isfinite(value):
        raise ValueError("Nonfinite result")
    return value


async def evaluate(args: Expression) -> float:
    """Calculate finite arithmetic using addition, subtraction, products and division."""
    try:
        tree = ast.parse(args.expression, mode="eval")
        if sum(1 for _ in ast.walk(tree)) > 128:
            raise ValueError("Too many operations")
        return arithmetic(tree.body)
    except (SyntaxError, ArithmeticError) as error:
        raise ValueError("Invalid expression") from error
