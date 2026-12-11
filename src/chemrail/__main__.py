import argparse
import json
import os
from pathlib import Path
import sys

from .commands import OPERATIONS, run
from .failures import LabFault, whole
from .gateway import bind, problem
from .ledger import connect
from .workcell import demonstration, performance, replay


def parse_args():
    opts = argparse.ArgumentParser(prog='chemrail', description='双通道试液开料台')
    opts.add_argument('--ledger', default=os.getenv('CHEMRAIL_LEDGER', 'chemrail.sqlite3'))
    actions = opts.add_subparsers(dest='command', required=True)
    action = actions.add_parser('apply', help='execute a laboratory request')
    action.add_argument('operation', choices=sorted(OPERATIONS))
    request = action.add_mutually_exclusive_group(required=True)
    request.add_argument('--data')
    request.add_argument('--input', type=Path)
    serve = actions.add_parser('serve')
    serve.add_argument('--port', type=int, default=23551)
    serve.add_argument('--host', default='127.0.0.1')
    actions.add_parser('demo').add_argument('--lab', default='control')
    bench = actions.add_parser('bench')
    bench.add_argument('--size', type=int, default=4000)
    bench.add_argument('--rounds', type=int, default=12)
    fault = actions.add_parser('fault-replay')
    fault.add_argument('--trials', type=int, default=8)
    fault.add_argument('--seed', type=int, default=30)
    return opts.parse_args()


def operate(args):
    if args.command == 'bench':
        return performance(whole(args.size, 'size', 100, 200000), whole(args.rounds, 'rounds', 2, 100))
    with connect(args.ledger) as db:
        if args.command == 'apply':
            wire = args.data if args.input is None else args.input.read_text(encoding='utf-8')
            return run(db, args.operation, json.loads(wire))
        if args.command == 'demo':
            return demonstration(db, args.lab)
        return replay(db, whole(args.trials, 'trials', 1, 50), args.seed)


def main():
    args = parse_args()
    try:
        if args.command == 'serve':
            with bind(args.ledger, args.host, args.port) as server:
                print(f'chemrail port={server.server_port}', flush=True)
                server.serve_forever(poll_interval=0.025)
            return 0
        answer = operate(args)
    except LabFault as error:
        print(json.dumps(problem(error)), file=sys.stderr)
        return 2
    except (OSError, ValueError) as error:
        print(json.dumps(problem(LabFault('input', str(error)))), file=sys.stderr)
        return 2
    print(json.dumps(answer, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
