"""Equivalence relations given by a function.

For f: X -> Y, the relation x ~ y <=> f(x) = f(y) is an equivalence
relation on X"""

from collections.abc import Callable, Hashable, Iterable
from typing import TypeVar

T = TypeVar("T", bound=Hashable)
L = TypeVar("L", bound=Hashable)


def quotient(elements: Iterable[T], key: Callable[[T], L]) -> dict[L, frozenset[T]]:
    """Quotient set X/~ for x ~ y <=> key(x) == key(y), as {key value: class}."""
    classes: dict[L, set[T]] = {}
    for x in elements:
        classes.setdefault(key(x), set()).add(x)
    return {label: frozenset(members) for label, members in classes.items()}
