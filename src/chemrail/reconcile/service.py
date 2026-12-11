import json

from ..failures import whole
from ..recipe.service import available_plan
from ..stock.service import locate
from .protocol import audit


def verify(db, data):
    lab = locate(db, data)
    return audit(db, lab.lab)


def events(db, data):
    lab = locate(db, data)
    after = whole(data.get('after', 0), 'after')
    limit = whole(data.get('limit', 32), 'limit', 1, 128)
    rows = db.execute(
        '''SELECT seq,action,entry FROM lab_event
           WHERE lab=? AND seq>? ORDER BY seq LIMIT ?''',
        (lab.lab, after, limit + 1),
    ).fetchall()
    items = [
        {'seq': row['seq'], 'action': row['action'], 'entry': json.loads(row['entry'])}
        for row in rows[:limit]
    ]
    return {
        'lab': lab.lab,
        'events': items,
        'next': items[-1]['seq'] if len(rows) > limit else None,
    }


def traveler(db, data):
    lab = locate(db, data)
    review = audit(db, lab.lab)
    formula = available_plan(db, lab.lab)
    return {
        'lab': lab.lab,
        'sampling_sealed': lab.sealed,
        'plan': formula,
        'dispensed': review['volume'],
        'receipt_count': review['draws'],
        'status': 'verified' if review['ok'] else 'inspect',
    }
