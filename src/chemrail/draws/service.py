from ..bench import api as bench
from ..failures import LabFault, whole
from ..recipe.service import get_request
from ..stock import api as store
from ..stock.service import record
from . import api
from .contracts import Draw, strokes


def validate_stop(stroke, dial):
    # The used head must come to rest on a legal mark of the current dial.
    # A dial swap may leave the start reading between two marks, in which case
    # the recipe's fixed integer amount may or may not reach a mark; if it does
    # not the whole request is refused without touching stock or readings.
    if not dial.aligned(stroke.stop):
        raise LabFault('detent', f'head {stroke.socket} cannot stop on a current dial mark')


def dispense(db, data):
    formula = get_request(db, data)
    request = Draw.from_body(data)
    prior = api.find(db, formula, request.request)
    if prior is not None:
        if prior['volume'] != request.volume:
            raise LabFault('conflict', 'request already delivered a different volume')
        return prior
    current = bench.setup(db, formula.lab)
    before = bench.positions(db, formula.lab)
    proposals = strokes(formula, request.volume, before)
    after = list(before)
    for stroke, dial in zip(proposals, current.stations):
        validate_stop(stroke, dial)
        after[stroke.socket] = stroke.stop
    for stroke in proposals:
        item = store.get_stock(db, formula.lab, stroke.stock)
        store.debit(db, item, stroke.amount)
    bench.write_positions(
        db,
        formula.lab,
        before,
        tuple(after),
    )
    result = {
        'lab': formula.lab,
        'plan': formula.name,
        'request': request.request,
        'volume': request.volume,
        'dial_version': current.version,
        'strokes': [
            stroke.report()
            for stroke in proposals
        ],
        'target': formula.target.report(),
    }
    api.save(db, formula, request, result)
    record(
        db, formula.lab, 'dispense',
        plan=formula.name,
        draw=request.request,
        volume=request.volume,
        version=current.version,
    )
    return result


def history(db, data):
    formula = get_request(db, data)
    after = whole(data.get('after', 0), 'after')
    limit = whole(data.get('limit', 50), 'limit', 1, 128)
    rows = api.page(db, formula.lab, after, limit + 1)
    shown = rows[:limit]
    next_cursor = shown[-1][0] if len(rows) > limit else None
    return {
        'lab': formula.lab,
        'plan': formula.name,
        'receipts': [receipt for _, receipt in shown],
        'next': next_cursor,
    }
