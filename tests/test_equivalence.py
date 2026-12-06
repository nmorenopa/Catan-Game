from game.equivalence import quotient


def test_quotient_by_residue_mod_3():
    classes = quotient(range(10), key=lambda x: x % 3)
    assert classes == {
        0: frozenset({0, 3, 6, 9}),
        1: frozenset({1, 4, 7}),
        2: frozenset({2, 5, 8}),
    }


def test_classes_form_a_partition():
    elements = range(-20, 21)
    classes = quotient(elements, key=abs).values()
    # They cover the set, and the sizes add up to |X|, so no two classes overlap.
    assert frozenset().union(*classes) == frozenset(elements)
    assert sum(len(c) for c in classes) == len(elements)


def test_quotient_of_the_empty_set_is_empty():
    assert quotient([], key=lambda x: x) == {}
