"""Submit comparable restoration jobs from a local form or a workbook."""
import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

FORM = b"""<!doctype html><meta charset="utf-8"><title>Restoration request</title>
<h1>Restoration request</h1><form action="/" method="post">
<label>Mode <select name="mode"><option>clean</option><option>replace</option></select></label>
<label>Source <input name="source"></label><label>Background <input name="background"></label>
<button>Queue restoration</button></form>"""


from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def read_part(archive, name):
    """Parse an expected small XLSX XML part."""
    if archive.getinfo(name).file_size > 1_000_000:
        raise ValueError(f"workbook part is too large: {name}")
    return ET.fromstring(archive.read(name))


def shared_strings(archive):
    """Read the optional workbook shared-string table."""
    name = "xl/sharedStrings.xml"
    if name not in archive.namelist():
        return []
    return ["".join(node.itertext()) for node in read_part(archive, name).findall(NS + "si")]


def cell_text(cell, strings):
    """Read an inline, shared, or scalar spreadsheet cell."""
    if cell.get("t") == "inlineStr":
        return "".join(cell.find(NS + "is").itertext())
    value = cell.findtext(NS + "v", "")
    return strings[int(value)] if cell.get("t") == "s" else value


def submit(fields):
    """Validate a unified draft before returning its queued job."""
    mode = fields.get("mode", "").strip()
    source = fields.get("source", "").strip()
    background = fields.get("background", "").strip()
    if mode not in ("clean", "replace"):
        raise ValueError("choose clean or replace mode")
    if mode == "replace" and not (source and background):
        raise ValueError("replace requires source and background")
    if not source:
        raise ValueError("source is required")
    job = {"mode": mode, "source": source}
    if mode == "replace":
        job["background"] = background
    return {"queued": [job]}


def workbook(path):
    """Read the header and request row of the first worksheet."""
    with ZipFile(path) as archive:
        strings = shared_strings(archive)
        sheet = read_part(archive, "xl/worksheets/sheet1.xml")
        rows = {row.get("r"): row for row in sheet.findall(f"{NS}sheetData/{NS}row")}
        headers = {cell.get("r")[:-1]: cell_text(cell, strings) for cell in rows["1"]}
        return {headers[cell.get("r")[:-1]]: cell_text(cell, strings) for cell in rows["2"]}


class FormHandler(BaseHTTPRequestHandler):
    """Serve the local restoration request form."""

    def send(self, code, body, content_type):
        """Return a short response with an explicit media type."""
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        """Render the local form."""
        self.send(200, FORM, "text/html; charset=utf-8")

    def do_POST(self):
        """Parse a bounded form post and submit it through the contract."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError("invalid form length")
            fields = parse_qs(self.rfile.read(length).decode(), keep_blank_values=True,
                              max_num_fields=12)
            if any(len(values) != 1 for values in fields.values()):
                raise ValueError("duplicate form field")
            code, result = 201, submit({name: values[0] for name, values in fields.items()})
        except (ValueError, UnicodeError) as error:
            code, result = 422, {"error": str(error), "queued": []}
        self.send(code, json.dumps(result).encode(), "application/json")


def main():
    """Submit one workbook or host the loopback form."""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--xlsx")
    source.add_argument("--port", type=int)
    args = parser.parse_args()
    if args.port is not None:
        with HTTPServer(("127.0.0.1", args.port), FormHandler) as server:
            print(f"http://127.0.0.1:{server.server_port}/", flush=True)
            server.serve_forever()
        return 0
    try:
        print(json.dumps(submit(workbook(args.xlsx))))
    except (ValueError, OSError, KeyError, IndexError, BadZipFile, ET.ParseError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0
