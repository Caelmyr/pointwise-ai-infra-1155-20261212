from ..contrast.service import auto_parts, verify_target
from ..failures import LabFault, required
from ..stock.api import get_stock
from ..stock.contracts import tag
from ..stock.service import locate, record
from . import api
from .contracts import Formula, Part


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
    automatic = 'parts' not in data
    formula = Formula.from_body(lab.lab, data, manual=not automatic)
    before = api.lookup(db, lab.lab)
    if before is not None:
        # The booked plan is frozen: a retry replays the original solids,
        # shares and sockets instead of re-selecting against to-day's evidence.
        if before.name != formula.name or before.target != formula.target:
            raise LabFault('conflict', 'the batch already has a different material plan')
        if not automatic and before.parts != formula.parts:
            raise LabFault('conflict', 'the batch already has a different material plan')
        return before.report()
    if not lab.sealed:
        raise LabFault('conflict', 'material plan requires a sealed sampling window')
    if automatic:
        chosen = auto_parts(db, lab.lab, formula.target)
        formula = Formula(
            lab.lab,
            formula.name,
            formula.target,
            tuple(Part(stock, share) for stock, share in chosen),
        )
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
        selected='manual' if not automatic else 'auto',
    )
    return result


def plan(db, data):
    prepared = get_request(db, data)
    return prepared.report()
