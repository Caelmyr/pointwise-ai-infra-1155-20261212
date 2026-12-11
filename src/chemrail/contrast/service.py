from ..failures import LabFault, required
from ..sampling.api import selected, tray
from ..stock.contracts import tag
from ..stock.service import locate
from .contracts import Signal
from .protocol import calibrate, candidates, mixture


def centers(db, lab, group=None):
    source = selected(db, lab, group)
    tallies, _ = calibrate(source)
    return {
        stock: row.center
        for stock, row in tallies.items()
    }


def panel(db, data):
    lab = locate(db, data)
    group = data.get('group')
    if group is not None:
        group = tag(group, 'group')
        if tray(db, lab.lab, group) is None:
            raise LabFault('missing', 'tray does not exist')
    stats, excluded = calibrate(selected(db, lab.lab, group))
    return {
        'lab': lab.lab,
        'sealed': lab.sealed,
        'group': group,
        'excluded': excluded,
        'cartridges': [
            {'stock': key, **total.report()}
            for key, total in sorted(stats.items())
        ],
    }


def verify_target(db, lab, parts, target):
    signals = centers(db, lab)
    for part in parts:
        if part.stock not in signals:
            raise LabFault('eligibility', f'cartridge {part.stock} needs active calibration evidence')
    actual = mixture(parts, signals)
    if actual != target:
        raise LabFault('profile', 'recipe does not produce the declared two-channel reference')
    return actual


def auto_parts(db, lab, target):
    """Choose the priority recipe from sealed, active calibration evidence."""
    matches = candidates(target, centers(db, lab))
    if not matches:
        raise LabFault('profile', 'no one- or two-cartridge recipe reaches the declared reference')
    return tuple(
        (stock, share)
        for stock, share in matches[0].parts()
    )


def project(db, data):
    lab = locate(db, data)
    cartridge = tag(required(data, 'stock'), 'stock')
    target = Signal.from_body(required(data, 'target'))
    values = centers(db, lab.lab)
    if cartridge not in values:
        raise LabFault('eligibility', 'cartridge has no calibration profile')
    result = values[cartridge]
    return {
        'lab': lab.lab,
        'stock': cartridge,
        'observed': result.report(),
        'matches': result == target,
        'difference': {
            'first': str(result.first - target.first),
            'second': str(result.second - target.second),
        },
    }
