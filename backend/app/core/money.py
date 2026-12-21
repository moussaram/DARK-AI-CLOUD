"""Les montants sont stockés en micro-crédits entiers (1 crédit = 1 000 000) : jamais de flottants en base."""
from decimal import ROUND_HALF_UP, Decimal

MICRO = 1_000_000


def to_micro(credits: Decimal | int | str) -> int:
    return int((Decimal(credits) * MICRO).to_integral_value(rounding=ROUND_HALF_UP))


def from_micro(micro: int | None) -> float:
    return (micro or 0) / MICRO


def ceil_div(a: int, b: int) -> int:
    return -(-a // b)


def estimate_tokens(chars: int) -> int:
    """Estimation prudente (code ≈ 3 caractères/token) utilisée pour la réservation et si le moteur ne donne pas de compteurs."""
    return max(1, ceil_div(chars, 3))
