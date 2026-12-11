from ..failures import LabFault, whole
from ..stock.service import locate, record
from . import api
from .contracts import Dials


def permit_reindex(readings):
    # Physical stop marks may be replaced between deliveries.  The real
    # accumulated readings must survive the swap; a reading that is no longer
    # on a mark of the new dial is legal and simply becomes an off-mark start
    # for the next delivery.
    if len(readings) != 2 or any(reading < 0 for reading in readings):
        raise LabFault('damaged', 'both physical readings must be nonnegative')


def display(db, data):
    lab = locate(db, data)
    current = api.setup(db, lab.lab)
    readings = api.positions(db, lab.lab)
    return {
        'lab': lab.lab,
        'positions': list(readings),
        'at_mark': [
            dial.aligned(readings[dial.socket])
            for dial in current.stations
        ],
        **current.report(),
    }


def reindex(db, data):
    lab = locate(db, data)
    replacement = Dials.request(data)
    current = api.setup(db, lab.lab)
    if replacement.version != current.version:
        raise LabFault('conflict', 'dial update uses a stale version')
    if replacement.stations == current.stations:
        return display(db, data)
    positions = api.positions(db, lab.lab)
    permit_reindex(positions)
    recorded = api.publish(db, lab.lab, current, replacement)
    record(
        db, lab.lab, 'reindex',
        positions=list(positions),
        **recorded.report(),
    )
    return display(db, data)


def historical(db, data):
    lab = locate(db, data)
    version = whole(data.get('version', 0), 'version')
    if version > api.setup(db, lab.lab).version:
        raise LabFault('missing', 'dial generation does not exist')
    return {
        'lab': lab.lab,
        **api.setup(db, lab.lab, version).report(),
    }
