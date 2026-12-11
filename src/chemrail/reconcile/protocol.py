from collections import Counter
import json

from ..bench import api as bench
from ..contrast.service import verify_target
from ..draws import api as receipts
from ..failures import LabFault
from ..recipe.api import lookup
from ..stock.api import list_stock
from .contracts import Review


def _read_strokes(db, lab, receipt, formula, ends, spent, result):
    marker = receipt['request']
    try:
        dials = bench.setup(db, lab, receipt['dial_version'])
    except LabFault:
        result.check(False, 'receipt-generation', request=marker)
        dials = None
    strokes = receipt['strokes']
    result.check(len(strokes) == len(formula.parts), 'socket-count', request=marker)
    for slot, (item, part) in enumerate(zip(strokes, formula.parts)):
        amount = item['amount']
        stop = item['stop']
        result.check(
            item['socket'] == slot and item['stock'] == part.stock,
            'socket-stock', request=marker, socket=slot,
        )
        result.check(
            amount > 0 and amount == receipt['volume'] * part.share,
            'profile-quantity', request=marker, socket=slot,
        )
        result.check(
            item['start'] == ends[slot] and stop == ends[slot] + amount,
            'stroke-continuity', request=marker, socket=slot,
        )
        if dials is not None:
            result.check(
                dials.stations[slot].aligned(stop),
                'meter-mark', request=marker, socket=slot,
            )
        ends[slot] = stop
        spent[part.stock] += amount


def _extract(row, formula, result):
    try:
        receipt = json.loads(row['receipt'])
    except ValueError:
        receipt = None
    if not isinstance(receipt, dict):
        result.check(False, 'receipt-data', seq=row['seq'])
        return None
    expected = {
        'lab': formula.lab,
        'plan': row['plan'],
        'request': row['request'],
        'volume': row['volume'],
        'target': formula.target.report(),
    }
    correct = all(receipt.get(key) == value for key, value in expected.items())
    if not correct:
        result.check(False, 'receipt-plan', seq=row['seq'])
        return None
    strokes = receipt.get('strokes')
    generation = receipt.get('dial_version')
    if not isinstance(strokes, list) or type(generation) is not int or generation < 0:
        result.check(False, 'receipt-data', seq=row['seq'])
        return None
    for stroke in strokes:
        if not isinstance(stroke, dict) or not _valid_stroke(stroke):
            result.check(False, 'receipt-data', seq=row['seq'])
            return None
    return receipt


def _valid_stroke(stroke):
    positions = ('amount', 'start', 'stop', 'socket')
    for field in positions:
        value = stroke.get(field)
        if type(value) is not int or value < 0:
            return False
    return isinstance(stroke.get('stock'), str)


def audit(db, lab):
    result = Review(lab)
    readings = bench.positions(db, lab)
    formula = lookup(db, lab)
    ends = [0, 0]
    spent = Counter()
    if formula is not None:
        try:
            verify_target(db, lab, formula.parts, formula.target)
        except LabFault:
            result.check(False, 'plan-profile', plan=formula.name)
        for row in receipts.audit_rows(db, lab):
            result.delivered += 1
            result.volume += row['volume']
            receipt = _extract(row, formula, result)
            if receipt is not None:
                _read_strokes(db, lab, receipt, formula, ends, spent, result)
    result.check(
        tuple(ends) == readings,
        'physical-position', expected=ends, actual=list(readings),
    )
    for item in list_stock(db, lab):
        result.check(
            item.initial - item.remaining == spent[item.name],
            'stock-counter', stock=item.name,
        )
    return result.report(readings)
