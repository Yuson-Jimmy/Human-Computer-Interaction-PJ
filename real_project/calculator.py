"""Arithmetic operations."""


def add(left: float, right: float) -> float:
    return left + right


def divide(left: float, right: float) -> float:
    if right == 0:
        raise ValueError("right must not be zero")
    return left / right


def power(base: float, exponent: int) -> float:
    if exponent < 0:
        raise ValueError("exponent must be non-negative")
    result = 1.0
    for _ in range(exponent):
        result *= base
    return result
