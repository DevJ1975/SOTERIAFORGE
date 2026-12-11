"""How a player appears on the cross-company boards: first initial and last name."""

import pytest

from apps.arcade.names import board_name


@pytest.mark.parametrize(
    ("display_name", "shown"),
    [
        ("Jamie Lee", "J. Lee"),
        ("  jamie   lee ", "J. Lee"),
        ("Ana María de la Cruz", "A. Cruz"),
        ("Robert Smith Jr.", "R. Smith"),
        ("Mary-Kate O'Neil", "M. O'Neil"),
        ("Lee, Jamie", "J. Lee"),
        ("Robert Smith, Jr.", "R. Smith"),
        ("Prince", "P."),
        ("", ""),
        ("jamie@example.com", ""),
        ("Deleted user", ""),
        ("123 456", ""),
    ],
)
def test_board_name(display_name, shown):
    assert board_name(display_name) == shown


def test_long_names_are_cut():
    assert len(board_name("A " + "B" * 80)) == 40
