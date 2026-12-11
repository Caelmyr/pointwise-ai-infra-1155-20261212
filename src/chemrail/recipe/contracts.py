from dataclasses import dataclass
from fractions import Fraction

from ..contrast.contracts import Signal, scalar
from ..failures import LabFault, checked_list, required
from ..stock.contracts import tag


@dataclass(frozen=True)
class Part:
    stock: str
    share: Fraction

    @classmethod
    def from_body(cls, data):
        share = scalar(required(data, 'share'), 'share')
        if not 0 < share <= 1:
            raise LabFault('input', 'share must be positive and at most one')
        return cls(
            stock=tag(required(data, 'stock'), 'stock'),
            share=share,
        )

    def report(self):
        return {
            'stock': self.stock,
            'share': str(self.share),
        }


@dataclass(frozen=True)
class Formula:
    lab: str
    name: str
    target: Signal
    parts: tuple

    @classmethod
    def from_body(cls, lab, data, manual=True):
        if manual:
            rows = checked_list(required(data, 'parts'), 'parts', 1, 2)
            parts = tuple(Part.from_body(row) for row in rows)
        else:
            parts = ()
        if len({part.stock for part in parts}) != len(parts):
            raise LabFault('input', 'recipe sockets require distinct cartridges')
        if manual and sum(part.share for part in parts) != 1:
            raise LabFault('input', 'recipe shares must sum to one')
        return cls(
            lab,
            tag(required(data, 'plan'), 'plan'),
            Signal.from_body(required(data, 'target')),
            parts,
        )

    def report(self):
        return {
            'lab': self.lab,
            'plan': self.name,
            'target': self.target.report(),
            'parts': [
                {'socket': index, **part.report()}
                for index, part in enumerate(self.parts)
            ],
        }
