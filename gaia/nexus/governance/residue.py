"""Exact integer factorization, Euler totient, and coprime stride helpers."""
from math import gcd
from typing import Iterator


def factorize(value: int) -> tuple[tuple[int, int], ...]:
    if isinstance(value, bool) or value < 1:
        raise ValueError("value must be a positive integer")
    n, factors, divisor = value, [], 2
    while divisor * divisor <= n:
        if n % divisor == 0:
            exponent = 0
            while n % divisor == 0:
                n //= divisor
                exponent += 1
            factors.append((divisor, exponent))
        divisor = 3 if divisor == 2 else divisor + 2
    if n > 1:
        factors.append((n, 1))
    return tuple(factors)


def euler_totient(value: int) -> int:
    if isinstance(value, bool) or value < 1:
        raise ValueError("value must be a positive integer")
    result = value
    for prime, _ in factorize(value):
        result = result // prime * (prime - 1)
    return result


def modular_stride(modulus: int, stride: int) -> Iterator[int]:
    """Yield a complete modular cycle iff stride is coprime to modulus."""
    if modulus < 1 or gcd(modulus, stride) != 1:
        raise ValueError("modulus must be positive and stride coprime to modulus")
    cursor = 0
    for _ in range(modulus):
        yield cursor
        cursor = (cursor + stride) % modulus
