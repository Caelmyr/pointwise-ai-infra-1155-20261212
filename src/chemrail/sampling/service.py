from hashlib import sha256
import json

from ..failures import LabFault, whole
from ..stock.api import list_stock
from ..stock.service import locate, record
from . import api
from .contracts import ScanTray


def ingest(db, data):
    lab = locate(db, data)
    scan = ScanTray.request(data)
    wire = json.dumps(scan.messages(), ensure_ascii=True, sort_keys=True).encode('ascii')
    digest = sha256(wire).hexdigest()
    old = api.tray(db, lab.lab, scan.group)
    if old is not None:
        if old['digest'] != digest:
            raise LabFault('conflict', 'tray was previously received with different readings')
        return {'group': scan.group, 'slides': old['size'], 'sha256': digest, 'replayed': True}
    if lab.sealed:
        raise LabFault('conflict', 'sampling window is sealed')
    available = {item.name for item in list_stock(db, lab.lab)}
    if any(slide.cartridge not in available for slide in scan.slides):
        raise LabFault('missing', 'reading names an unloaded cartridge')
    api.add(db, lab.lab, scan, digest)
    record(db, lab.lab, 'ingest', group=scan.group, slides=len(scan.slides), digest=digest)
    return {'group': scan.group, 'slides': len(scan.slides), 'sha256': digest, 'replayed': False}


def seal(db, data):
    lab = locate(db, data)
    published = api.selected(db, lab.lab)
    if not any(row.active for row in published):
        raise LabFault('conflict', 'a sampling window requires an active reading')
    if not lab.sealed:
        db.execute('UPDATE lab SET sealed=1 WHERE lab=?', (lab.lab,))
        record(db, lab.lab, 'seal', witnesses=len(published))
    return {'lab': lab.lab, 'sealed': True, 'witnesses': len(published)}


def evidence(db, data):
    lab = locate(db, data)
    start = whole(data.get('start', 0), 'start')
    limit = whole(data.get('limit', 50), 'limit', 1, 128)
    rows = api.selected(db, lab.lab)
    page = rows[start:start+limit]
    return {'lab': lab.lab, 'slides': [slide.report() for slide in page], 'total': len(rows),
            'next': start + limit if start + limit < len(rows) else None}
