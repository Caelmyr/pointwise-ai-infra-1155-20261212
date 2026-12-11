import json

DDL = '''
CREATE TABLE IF NOT EXISTS draw (
    seq INTEGER PRIMARY KEY,
    lab TEXT NOT NULL,
    plan TEXT NOT NULL,
    request TEXT NOT NULL,
    volume INTEGER NOT NULL CHECK(volume>0),
    receipt TEXT NOT NULL,
    FOREIGN KEY(lab,plan) REFERENCES formula(lab,plan),
    UNIQUE(lab,plan,request)
);
CREATE INDEX IF NOT EXISTS draw_log ON draw(lab,seq);
'''


def find(db, formula, request):
    row = db.execute(
        'SELECT receipt FROM draw WHERE lab=? AND plan=? AND request=?',
        (formula.lab, formula.name, request),
    ).fetchone()
    if row is None:
        return None
    return json.loads(row['receipt'])


def save(db, formula, request, receipt):
    db.execute(
        '''INSERT INTO draw(lab,plan,request,volume,receipt)
           VALUES (?,?,?,?,?)''',
        (
            formula.lab,
            formula.name,
            request.request,
            request.volume,
            json.dumps(receipt, sort_keys=True, ensure_ascii=True),
        ),
    )


def page(db, lab, after, limit=None):
    sql = '''SELECT seq,receipt FROM draw
             WHERE lab=? AND seq>? ORDER BY seq'''
    params = (lab, after)
    if limit is not None:
        sql += ' LIMIT ?'
        params += (limit,)
    rows = db.execute(sql, params)
    return [
        (row['seq'], json.loads(row['receipt']))
        for row in rows
    ]


def audit_rows(db, lab):
    query = '''SELECT seq,plan,request,volume,receipt
               FROM draw WHERE lab=? ORDER BY seq'''
    yield from db.execute(query, (lab,))
