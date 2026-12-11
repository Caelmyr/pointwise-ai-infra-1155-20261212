from dataclasses import dataclass, field


@dataclass
class Review:
    lab: str
    delivered: int = 0
    volume: int = 0
    errors: list = field(default_factory=list)

    def check(self, condition, issue, **location):
        if not condition:
            self.errors.append({'issue': issue, **location})

    def report(self, positions):
        return {
            'lab': self.lab,
            'ok': not self.errors,
            'draws': self.delivered,
            'volume': self.volume,
            'positions': list(positions),
            'issues': self.errors,
        }
