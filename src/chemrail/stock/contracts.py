from dataclasses import dataclass
import re

from ..failures import LabFault, required, whole

ID = re.compile(r'[A-Za-z][A-Za-z0-9_-]{0,31}\Z', re.ASCII)


def tag(value, key):
    if not isinstance(value, str) or ID.fullmatch(value) is None:
        raise LabFault('input', f'{key} requires a short ASCII identifier')
    return value


@dataclass(frozen=True)
class Cartridge:
    lab: str
    name: str
    initial: int
    remaining: int

    @classmethod
    def request(cls, data):
        lab = tag(required(data, 'lab'), 'lab')
        name = tag(required(data, 'stock'), 'stock')
        quantity = whole(required(data, 'quantity'), 'quantity', 1, 10**6)
        return cls(lab, name, quantity, quantity)

    @classmethod
    def row(cls, data):
        return cls(
            lab=data['lab'],
            name=data['letter'],
            initial=data['initial'],
            remaining=data['remaining'],
        )

    def report(self):
        return {
            'lab': self.lab,
            'stock': self.name,
            'initial': self.initial,
            'remaining': self.remaining,
            'withdrawn': self.initial - self.remaining,
        }


@dataclass(frozen=True)
class Batch:
    lab: str
    name: str
    sealed: bool

    def report(self):
        return {
            'lab': self.lab,
            'name': self.name,
            'sealed': self.sealed,
        }
