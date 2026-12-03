"""Canonical SHA-256 linked receipts; persistence belongs to the host repository."""
from dataclasses import asdict, dataclass
import hashlib
import json
from typing import Any, Iterable

GENESIS = "0" * 64


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


@dataclass(frozen=True)
class Receipt:
    sequence: int
    previous_digest: str
    payload_digest: str
    digest: str


class HashChain:
    """In-memory deterministic chain; callers must persist exported receipts durably."""
    def __init__(self) -> None:
        self._receipts: list[Receipt] = []

    @property
    def receipts(self) -> tuple[Receipt, ...]:
        return tuple(self._receipts)

    def append(self, payload: Any) -> Receipt:
        previous = self._receipts[-1].digest if self._receipts else GENESIS
        payload_digest = hashlib.sha256(canonical_bytes(payload)).hexdigest()
        body = {"sequence": len(self._receipts), "previous_digest": previous,
                "payload_digest": payload_digest}
        digest = hashlib.sha256(canonical_bytes(body)).hexdigest()
        receipt = Receipt(len(self._receipts), previous, payload_digest, digest)
        self._receipts.append(receipt)
        return receipt

    def verify(self, receipts: Iterable[Receipt] | None = None) -> bool:
        rows, previous = tuple(self._receipts if receipts is None else receipts), GENESIS
        for index, row in enumerate(rows):
            body = {"sequence": index, "previous_digest": previous,
                    "payload_digest": row.payload_digest}
            expected = hashlib.sha256(canonical_bytes(body)).hexdigest()
            if row.sequence != index or row.previous_digest != previous or row.digest != expected:
                return False
            previous = row.digest
        return True

    def export(self) -> tuple[dict[str, Any], ...]:
        return tuple(asdict(row) for row in self._receipts)
