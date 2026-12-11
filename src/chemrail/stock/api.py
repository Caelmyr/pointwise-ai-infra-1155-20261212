from ..failures import LabFault
from .contracts import Batch, Cartridge

DDL = '''
CREATE TABLE IF NOT EXISTS lab (
    lab TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    sealed INTEGER NOT NULL DEFAULT 0 CHECK(sealed IN (0,1))
);
CREATE TABLE IF NOT EXISTS stock (
    lab TEXT NOT NULL REFERENCES lab(lab),
    letter TEXT NOT NULL,
    initial INTEGER NOT NULL,
    remaining INTEGER NOT NULL,
    CHECK(initial > 0 AND remaining BETWEEN 0 AND initial),
    PRIMARY KEY(lab,letter)
);
CREATE TABLE IF NOT EXISTS lab_event (
    seq INTEGER PRIMARY KEY,
    lab TEXT NOT NULL REFERENCES lab(lab),
    action TEXT NOT NULL,
    entry TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS lab_event_range ON lab_event(lab,seq);
'''


def get_batch(db, lab):
    row = db.execute('SELECT * FROM lab WHERE lab=?', (lab,)).fetchone()
    if row is None:
        raise LabFault('missing', 'lab batch does not exist')
    return Batch(
        lab=row['lab'],
        name=row['name'],
        sealed=bool(row['sealed']),
    )


def find_stock(db, lab, name):
    return db.execute(
        'SELECT * FROM stock WHERE lab=? AND letter=?',
        (lab, name),
    ).fetchone()


def get_stock(db, lab, name):
    row = find_stock(db, lab, name)
    if row is None:
        raise LabFault('missing', f'cartridge {name} is not registered')
    return Cartridge.row(row)


def list_stock(db, lab):
    rows = db.execute(
        'SELECT * FROM stock WHERE lab=? ORDER BY letter',
        (lab,),
    )
    return [Cartridge.row(row) for row in rows]


def register(db, cartridge):
    db.execute(
        'INSERT INTO stock VALUES (?,?,?,?)',
        (cartridge.lab, cartridge.name, cartridge.initial, cartridge.remaining),
    )


def debit(db, cartridge, amount):
    row = db.execute(
        '''UPDATE stock SET remaining=remaining-?
           WHERE lab=? AND letter=? AND remaining=? AND remaining>=?''',
        (amount, cartridge.lab, cartridge.name, cartridge.remaining, amount),
    )
    if row.rowcount != 1:
        raise LabFault('capacity', f'cartridge {cartridge.name} has insufficient stock')
