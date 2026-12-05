"""Generic inverse reconstruction with independently injected operators."""
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class InverseReceipt:
    accepted: bool
    target: Any
    reconstructed: Any
    forward_result: Any
    left_inverse_checked: bool
    left_inverse_passed: bool | None
    reason: str


def verify_inverse(target: Any, inverse: Callable[[Any], Any],
                   forward: Callable[[Any], Any], *, source_sample: Any = None,
                   equality: Callable[[Any, Any], bool] = lambda a, b: a == b) -> InverseReceipt:
    """Check F(F-inverse(Y))=Y; optionally check F-inverse(F(X))=X."""
    try:
        reconstructed = inverse(target)
        forward_result = forward(reconstructed)
        right_ok = bool(equality(forward_result, target))
        left_checked = source_sample is not None
        left_ok = bool(equality(inverse(forward(source_sample)), source_sample)) if left_checked else None
        accepted = right_ok and (left_ok is not False)
        reason = "inverse identities verified" if accepted else "inverse reconstruction mismatch"
        return InverseReceipt(accepted, target, reconstructed, forward_result,
                              left_checked, left_ok, reason)
    except Exception as exc:
        return InverseReceipt(False, target, None, None, source_sample is not None,
                              False, f"verification error: {type(exc).__name__}")
