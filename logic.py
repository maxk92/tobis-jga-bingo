import random

ALL_LINES = [
    frozenset([0, 1, 2]),
    frozenset([3, 4, 5]),
    frozenset([6, 7, 8]),
    frozenset([0, 3, 6]),
    frozenset([1, 4, 7]),
    frozenset([2, 5, 8]),
    frozenset([0, 4, 8]),
    frozenset([2, 4, 6]),
    frozenset([0, 1, 2, 3, 4, 5, 6, 7, 8]),
]

LINE_LABELS = {
    frozenset([0, 1, 2]): "Erste Zeile",
    frozenset([3, 4, 5]): "Zweite Zeile",
    frozenset([6, 7, 8]): "Dritte Zeile",
    frozenset([0, 3, 6]): "Erste Spalte",
    frozenset([1, 4, 7]): "Zweite Spalte",
    frozenset([2, 5, 8]): "Dritte Spalte",
    frozenset([0, 4, 8]): "Diagonale ↘",
    frozenset([2, 4, 6]): "Diagonale ↙",
    frozenset([0, 1, 2, 3, 4, 5, 6, 7, 8]): "BINGO – Volles Feld!",
}


def assign_card(normal_fields: list[str], special_fields: list[str], is_special: bool) -> list[str]:
    if is_special:
        return special_fields[:9]
    return random.sample(normal_fields, 9)


def check_wins(checked: list[bool]) -> list[frozenset]:
    checked_set = {i for i, v in enumerate(checked) if v}
    return [line for line in ALL_LINES if line.issubset(checked_set)]
