"""Validate a flow graph and embed it in an offline HTML canvas."""

import argparse
import json
import re
from pathlib import Path


KINDS = {"action", "decision", "loop", "parallel", "error", "result", "boundary"}
MARKER = "__FLOW_DATA__"
TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "canvas.html"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value, label):
    require(isinstance(value, str) and value.strip(), f"{label}: expected non-empty text")
    return value


def sequence(value, label, *, allow_empty=False):
    require(isinstance(value, list) and (allow_empty or value), f"{label}: expected an array")
    return value


def fields(item, names, label):
    require(isinstance(item, dict), f"{label}: expected an object")
    for name in names.split():
        text(item.get(name), f"{label}.{name}")


def unique(item_id, ids, label):
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]*", item_id), f"{label}: invalid ID '{item_id}'")
    require(item_id not in ids, f"{label}: duplicate ID '{item_id}'")
    ids.add(item_id)


def validate(flow):
    fields(flow, "lang title intro scope", "flow")
    require(re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", flow["lang"]), "flow.lang: expected a language tag")
    areas, contexts, blocks = set(), set(), set()
    targets = {}

    for area in sequence(flow.get("areas"), "areas"):
        fields(area, "id label description", "area")
        unique(area["id"], areas, "area")
    for context in sequence(flow.get("contexts"), "contexts"):
        fields(context, "id label title description", "context")
        unique(context["id"], contexts, "context")
        for block in sequence(context.get("blocks"), f"{context['id']}.blocks"):
            fields(block, "id area kind title detail", "block")
            block_id = block["id"]
            unique(block_id, blocks, "block")
            require(block["area"] in areas, f"{block_id}: unknown area '{block['area']}'")
            require(block["kind"] in KINDS, f"{block_id}: unknown kind '{block['kind']}'")
            for source in sequence(block.get("sources"), f"{block_id}.sources"):
                fields(source, "file", f"{block_id}.source")
                path = source["file"].replace("\\", "/")
                require(not path.startswith(("/", "~")) and ":" not in path, f"{block_id}: use a relative source path")
                require("line" in source or "symbol" in source, f"{block_id}: add a source line or symbol")
                if "line" in source:
                    require(type(source["line"]) is int and source["line"] > 0, f"{block_id}: invalid source line")
                if "symbol" in source:
                    text(source["symbol"], f"{block_id}.source.symbol")
            targets[block_id] = []
            for edge in sequence(block.get("exits"), f"{block_id}.exits", allow_empty=True):
                fields(edge, "to label", f"{block_id}.exit")
                targets[block_id].append(edge["to"])

    for block_id, destinations in targets.items():
        for destination in destinations:
            require(destination in blocks, f"{block_id}: exit targets unknown block '{destination}'")

    pending = list(sequence(flow.get("entries"), "entries"))
    seen = set()
    while pending:
        block_id = text(pending.pop(), "entry")
        require(block_id in blocks, f"Unknown entry '{block_id}'")
        if block_id not in seen:
            seen.add(block_id)
            pending.extend(targets[block_id])
    require(seen == blocks, f"Unreachable blocks: {', '.join(sorted(blocks - seen))}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing HTML output")
    args = parser.parse_args()
    try:
        require(args.output.suffix.lower() == ".html", "Output must use the .html extension")
        require(args.input.resolve() != args.output.resolve(), "Input and output must be different files")
        flow = json.loads(args.input.read_text(encoding="utf-8-sig"))
        validate(flow)
        template = TEMPLATE.read_text(encoding="utf-8")
        require(template.count(MARKER) == 1, "The canvas template must contain exactly one data marker")
        payload = json.dumps(flow, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
        with args.output.open("w" if args.overwrite else "x", encoding="utf-8") as output:
            output.write(template.replace(MARKER, payload))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot render canvas: {error}\n")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
