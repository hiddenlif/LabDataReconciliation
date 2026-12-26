import argparse
import json

from . import POLICIES, read_records, reconcile, verify
from .synthetic import generate


def main():
    parser = argparse.ArgumentParser(prog="invoice-reconcile")
    commands = parser.add_subparsers(required=True, dest="command")
    for name in ("run", "verify"):
        sub = commands.add_parser(name)
        sub.add_argument("folder")
        sub.add_argument("output")
        sub.add_argument("--policy", choices=POLICIES, default="strict")
    demo = commands.add_parser("generate")
    demo.add_argument("folder")
    demo.add_argument("--size", type=int, default=10)
    trace = commands.add_parser("trace")
    trace.add_argument("output")
    trace.add_argument("key")
    args = parser.parse_args()
    if args.command == "generate":
        if args.size < 1:
            parser.error("size must be positive")
        generate(args.folder, args.size)
    elif args.command == "trace":
        for record in read_records(args.output):
            if record["key"] == args.key:
                print(json.dumps(record, indent=2))
                return
        parser.error("Unknown key")
    else:
        action = reconcile if args.command == "run" else verify
        print(
            json.dumps(
                action(args.folder, args.output, POLICIES[args.policy]), indent=2
            )
        )


if __name__ == "__main__":
    main()
