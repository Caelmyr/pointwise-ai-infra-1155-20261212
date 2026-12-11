from dataclasses import dataclass

from ..failures import LabFault, required, whole
from ..stock.contracts import tag


@dataclass(frozen=True)
class Draw:
    request: str
    volume: int

    @classmethod
    def from_body(cls, body):
        return cls(
            request=tag(required(body, 'request'), 'request'),
            volume=whole(required(body, 'volume'), 'volume', 1, 10**6),
        )


@dataclass(frozen=True)
class Stroke:
    socket: int
    stock: str
    amount: int
    start: int

    @property
    def stop(self):
        return self.start + self.amount

    def report(self):
        return {
            'socket': self.socket,
            'stock': self.stock,
            'amount': self.amount,
            'start': self.start,
            'stop': self.stop,
        }


def strokes(formula, volume, readings):
    """Split one whole dose into exact integer per-head amounts.

    The dose is always measured against the actual accumulated readings, so a
    dial swap that left a reading between two marks only changes where the next
    stroke starts, never how much material is taken.
    """
    proposals = []
    for socket, part in enumerate(formula.parts):
        quantity = volume * part.share
        if quantity.denominator != 1:
            raise LabFault(
                'part-volume',
                f'head {socket} would need a non-integral amount for this volume',
            )
        amount = quantity.numerator
        if amount <= 0:
            raise LabFault(
                'part-volume',
                f'head {socket} would move no material for this volume',
            )
        proposals.append(Stroke(
            socket=socket,
            stock=part.stock,
            amount=amount,
            start=readings[socket],
        ))
    return proposals
