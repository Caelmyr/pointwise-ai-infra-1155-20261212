from ..contrast.service import verify_target
from ..failures import LabFault, required
from ..stock.api import get_stock
from ..stock.contracts import tag
from ..stock.service import locate, record
from . import api
from .contracts import Formula


def available_plan(db, lab):
    formula = api.lookup(db, lab)
    if formula is None:
        return None
    return formula.report()


def get_request(db, data):
    lab = locate(db, data)
    plan = tag(required(data, 'plan'), 'plan')
    return api.require(db, lab.lab, plan)


def prepare(db, data):
    lab = locate(db, data)
    formula = Formula.from_body(lab.lab, data)
    before = api.lookup(db, lab.lab)
    if before is not None:
        if before != formula:
            raise LabFault('conflict', 'the batch already has a different material plan')
        return before.report()
    if not lab.sealed:
        raise LabFault('conflict', 'material plan requires a sealed sampling window')
    verify_target(db, lab.lab, formula.parts, formula.target)
    for part in formula.parts:
        cartridge = get_stock(db, lab.lab, part.stock)
        if cartridge.remaining == 0:
            raise LabFault('capacity', f'cartridge {part.stock} is empty')
    api.book(db, formula)
    result = formula.report()
    record(
        db, lab.lab, 'prepare',
        plan=formula.name,
        target=result['target'],
        sockets=result['parts'],
    )
    return result


def plan(db, data):
    prepared = get_request(db, data)
    return prepared.report()
