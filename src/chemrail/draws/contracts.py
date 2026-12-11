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
    proposals = []
    for socket, part in enumerate(formula.parts):
        quantity = volume * part.share
        if quantity.denominator != 1:
            raise LabFault(
                'part-volume',
                f'head {socket} would need a non-integral amount for this volume',
            )
        proposals.append(Stroke(
            socket=socket,
            stock=part.stock,
            amount=quantity.numerator,
            start=readings[socket],
        ))
    return proposals
