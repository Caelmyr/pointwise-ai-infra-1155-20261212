import random
from statistics import quantiles
from time import perf_counter
import tracemalloc

from .commands import run
from .contrast.protocol import calibrate
from .sampling.contracts import Slide


def demonstration(db, lab):
    def call(op, **values):
        return run(db, op, {'lab': lab, **values})

    call('register', name='双通道校液')
    for stock in ('A', 'B'):
        call('load', stock=stock, quantity=48)
    call('ingest', group='scanA', slides=[
        {'witness': 'wA', 'revision': 0, 'stock': 'A', 'first': -2, 'second': -2, 'weight': 1},
        {'witness': 'zA', 'revision': 0, 'stock': 'A', 'first': 1, 'second': 1, 'weight': 2},
    ])
    call('ingest', group='scanB', slides=[
        {'witness': 'wB', 'revision': 0, 'stock': 'B', 'first': 4, 'second': 4, 'weight': 1},
    ])
    call('seal')
    plan = call('prepare', plan='control', target={'first': 2, 'second': 2}, parts=[
        {'stock': 'A', 'share': '1/2'}, {'stock': 'B', 'share': '1/2'},
    ])
    drops = [call('dispense', plan='control', request=f'draw{i}', volume=6) for i in range(2)]
    return {
        'panel': call('panel'),
        'plan': plan,
        'draws': drops,
        'verification': call('verify'),
        'inventory': call('inventory'),
    }


def performance(size, rounds):
    rows = [Slide(f'W{i}', 0, f'C{i % 25}', i % 253, -(i % 119), 1 + i % 11, i % 11 != 0)
            for i in range(size)]
    elapsed = []
    tracemalloc.start()
    try:
        for _ in range(rounds):
            start = perf_counter()
            endpoints, excluded = calibrate(rows)
            elapsed.append(perf_counter() - start)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {
        'samples': size,
        'rounds': rounds,
        'P95_ms': round(1000 * quantiles(elapsed, n=100, method='inclusive')[94], 4),
        'samples_per_s': round(size * rounds / sum(elapsed)),
        'peak_bytes': peak,
        'cartridges': len(endpoints),
        'excluded': excluded,
    }


def replay(db, trials, seed):
    rng = random.Random(seed)
    reference = None
    once = 0
    for run_number in range(trials):
        lab = f'Check{run_number}'

        def submit(op, **data):
            return run(db, op, {'lab': lab, **data})

        submit('register', name='标色复测')
        submit('load', stock='A', quantity=40)
        rows = [{'witness': f'W{i}', 'revision': 0, 'stock': 'A', 'first': 3-i, 'second': i*i,
                 'weight': 1+i%3, 'active': i%7 != 0} for i in range(60)]
        rows.extend(rows[:8])
        rows.append({**rows[4], 'revision': 1, 'active': False})
        rng.shuffle(rows)
        offset = 0
        while offset < len(rows):
            chunk = rows[offset:offset+rng.randint(1, 14)]
            tape = {'group': f'G{offset}', 'slides': chunk}
            submit('ingest', **tape)
            once += submit('ingest', **tape)['replayed']
            offset += len(chunk)
        submit('seal')
        result = submit('panel')['cartridges']
        if reference is None:
            reference = result
        if result != reference:
            raise AssertionError('replayed fixture differs across batch boundaries')
    return {'seed': seed, 'trials': trials, 'confirmed_retries': once, 'reference': reference}
