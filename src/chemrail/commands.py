from .bench import service as bench
from .contrast import service as contrast
from .draws import service as draws
from .recipe import service as recipe
from .reconcile import service as reconcile
from .sampling import service as sampling
from .stock import service as stock
from .failures import LabFault

OPERATIONS = {
    'register': stock.register,
    'load': stock.load,
    'inventory': stock.inventory,
    'ingest': sampling.ingest,
    'seal': sampling.seal,
    'evidence': sampling.evidence,
    'panel': contrast.panel,
    'project': contrast.project,
    'prepare': recipe.prepare,
    'plan': recipe.plan,
    'meter': bench.display,
    'reindex': bench.reindex,
    'dial-history': bench.historical,
    'dispense': draws.dispense,
    'receipts': draws.history,
    'verify': reconcile.verify,
    'events': reconcile.events,
    'traveler': reconcile.traveler,
}


def run(handle, operation, body):
    if operation not in OPERATIONS:
        raise LabFault('missing', 'operation does not exist')
    if not isinstance(body, dict):
        raise LabFault('input', 'request must be a JSON object')
    handle.execute('BEGIN IMMEDIATE')
    with handle:
        return OPERATIONS[operation](handle, body)
