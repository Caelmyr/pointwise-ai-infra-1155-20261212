import json

from ..failures import LabFault, required
from . import api
from .contracts import Cartridge, tag


def record(db, lab, action, **entry):
    encoded = json.dumps(entry, sort_keys=True, ensure_ascii=True)
    db.execute(
        'INSERT INTO lab_event(lab,action,entry) VALUES (?,?,?)',
        (lab, action, encoded),
    )


def locate(db, data):
    return api.get_batch(db, tag(required(data, 'lab'), 'lab'))


def register(db, data):
    lab = tag(required(data, 'lab'), 'lab')
    name = required(data, 'name')
    if not isinstance(name, str) or not name.strip() or len(name) > 96 or not name.isprintable():
        raise LabFault('input', 'batch name must be printable and nonempty')
    created = db.execute(
        'INSERT OR IGNORE INTO lab(lab,name) VALUES (?,?)',
        (lab, name),
    )
    current = api.get_batch(db, lab)
    if current.name != name:
        raise LabFault('conflict', 'batch registration differs')
    if created.rowcount:
        record(db, lab, 'register', name=name)
    return current.report()


def load(db, data):
    item = Cartridge.request(data)
    lab = api.get_batch(db, item.lab)
    previous = api.find_stock(db, lab.lab, item.name)
    if previous is not None:
        exists = Cartridge.row(previous)
        if exists.initial != item.initial:
            raise LabFault('conflict', 'cartridge quantity differs from original load')
        return exists.report()
    if lab.sealed:
        raise LabFault('conflict', 'cartridge register is sealed')
    if len(api.list_stock(db, lab.lab)) >= 32:
        raise LabFault('capacity', 'a batch holds at most 32 reference cartridges')
    api.register(db, item)
    record(db, lab.lab, 'load', stock=item.name, quantity=item.initial)
    return item.report()


def inventory(db, data):
    lab = locate(db, data)
    pieces = api.list_stock(db, lab.lab)
    return {
        **lab.report(),
        'cartridges': [item.report() for item in pieces],
        'remaining': sum(item.remaining for item in pieces),
    }
