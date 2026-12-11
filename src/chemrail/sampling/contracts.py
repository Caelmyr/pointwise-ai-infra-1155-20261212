from dataclasses import dataclass

from ..failures import LabFault, checked_list, required, whole
from ..stock.contracts import tag


@dataclass(frozen=True)
class Slide:
    witness: str
    revision: int
    cartridge: str
    first: int
    second: int
    weight: int
    active: bool

    @classmethod
    def request(cls, fields):
        active = fields.get('active', True)
        if type(active) is not bool:
            raise LabFault('input', 'active must be boolean')
        weight = whole(required(fields, 'weight'), 'weight', int(active), 10**6)
        return cls(
            witness=tag(required(fields, 'witness'), 'witness'),
            revision=whole(required(fields, 'revision'), 'revision'),
            cartridge=tag(required(fields, 'stock'), 'stock'),
            first=whole(required(fields, 'first'), 'first', -10**8, 10**8),
            second=whole(required(fields, 'second'), 'second', -10**8, 10**8),
            weight=weight,
            active=active,
        )

    def report(self):
        return {
            'witness': self.witness,
            'revision': self.revision,
            'stock': self.cartridge,
            'first': self.first,
            'second': self.second,
            'weight': self.weight,
            'active': self.active,
        }


@dataclass(frozen=True)
class ScanTray:
    group: str
    slides: tuple

    @classmethod
    def request(cls, body):
        group = tag(required(body, 'group'), 'group')
        rows = checked_list(required(body, 'slides'), 'slides', 1, 128)
        slides = tuple(Slide.request(row) for row in rows)
        return cls(group, slides)

    def messages(self):
        return [slide.report() for slide in self.slides]
