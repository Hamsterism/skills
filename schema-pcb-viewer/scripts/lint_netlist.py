#!/usr/bin/env python3
"""Arithmetic checks on a netlist CSV before it becomes a pinmap.

CSV columns (header names are matched case-insensitively, order-free):
  net, component, pin            required
  sheet, evidence, confidence    optional

Usage:
  python lint_netlist.py netlist.csv [--md check.md] [--min-endpoints 2]

Prints a summary and lists: single-endpoint nets, pins assigned to more than one
net, duplicate rows, missing fields and invalid confidence values, plus a
per-component pin count for cross-checking against datasheet pinouts.

Exit code: 0 = clean, 1 = issues found (this is a signal, not a crash),
2 = unusable input.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

REQUIRED = ("net", "component", "pin")
VALID_CONF = {"a", "b", "c"}
CONF_ALIASES = {"": "", "n/a": "", "na": "", "-": ""}


def normalize(header: str) -> str:
    return header.strip().lower().replace(" ", "_")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csvfile", type=Path, help="netlist CSV")
    parser.add_argument("--md", type=Path, default=None, help="also write a Markdown report")
    parser.add_argument(
        "--min-endpoints",
        type=int,
        default=2,
        help="nets with fewer distinct endpoints are flagged (default 2)",
    )
    args = parser.parse_args()

    if not args.csvfile.is_file():
        sys.exit(f"error: CSV not found: {args.csvfile}")

    try:
        text = args.csvfile.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        sys.exit(
            f"error: {args.csvfile} is not UTF-8; re-save it as UTF-8 (BOM allowed)"
        )

    reader = csv.DictReader(text.splitlines())
    if not reader.fieldnames:
        sys.exit("error: CSV has no header row")
    field_map = {normalize(name): name for name in reader.fieldnames}
    missing = [col for col in REQUIRED if col not in field_map]
    if missing:
        sys.exit(
            f"error: missing required column(s): {', '.join(missing)}; "
            f"found: {', '.join(reader.fieldnames)}"
        )

    rows: list[dict] = []
    bad_rows: list[str] = []
    for line_no, raw in enumerate(reader, start=2):
        record = {key: (raw.get(orig) or "").strip() for key, orig in field_map.items()}
        net, comp, pin = record["net"], record["component"], record["pin"]
        if not net or not comp or not pin:
            bad_rows.append(
                f"line {line_no}: missing field(s) "
                f"(net={net!r}, component={comp!r}, pin={pin!r})"
            )
            continue
        record["_line"] = str(line_no)
        rows.append(record)

    if not rows:
        sys.exit("error: no usable data rows")

    endpoints_by_net: dict[str, set[tuple[str, str]]] = defaultdict(set)
    nets_by_pin: dict[tuple[str, str], set[str]] = defaultdict(set)
    pins_by_component: dict[str, set[str]] = defaultdict(set)
    confidence_problems: list[str] = []
    duplicate_rows: list[str] = []

    seen_rows: Counter[tuple[str, str, str]] = Counter()
    lines_by_row: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    for record in rows:
        net = record["net"]
        comp = record["component"]
        pin = record["pin"]
        key = (net, comp, pin)
        seen_rows[key] += 1
        lines_by_row[key].append(record["_line"])
        endpoints_by_net[net].add((comp, pin))
        nets_by_pin[(comp, pin)].add(net)
        pins_by_component[comp].add(pin)
        conf = record.get("confidence", "").strip().lower()
        if conf not in VALID_CONF and conf not in CONF_ALIASES:
            confidence_problems.append(
                f"line {record['_line']}: {comp}.{pin} "
                f"confidence={record.get('confidence')!r} (expected A/B/C)"
            )

    for key, count in sorted(seen_rows.items()):
        if count > 1:
            duplicate_rows.append(
                f"{key[0]} / {key[1]}.{key[2]} appears {count} times "
                f"(lines {', '.join(lines_by_row[key])})"
            )

    single_endpoint = sorted(
        net
        for net, endpoints in endpoints_by_net.items()
        if len(endpoints) < args.min_endpoints
    )
    multi_net_pins = sorted(
        (comp, pin, sorted(nets))
        for (comp, pin), nets in nets_by_pin.items()
        if len(nets) > 1
    )

    issues = (
        bool(bad_rows)
        or bool(single_endpoint)
        or bool(multi_net_pins)
        or bool(duplicate_rows)
        or bool(confidence_problems)
    )

    lines: list[str] = []
    add = lines.append
    add("# Netlist check")
    add("")
    add(f"- Source: `{args.csvfile}`")
    add(f"- Rows: {len(rows)} (rejected: {len(bad_rows)})")
    add(f"- Nets: {len(endpoints_by_net)}")
    add(f"- Components: {len(pins_by_component)}")
    add(f"- Result: {'ISSUES FOUND' if issues else 'CLEAN'}")
    add("")
    add("## Systematic findings")
    add("")
    add(f"### Nets with fewer than {args.min_endpoints} endpoints ({len(single_endpoint)})")
    add("")
    if single_endpoint:
        for net in single_endpoint:
            comps = sorted(f"{c}.{p}" for c, p in endpoints_by_net[net])
            add(f"- `{net}` -> {', '.join(comps)}")
        add("")
        add("Test points and antennas are legitimately single-ended: explain each one.")
    else:
        add("- none")
    add("")
    add(f"### Pins wired to more than one net ({len(multi_net_pins)})")
    add("")
    if multi_net_pins:
        for comp, pin, nets in multi_net_pins:
            add(f"- {comp} pin {pin} -> net(s): {', '.join('`' + n + '`' for n in nets)}")
        add("")
        add("A pin may legitimately sit on several aliased net names; check aliases before calling it a conflict.")
    else:
        add("- none")
    add("")
    add(f"### Duplicate rows ({len(duplicate_rows)})")
    add("")
    if duplicate_rows:
        for item in duplicate_rows:
            add(f"- {item}")
    else:
        add("- none")
    add("")
    add(f"### Malformed rows ({len(bad_rows)})")
    add("")
    if bad_rows:
        for item in bad_rows:
            add(f"- {item}")
    else:
        add("- none")
    add("")
    add(f"### Suspicious confidence values ({len(confidence_problems)})")
    add("")
    if confidence_problems:
        for item in confidence_problems:
            add(f"- {item}")
    else:
        add("- none")
    add("")
    add("## Pins per component (cross-check against datasheet pinout)")
    add("")
    add("| Component | Pins seen |")
    add("|---|---|")
    for comp in sorted(pins_by_component):
        add(f"| {comp} | {len(pins_by_component[comp])} |")
    add("")

    report = "\n".join(lines)
    print(report)
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(report, encoding="utf-8")
        print(f"wrote {args.md}")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
