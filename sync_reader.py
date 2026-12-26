"""Rebuild with --write or verify the browser copy of the evidence."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'reports/admin/example.json'
TARGET=ROOT/'explorer/example.js'


def render():
    data=json.loads(SOURCE.read_bytes())
    return 'window.EXAMPLE = '+json.dumps(data,separators=(',',':'),allow_nan=False)+';\n'


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--write',action='store_true')
    contents=render()
    if ap.parse_args().write:
        TARGET.write_bytes(contents.encode())
    if contents!=TARGET.read_text(encoding='utf8'):
        raise SystemExit('Browser data differ from '+SOURCE.name)
    print('Verified',TARGET.name)
