from fractions import Fraction

from ..contrast.contracts import Signal
from ..failures import LabFault
from .contracts import Formula, Part

DDL = '''
CREATE TABLE IF NOT EXISTS formula (
    lab TEXT PRIMARY KEY REFERENCES lab(lab),
    plan TEXT NOT NULL,
    first TEXT NOT NULL,
    second TEXT NOT NULL,
    UNIQUE(lab,plan)
);
CREATE TABLE IF NOT EXISTS formula_socket (
    lab TEXT NOT NULL REFERENCES formula(lab),
    socket INTEGER NOT NULL CHECK(socket IN (0,1)),
    stock TEXT NOT NULL,
    share TEXT NOT NULL,
    PRIMARY KEY(lab,socket),
    UNIQUE(lab,stock),
    FOREIGN KEY(lab,stock) REFERENCES stock(lab,letter)
);
'''


def lookup(db, lab):
    top = db.execute('SELECT * FROM formula WHERE lab=?', (lab,)).fetchone()
    if top is None:
        return None
    rows = db.execute(
        'SELECT socket,stock,share FROM formula_socket WHERE lab=? ORDER BY socket',
        (lab,),
    )
    records = rows.fetchall()
    if not records or [row['socket'] for row in records] != list(range(len(records))):
        raise LabFault('damaged', 'material plan has missing socket rows')
    parts = tuple(
        Part(row['stock'], Fraction(row['share']))
        for row in records
    )
    destination = Signal(
        Fraction(top['first']),
        Fraction(top['second']),
    )
    if any(part.share <= 0 for part in parts) or sum(part.share for part in parts) != 1:
        raise LabFault('damaged', 'booked shares do not form a whole formula')
    return Formula(
        lab=lab,
        name=top['plan'],
        target=destination,
        parts=parts,
    )


def require(db, lab, plan):
    formula = lookup(db, lab)
    if formula is None or formula.name != plan:
        raise LabFault('missing', 'material plan does not exist')
    return formula


def book(db, formula):
    db.execute(
        'INSERT INTO formula VALUES (?,?,?,?)',
        (formula.lab, formula.name, str(formula.target.first), str(formula.target.second)),
    )
    values = [
        (formula.lab, i, part.stock, str(part.share))
        for i, part in enumerate(formula.parts)
    ]
    db.executemany('INSERT INTO formula_socket(lab,socket,stock,share) VALUES (?,?,?,?)', values)
