"""Symplectic kick-drift-kick integrator for separable Hamiltonians."""
from dataclasses import dataclass
import math
from typing import Callable, Sequence

Vector = tuple[float, ...]
Gradient = Callable[[Vector], Sequence[float]]


@dataclass(frozen=True)
class PhaseState:
    q: Vector
    p: Vector


def _vector(values: Sequence[float], name: str) -> Vector:
    result = tuple(float(value) for value in values)
    if not result or not all(math.isfinite(value) for value in result):
        raise ValueError(f"{name} must be a non-empty finite vector")
    return result


def kick_drift_kick(state: PhaseState, step_size: float,
                    grad_potential: Gradient,
                    inverse_mass: Sequence[float] | float = 1.0) -> PhaseState:
    """Advance one KDK step for H(q,p)=1/2 p^T M^-1 p + V(q).

    inverse_mass is a positive scalar or positive diagonal vector.
    """
    q, p = _vector(state.q, "q"), _vector(state.p, "p")
    h = float(step_size)
    if len(q) != len(p):
        raise ValueError("q and p dimensions must match")
    if not math.isfinite(h):
        raise ValueError("step_size must be finite")
    if isinstance(inverse_mass, (int, float)):
        inv_m = (float(inverse_mass),) * len(q)
    else:
        inv_m = _vector(inverse_mass, "inverse_mass")
    if len(inv_m) != len(q) or any(value <= 0 for value in inv_m):
        raise ValueError("inverse_mass must be positive and match q dimension")
    g0 = _vector(grad_potential(q), "gradient")
    if len(g0) != len(q):
        raise ValueError("gradient dimension must match q")
    p_half = tuple(pi - 0.5 * h * gi for pi, gi in zip(p, g0))
    q_next = tuple(qi + h * mi * pi for qi, mi, pi in zip(q, inv_m, p_half))
    g1 = _vector(grad_potential(q_next), "gradient")
    if len(g1) != len(q):
        raise ValueError("gradient dimension must match q")
    p_next = tuple(pi - 0.5 * h * gi for pi, gi in zip(p_half, g1))
    return PhaseState(q=q_next, p=p_next)
