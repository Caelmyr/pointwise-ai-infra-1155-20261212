from dataclasses import dataclass
from fractions import Fraction
import re

from ..failures import LabFault, required

RATIONAL = re.compile(r'-?[0-9]{1,18}(?:/[1-9][0-9]{0,17})?\Z', re.ASCII)


def scalar(value, label):
    if type(value) is int and abs(value) <= 10**18:
        return Fraction(value)
    if isinstance(value, str) and RATIONAL.fullmatch(value) is not None:
        return Fraction(value)
    raise LabFault('input', f'{label} must be an exact rational')


@dataclass(frozen=True)
class Signal:
    first: Fraction
    second: Fraction

    @classmethod
    def from_body(cls, body):
        if not isinstance(body, dict):
            raise LabFault('input', 'signal must be an object')
        return cls(
            first=scalar(required(body, 'first'), 'first'),
            second=scalar(required(body, 'second'), 'second'),
        )

    def report(self):
        return {
            'first': str(self.first),
            'second': str(self.second),
        }

    def scaled(self, share):
        return Signal(
            first=self.first * share,
            second=self.second * share,
        )

    def __add__(self, other):
        return Signal(
            first=self.first + other.first,
            second=self.second + other.second,
        )

    def __sub__(self, other):
        return Signal(
            first=self.first - other.first,
            second=self.second - other.second,
        )


ZERO = Signal(Fraction(0), Fraction(0))
