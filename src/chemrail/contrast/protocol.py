from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import lcm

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


def share_for(target, signal):
    """The whole-cartridge formula for a single drug, if one exists.

    A one-socket formula must carry share one, so the cartridge center has to
    equal the target exactly on both channels.
    """
    if signal.first == target.first and signal.second == target.second:
        return (Fraction(1),)
    return ()


@dataclass(frozen=True)
class Candidate:
    stocks: tuple
    shares: tuple

    def parts(self):
        return tuple(zip(self.stocks, self.shares))


def candidates(target, signals):
    """All executable one- or two-cartridge formulas whose centers equal target.

    ``signals`` maps cartridge id to its exact two-channel center.  The order of
    its keys is irrelevant because every loop below runs over sorted names, so
    shards, retries and tray orderings converge on the same formula.

    When several formulas reach the same target the implementation books a
    fixed business priority, in this order:

    1. fewest source cartridges — a one-drug plan leaves the other pump idle;
    2. smallest integer-dose quantum (lcm of share denominators, then largest
       share) — this is the "来单规格" it preserves: with shares 1/2+1/2 every
       even volume (2, 6, 12, ...) splits into whole amounts, whereas
       1/3+2/3 would only take multiples of three;
    3. lexicographic cartridge ids — a deterministic, order-independent tie;
    4. lexicographic share text — the last total order of exact rationals.

    The cost: stock remaining and calibration weight do not enter the choice,
    and rule 3 means an equally deliverable blend may be skipped because an
    inert (zero-profile) cartridge merely sorts first.  Both are accepted
    because the station must pin one immutable recipe per bucket, not optimise
    stock turnover.
    """
    found = []
    names = sorted(signals)
    for stock in names:
        for share in share_for(target, signals[stock]):
            found.append(Candidate((stock,), (share,)))
    for left, right in combinations(names, 2):
        first, second = signals[left], signals[right]
        delta = first - second
        need = target - second
        if delta.first == 0 and delta.second == 0:
            # Identical profiles cannot make a genuine two-source blend; any
            # whole-cartridge match was already found above.
            continue
        share = need.first / delta.first if delta.first != 0 else need.second / delta.second
        if delta.first * share != need.first or delta.second * share != need.second:
            continue
        if not 0 < share < 1:
            continue
        found.append(Candidate((left, right), (share, 1 - share)))
    found.sort(key=_preference)
    return found


def _quantum(shares):
    scale = 1
    for share in shares:
        scale = lcm(scale, share.denominator)
    return scale


def _preference(candidate):
    return (
        len(candidate.stocks),
        _quantum(candidate.shares),
        -max(candidate.shares),
        candidate.stocks,
        tuple(str(share) for share in candidate.shares),
    )
