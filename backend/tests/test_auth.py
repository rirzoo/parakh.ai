from parakh.auth import allowed, check_password, hash_password
from parakh.db import User


def test_a_password_checks_against_its_own_hash_only():
    stored = hash_password("correct horse")

    assert stored.startswith("scrypt$") and "correct horse" not in stored
    assert check_password("correct horse", stored)
    assert not check_password("correct hors", stored)


def test_the_same_password_hashes_differently_each_time():
    assert hash_password("same") != hash_password("same")  # a fresh salt each time


def test_allowed_companies():
    everyone = User(symbols=None)
    tcs_only = User(symbols=["TCS"])

    assert allowed(everyone, ["TCS", "INFY"])
    assert allowed(tcs_only, ["TCS"]) and allowed(tcs_only, [])
    assert not allowed(tcs_only, ["TCS", "INFY"])
