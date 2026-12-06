"""Extra semantic regression tests for identity-style benchmark blocks."""
from src.parser import parse_block
from src.equivalence import check_equivalent


def test_add_zero_is_equivalent_to_input():
    original = parse_block("y = ADD x, 0")
    replacement = parse_block("y = ADD x, 0")
    assert check_equivalent(original, replacement).is_equivalent


def test_xor_zero_is_equivalent_to_input():
    original = parse_block("y = XOR x, 0")
    replacement = parse_block("y = ADD x, 0")
    assert check_equivalent(original, replacement).is_equivalent


def test_or_zero_is_equivalent_to_input():
    original = parse_block("y = OR x, 0")
    replacement = parse_block("y = ADD x, 0")
    assert check_equivalent(original, replacement).is_equivalent


def test_subtract_zero_is_equivalent_to_input():
    original = parse_block("y = SUB x, 0")
    replacement = parse_block("y = ADD x, 0")
    assert check_equivalent(original, replacement).is_equivalent


def test_double_not_is_equivalent_to_input():
    original = parse_block("t0 = NOT x\ny = NOT t0")
    replacement = parse_block("y = ADD x, 0")
    assert check_equivalent(original, replacement).is_equivalent
