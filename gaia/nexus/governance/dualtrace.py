"""Four independently ticketed traversal lanes with pair-local opposition."""
from dataclasses import dataclass
from typing import Sequence, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class LanePlan:
    lane_id: int
    ticket_id: str
    opposes_ticket_id: str
    order: str
    items: tuple[T, ...]


def build_four_lanes(items: Sequence[T], ticket_prefix: str = "nexus") -> tuple[LanePlan, ...]:
    source = tuple(items)
    if not source:
        raise ValueError("items must not be empty")
    forward, reverse = source, tuple(reversed(source))
    tickets = (f"{ticket_prefix}-A", f"{ticket_prefix}-A-shadow",
               f"{ticket_prefix}-B", f"{ticket_prefix}-B-shadow")
    return (
        LanePlan(1, tickets[0], tickets[1], "1234", forward),
        LanePlan(2, tickets[1], tickets[0], "4321", reverse),
        LanePlan(3, tickets[2], tickets[3], "4321", reverse),
        LanePlan(4, tickets[3], tickets[2], "1234", forward),
    )


def verify_opposing_pair(left: LanePlan, right: LanePlan) -> bool:
    """Verify ticket linkage and exact opposing order without mutating either lane."""
    return (left.ticket_id == right.opposes_ticket_id
            and right.ticket_id == left.opposes_ticket_id
            and left.items == tuple(reversed(right.items)))
