from dataclasses import dataclass
from fractions import Fraction

from .contracts import Signal, ZERO


@dataclass
class Tally:
    weight: int = 0
    first: int = 0
    second: int = 0
    count: int = 0
    smallest_first: int | None = None
    largest_first: int | None = None
    smallest_second: int | None = None
    largest_second: int | None = None

    def add(self, row):
        if self.count == 0:
            self.smallest_first = self.largest_first = row.first
            self.smallest_second = self.largest_second = row.second
        else:
            self.smallest_first = min(self.smallest_first, row.first)
            self.largest_first = max(self.largest_first, row.first)
            self.smallest_second = min(self.smallest_second, row.second)
            self.largest_second = max(self.largest_second, row.second)
        self.weight += row.weight
        self.first += row.weight * row.first
        self.second += row.weight * row.second
        self.count += 1

    @property
    def center(self):
        return Signal(
            Fraction(self.first, self.weight),
            Fraction(self.second, self.weight),
        )

    def report(self):
        return {
            'center': self.center.report(),
            'weighted': {
                'first': self.first,
                'second': self.second,
            },
            'observed_bounds': {
                'first': [self.smallest_first, self.largest_first],
                'second': [self.smallest_second, self.largest_second],
            },
            'samples': self.count,
            'weight': self.weight,
        }


def calibrate(slides):
    tallies = {}
    excluded = 0
    for row in slides:
        if row.active:
            if row.cartridge not in tallies:
                tallies[row.cartridge] = Tally()
            tallies[row.cartridge].add(row)
        else:
            excluded += 1
    return tallies, excluded


def mixture(parts, signals):
    value = ZERO
    for part in parts:
        calibration = signals[part.stock]
        contribution = calibration.scaled(part.share)
        value += contribution
    return value
