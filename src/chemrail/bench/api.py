from ..failures import LabFault
from .contracts import DEFAULT, Dial, Dials

DDL = '''
CREATE TABLE IF NOT EXISTS dial_change (
    lab TEXT NOT NULL REFERENCES lab(lab),
    version INTEGER NOT NULL CHECK(version>0),
    socket INTEGER NOT NULL CHECK(socket IN (0,1)),
    tick INTEGER NOT NULL CHECK(tick>0),
    PRIMARY KEY(lab,version,socket)
);
CREATE TABLE IF NOT EXISTS meter (
    lab TEXT NOT NULL REFERENCES lab(lab),
    socket INTEGER NOT NULL CHECK(socket IN (0,1)),
    position INTEGER NOT NULL CHECK(position>=0),
    PRIMARY KEY(lab,socket)
);
'''


def pairs(db, lab):
    return db.execute(
        'SELECT socket,position FROM meter WHERE lab=? ORDER BY socket',
        (lab,),
    ).fetchall()


def positions(db, lab):
    actual = {
        row['socket']: row['position']
        for row in pairs(db, lab)
    }
    return tuple(actual.get(i, 0) for i in range(2))


def write_positions(db, lab, before, after):
    if len(after) != 2 or len(before) != 2:
        raise LabFault('damaged', 'both physical readings are required')
    if positions(db, lab) != before or any(new < old for new, old in zip(after, before)):
        raise LabFault('conflict', 'meter positions must advance from the current readings')
    db.executemany(
        '''INSERT INTO meter VALUES (?,?,?)
           ON CONFLICT(lab,socket) DO UPDATE SET position=excluded.position''',
        [
            (lab, socket, position)
            for socket, position in enumerate(after)
            if position != before[socket]
        ],
    )


def setup(db, lab, version=None):
    if version is None:
        row = db.execute(
            'SELECT max(version) FROM dial_change WHERE lab=?',
            (lab,),
        ).fetchone()
        version = row[0] or 0
    if version == 0:
        return DEFAULT
    rows = db.execute(
        'SELECT socket,tick FROM dial_change WHERE lab=? AND version=? ORDER BY socket',
        (lab, version),
    ).fetchall()
    if [row['socket'] for row in rows] != [0, 1]:
        raise LabFault('damaged', 'dial generation is incomplete')
    return Dials(
        version=version,
        stations=tuple(Dial(*row) for row in rows),
    )


def publish(db, lab, current, replacement):
    revision = current.version + 1
    db.executemany(
        'INSERT INTO dial_change VALUES (?,?,?,?)',
        [
            (lab, revision, item.socket, item.tick)
            for item in replacement.stations
        ],
    )
    return setup(db, lab, revision)
