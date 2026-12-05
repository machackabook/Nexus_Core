"""Five-predicate admission gate. Unknown evidence never passes."""
from dataclasses import dataclass
from enum import Enum
from typing import Mapping, Optional

REQUIRED_PREDICATES = ("authorization", "capacity", "verification",
                       "boundary", "provenance_privacy")


class AdmittanceVerdict(str, Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"


@dataclass(frozen=True)
class AdmittanceResult:
    verdict: AdmittanceVerdict
    predicates: tuple[tuple[str, Optional[bool]], ...]
    failed: tuple[str, ...]
    unknown: tuple[str, ...]


def evaluate_admittance(evidence: Mapping[str, Optional[bool]]) -> AdmittanceResult:
    """Evaluate A and C and V and B and P; missing values are unknown, not true."""
    normalized = tuple((key, evidence.get(key)) for key in REQUIRED_PREDICATES)
    failed = tuple(key for key, value in normalized if value is False)
    unknown = tuple(key for key, value in normalized if value is None)
    verdict = (AdmittanceVerdict.RED if failed else
               AdmittanceVerdict.YELLOW if unknown else AdmittanceVerdict.GREEN)
    return AdmittanceResult(verdict, normalized, failed, unknown)
