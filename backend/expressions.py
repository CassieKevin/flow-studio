"""受限表达式求值：仅支持字面量、记录字段、算术/比较/布尔运算和白名单函数。"""
from __future__ import annotations

import ast
import math
from typing import Any, Dict


class ExpressionError(Exception):
    pass


_ALLOWED_FUNCS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "len": len,
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "sqrt": math.sqrt,
    "floor": math.floor,
    "ceil": math.ceil,
}

_ALLOWED_CONSTANTS = {
    "True": True,
    "False": False,
    "None": None,
    "pi": math.pi,
    "e": math.e,
}

_BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.FloorDiv: lambda a, b: a // b,
    ast.Mod: lambda a, b: a % b,
    ast.Pow: lambda a, b: a ** b,
}

_CMPOPS = {
    ast.Eq: lambda a, b: a == b,
    ast.NotEq: lambda a, b: a != b,
    ast.Lt: lambda a, b: a < b,
    ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b,
    ast.GtE: lambda a, b: a >= b,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}


def _eval(node: ast.AST, record: Dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval(node.body, record)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in record:
            return record[node.id]
        if node.id in _ALLOWED_CONSTANTS:
            return _ALLOWED_CONSTANTS[node.id]
        raise ExpressionError("未知变量: %s" % node.id)
    if isinstance(node, ast.List):
        return [_eval(el, record) for el in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_eval(el, record) for el in node.elts)
    if isinstance(node, ast.Dict):
        return {
            _eval(key, record): _eval(value, record)
            for key, value in zip(node.keys, node.values)
        }
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval(node.left, record), _eval(node.right, record))
    if isinstance(node, ast.UnaryOp):
        operand = _eval(node.operand, record)
        if isinstance(node.op, ast.USub):
            return -operand
        if isinstance(node.op, ast.UAdd):
            return +operand
        if isinstance(node.op, ast.Not):
            return not operand
    if isinstance(node, ast.BoolOp):
        values = [_eval(value, record) for value in node.values]
        if isinstance(node.op, ast.And):
            result = True
            for value in values:
                result = value
                if not value:
                    return value
            return result
        for value in values:
            if value:
                return value
        return values[-1]
    if isinstance(node, ast.Compare):
        left = _eval(node.left, record)
        for op, comparator in zip(node.ops, node.comparators):
            right = _eval(comparator, record)
            check = _CMPOPS.get(type(op))
            if check is None:
                raise ExpressionError("不支持的比较运算")
            if not check(left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.IfExp):
        condition = _eval(node.test, record)
        return _eval(node.body, record) if condition else _eval(node.orelse, record)
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
            raise ExpressionError("仅支持白名单函数")
        args = [_eval(arg, record) for arg in node.args]
        kwargs = {keyword.arg: _eval(keyword.value, record) for keyword in node.keywords}
        return _ALLOWED_FUNCS[node.func.id](*args, **kwargs)
    raise ExpressionError("不支持的表达式语法: %s" % type(node).__name__)


def evaluate(expression: str, record: Dict[str, Any]) -> Any:
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError("表达式语法错误: %s" % exc.msg)
    return _eval(tree, record)


def validate_expression(expression: str) -> None:
    """语法层面预校验，运行时字段错误留待执行阶段暴露。"""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError("表达式语法错误: %s" % exc.msg)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            raise ExpressionError("禁止属性访问")
        if isinstance(node, (ast.Lambda, ast.Import, ast.ImportFrom)):
            raise ExpressionError("禁止 lambda 与 import")
