from dataclasses import dataclass

from ..failures import LabFault, checked_list, required, whole


@dataclass(frozen=True)
class Dial:
    socket: int
    tick: int

    @classmethod
    def from_body(cls, body):
        return cls(
            socket=whole(required(body, 'socket'), 'socket', 0, 1),
            tick=whole(required(body, 'tick'), 'tick', 1, 10000),
        )

    def aligned(self, reading):
        return reading % self.tick == 0

    def report(self):
        return {
            'socket': self.socket,
            'tick': self.tick,
        }


@dataclass(frozen=True)
class Dials:
    version: int
    stations: tuple

    @classmethod
    def request(cls, data):
        version = whole(required(data, 'version'), 'version')
        rows = checked_list(required(data, 'dials'), 'dials', 2, 2)
        settings = sorted((Dial.from_body(row) for row in rows), key=lambda row: row.socket)
        if [row.socket for row in settings] != [0, 1]:
            raise LabFault('input', 'each socket requires one dial description')
        return cls(
            version=version,
            stations=tuple(settings),
        )

    def report(self):
        return {
            'version': self.version,
            'dials': [row.report() for row in self.stations],
        }


DEFAULT = Dials(
    version=0,
    stations=(
        Dial(socket=0, tick=1),
        Dial(socket=1, tick=1),
    ),
)
