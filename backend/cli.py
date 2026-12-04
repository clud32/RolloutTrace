"""Local CLI. The only product investigation path is DeepSeek Harness with PTC."""
import argparse
import json
from pathlib import Path
import sys

from dsh import DshPtcAdapter
from engine import enqueue, status, work
from replay import Catalog, Rejected, decode, require
from store import Store


def catalog_argument(parser):
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--catalog-approval", type=Path, help="Host approval for a non-3A catalog")


def workspace_argument(parser):
    parser.add_argument("--workspace", required=True, type=Path)


def commands():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_subparsers(required=True, dest="action")
    fixture = action.add_parser("make-alert", help="Print the exact alert envelope from an approved fixture")
    catalog_argument(fixture)
    fixture.add_argument("--case", required=True)
    intake = action.add_parser("enqueue", help="Persist one alert and its immutable snapshot")
    workspace_argument(intake)
    catalog_argument(intake)
    intake.add_argument("--input", required=True, type=Path)
    run = action.add_parser("work", help="Run one queued investigation with DSH and PTC")
    workspace_argument(run)
    run.add_argument("--id")
    run.add_argument("--dsh-profile")
    read = action.add_parser("status", help="Read investigation state and events")
    workspace_argument(read)
    read.add_argument("--id", required=True)
    return parser.parse_args()


def main():
    args = commands()
    store = None
    try:
        if args.action == "make-alert":
            _, view = Catalog.authorized(args.corpus, args.catalog_approval).read(args.case)
            result = view.expected_alert()
        else:
            store = Store(args.workspace)
            if args.action == "enqueue":
                require(args.input.is_file() and args.input.stat().st_size <= 4096, "invalid_alert_file", "Expected a small local alert JSON file")
                result = enqueue(store, Catalog.authorized(args.corpus, args.catalog_approval), decode(args.input.read_bytes()))
            elif args.action == "work":
                result = work(store, DshPtcAdapter(args.dsh_profile), args.id)
            else:
                result = status(store, args.id)
    except Rejected as error:
        print(json.dumps({"status": "rejected", "code": error.code, "reason": str(error)}, ensure_ascii=True))
        return 2
    except OSError:
        print(json.dumps({"status": "rejected", "code": "local_io_failure"}))
        return 2
    finally:
        if store is not None:
            store.close()
    print(json.dumps(result, ensure_ascii=True, indent=2))
    if result.get("status") == "conflict":
        return 2
    return 3 if args.action == "work" and result.get("state") in ("failed", "validated_final") else 0


if __name__ == "__main__":
    sys.exit(main())
