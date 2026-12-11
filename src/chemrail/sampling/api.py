from ..failures import LabFault
from .contracts import Slide

DDL = '''
CREATE TABLE IF NOT EXISTS tray (
    lab TEXT NOT NULL REFERENCES lab(lab),
    tray TEXT NOT NULL,
    digest TEXT NOT NULL,
    size INTEGER NOT NULL,
    PRIMARY KEY(lab,tray)
);
CREATE TABLE IF NOT EXISTS slide (
    lab TEXT NOT NULL,
    witness TEXT NOT NULL,
    rev INTEGER NOT NULL,
    stock TEXT NOT NULL,
    first INTEGER NOT NULL,
    second INTEGER NOT NULL,
    weight INTEGER NOT NULL,
    active INTEGER NOT NULL CHECK(active IN (0,1)),
    PRIMARY KEY(lab,witness,rev),
    FOREIGN KEY(lab,stock) REFERENCES stock(lab,letter)
);
CREATE TABLE IF NOT EXISTS tray_slide (
    lab TEXT NOT NULL,
    tray TEXT NOT NULL,
    witness TEXT NOT NULL,
    rev INTEGER NOT NULL,
    PRIMARY KEY(lab,tray,witness,rev),
    FOREIGN KEY(lab,tray) REFERENCES tray(lab,tray),
    FOREIGN KEY(lab,witness,rev) REFERENCES slide(lab,witness,rev)
);
'''


def tray(db, lab, group):
    return db.execute('SELECT digest,size FROM tray WHERE lab=? AND tray=?', (lab, group)).fetchone()


def _slide(row):
    return Slide(
        witness=row['witness'],
        revision=row['rev'],
        cartridge=row['stock'],
        first=row['first'],
        second=row['second'],
        weight=row['weight'],
        active=bool(row['active']),
    )


def add(db, lab, scan, digest):
    db.execute('INSERT INTO tray VALUES (?,?,?,?)', (lab, scan.group, digest, len(scan.slides)))
    for slide in scan.slides:
        previous = db.execute(
            'SELECT * FROM slide WHERE lab=? AND witness=? AND rev=?',
            (lab, slide.witness, slide.revision),
        ).fetchone()
        if previous is None:
            db.execute(
                'INSERT INTO slide VALUES (?,?,?,?,?,?,?,?)',
                (lab, slide.witness, slide.revision, slide.cartridge, slide.first, slide.second, slide.weight, slide.active),
            )
        elif _slide(previous) != slide:
            raise LabFault('conflict', 'same witness revision has different readings')
        db.execute(
            'INSERT OR IGNORE INTO tray_slide VALUES (?,?,?,?)',
            (lab, scan.group, slide.witness, slide.revision),
        )


def selected(db, lab, group=None):
    if group is None:
        sql = '''SELECT s.*, row_number() OVER (PARTITION BY s.witness ORDER BY s.rev DESC) AS rank
                 FROM slide s WHERE s.lab=?'''
        params = (lab,)
    else:
        sql = '''SELECT s.*, row_number() OVER (PARTITION BY s.witness ORDER BY s.rev DESC) AS rank
                 FROM slide s JOIN tray_slide t ON t.lab=s.lab AND t.witness=s.witness AND t.rev=s.rev
                 WHERE s.lab=? AND t.tray=?'''
        params = (lab, group)
    rows = db.execute(f'SELECT * FROM ({sql}) WHERE rank=1 ORDER BY stock,witness', params)
    return [_slide(row) for row in rows]
