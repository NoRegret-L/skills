#!/usr/bin/env python3
"""Single source of truth for the academic three-line table contract.

The HTML preview and the editable PPTX table must obey the same semantics:

* only top/bottom thick rules and a thin header separator; no vertical rules;
* no colored cell backgrounds or row banding;
* emphasis is font-only -- best = bold, second = underline -- with no color.

Ranking is never inferred from numbers or colors here. ``emphasis_manifest``
takes explicit best/second values derived from the metric definition and the
source table; ``verify_table_emphasis`` checks a python-pptx table against a
manifest and the three-line geometry.
"""
from html import escape

from lxml import etree
from pptx.oxml.ns import qn

# Thick = 25400 EMU (2 pt), thin = 12700 EMU (1 pt), matching replace_table.py.
RULE_THICK = 25400
RULE_THIN = 12700
RULE_INK = "20242B"
WHITE = "FFFFFF"

# Text colors used by replace_table.py; kept here so verification stays in sync.
HEADER_TEXT_COLOR = "083F86"
BODY_TEXT_COLOR = "20242B"

# Approved role -> px scale from references/design-tokens.json. The table
# preview uses the "table" role px; callers pass the resolved family/px.
APPROVED_FONT_PX = {
    "cover": 116, "title": 72, "body": 42, "subheading": 42, "number": 42,
    "equation": 42, "secondary": 36, "table": 36, "diagram": 36,
    "section": 30, "caption": 30, "references": 30, "page": 30,
}

# Three-line CSS fragment. Only structural rules and font-only emphasis;
# deliberately no background colors, no vertical borders, no row banding.
THREE_LINE_CSS = (
    ".academic-table{border-collapse:collapse;width:690px;table-layout:fixed;"
    "border-top:2px solid #20242B;border-bottom:2px solid #20242B;"
    "color:#20242B}"
    ".academic-table th,.academic-table td{border-left:0;border-right:0;"
    "padding:15px;text-align:center}"
    ".academic-table th:first-child,.academic-table td:first-child{text-align:left}"
    ".academic-table th{font-weight:700;border-bottom:1px solid #20242B}"
    ".academic-table [data-emphasis=\"best\"]{font-weight:700}"
    ".academic-table [data-emphasis=\"second\"]{text-decoration:underline}"
)


def _validate_font_px(font_px):
    if isinstance(font_px, bool) or not isinstance(font_px, int) or font_px <= 0:
        raise ValueError("font_px must be a positive integer")


def _validate_data(data):
    if (not isinstance(data, list) or len(data) < 2 or not data[0]
            or any(not isinstance(row, list) or len(row) != len(data[0])
                   or any(not isinstance(cell, str) for cell in row)
                   for row in data)):
        raise ValueError("Rectangular string data with header and body required")


def _validate_emphasis(emphasis, data):
    """Validate a caller-supplied ranking manifest for the preview marker."""
    if emphasis is None:
        return {"best_rows": frozenset(), "second_rows": frozenset(),
                "best_cells": frozenset(), "second_cells": frozenset()}
    if not isinstance(emphasis, dict):
        raise ValueError("emphasis must be a dict")
    if emphasis.get("direction") not in ("higher", "lower"):
        raise ValueError("emphasis.direction must be 'higher' or 'lower'")
    if not isinstance(emphasis.get("metric"), str) or not emphasis["metric"].strip():
        raise ValueError("emphasis.metric is required")

    nrows, ncols = len(data), len(data[0])

    def rows(key):
        items = emphasis.get(key)
        if items is None:
            return frozenset()
        if not isinstance(items, (list, tuple)):
            raise ValueError("emphasis.%s must be a list" % key)
        out = set()
        for item in items:
            if isinstance(item, bool) or not isinstance(item, int):
                raise ValueError("emphasis.%s entries must be integer row indices" % key)
            if not 1 <= item < nrows:
                raise ValueError("emphasis.%s row index %d is not a data row" % (key, item))
            out.add(item)
        return frozenset(out)

    def cells(key):
        items = emphasis.get(key)
        if items is None:
            return frozenset()
        if not isinstance(items, (list, tuple)):
            raise ValueError("emphasis.%s must be a list" % key)
        out = set()
        for item in items:
            if (not isinstance(item, (list, tuple)) or len(item) != 2
                    or any(isinstance(v, bool) or not isinstance(v, int) for v in item)):
                raise ValueError("emphasis.%s entries must be [row, col]" % key)
            ri, ci = item
            if not 1 <= ri < nrows or not 0 <= ci < ncols:
                raise ValueError("emphasis.%s cell %s is out of range" % (key, item))
            out.add((ri, ci))
        return frozenset(out)

    result = {
        "best_rows": rows("best_rows"), "second_rows": rows("second_rows"),
        "best_cells": cells("best_cells"), "second_cells": cells("second_cells"),
    }
    best = set(result["best_rows"]) | set(result["best_cells"])
    second = set(result["second_rows"]) | set(result["second_cells"])
    if not best:
        raise ValueError("emphasis needs a best row or cell")
    if best & second:
        raise ValueError("best and second ranking must not overlap")
    return result


def table_preview_html(data, font_px, font_family, emphasis=None):
    """Return a full standalone HTML fragment for the runner's table screenshot.

    ``font_family`` is inserted verbatim into a CSS font-family declaration;
    pass a trusted family name from the skill's approved tokens. Cell text is
    escaped. Cells selected by the manifest get ``data-emphasis`` markers;
    the visual emphasis comes only from ``THREE_LINE_CSS`` (bold/underline,
    no color).
    """
    _validate_data(data)
    _validate_font_px(font_px)
    if not isinstance(font_family, str) or not font_family.strip():
        raise ValueError("font_family must be a non-empty string")
    em = _validate_emphasis(emphasis, data)

    def mark(ri, ci):
        if ri in em["best_rows"] or (ri, ci) in em["best_cells"]:
            return ' data-emphasis="best"'
        if ri in em["second_rows"] or (ri, ci) in em["second_cells"]:
            return ' data-emphasis="second"'
        return ""

    parts = ["<!doctype html><html><head><meta charset=\"utf-8\"><style>",
             "body{margin:0;background:#FFFFFF}",
             ".academic-table{font-family:%s;font-size:%dpx}" % (font_family, font_px),
             THREE_LINE_CSS,
             "</style></head><body><table class=\"academic-table\">"]
    for ri, row in enumerate(data):
        parts.append("<tr>")
        tag = "th" if ri == 0 else "td"
        for ci, value in enumerate(row):
            parts.append("<%s%s>%s</%s>" % (tag, mark(ri, ci), escape(str(value)), tag))
        parts.append("</tr>")
    parts.append("</table></body></html>")
    return "".join(parts)


def emphasis_manifest(data, metric, direction, best_values, second_values):
    """Build a replace_table emphasis dict from an explicit metric listing.

    Row numbers are indices into ``data`` (header = 0). A value matches a data
    row when it equals the cell in the row for ``metric``'s column; all
    matching rows are returned, so ties produce multiple entries. Only the
    supplied value lists are compared to the data -- this function never
    ranks by array size or numeric magnitude.
    """
    _validate_data(data)
    if not isinstance(metric, str) or not metric.strip():
        raise ValueError("metric is required")
    if direction not in ("higher", "lower"):
        raise ValueError("direction must be 'higher' or 'lower'")
    header = data[0]
    if header.count(metric) != 1:
        raise ValueError("metric must match exactly one header column")
    col = header.index(metric)

    def to_rows(values, label):
        if not isinstance(values, (list, tuple)) or not values:
            raise ValueError("%s must be a non-empty list" % label)
        rows = []
        for value in values:
            matched = [ri for ri in range(1, len(data)) if data[ri][col] == value]
            if not matched:
                raise ValueError("%s value %r not found in column %r" % (label, value, metric))
            for ri in matched:
                if ri not in rows:
                    rows.append(ri)
        return rows

    best_rows = to_rows(best_values, "best_values")
    second_rows = to_rows(second_values, "second_values")
    overlap = set(best_rows) & set(second_rows)
    if overlap:
        raise ValueError("best and second rows must not overlap: %s" % sorted(overlap))
    return {"metric": metric, "direction": direction,
            "best_rows": best_rows, "second_rows": second_rows}


def verify_table_emphasis(shape, manifest_emphasis):
    """Verify a python-pptx table shape against a three-line-table manifest.

    Checks: header runs bold-only; best runs bold and not underlined; second
    runs underlined and not bold; no colored cell fill; lnL/lnR noFill with
    thick top/bottom (25400) and thin header bottom (12700) rules; and data
    text matches the ``cells`` payload carried in the manifest.
    """
    issues = []

    def fail(message):
        issues.append(message)

    if not hasattr(shape, "table"):
        return {"status": "FAIL", "issues": ["shape is not a table"]}

    manifest = manifest_emphasis or {}
    cells = manifest.get("cells")
    if cells is None and isinstance(manifest_emphasis, dict) and "data" in manifest_emphasis:
        cells = manifest_emphasis["data"]
    if cells is None:
        fail("manifest has no cells/data to verify text against")

    emphasis = manifest.get("emphasis") if isinstance(manifest, dict) else None
    if isinstance(manifest_emphasis, dict):
        emphasis = emphasis or manifest_emphasis
    em = _validate_emphasis_safe(emphasis, issues)

    table = shape.table
    nrows, ncols = len(table.rows), len(table.columns)

    def row_set(key):
        value = em.get(key, ()) if em else ()
        if value is None:
            return set()
        return {int(v) for v in value}

    best_rows = row_set("best_rows")
    second_rows = row_set("second_rows")
    best_cells = {tuple(c) for c in (em.get("best_cells", ()) if em else ()) or ()}
    second_cells = {tuple(c) for c in (em.get("second_cells", ()) if em else ()) or ()}

    for ri in range(nrows):
        for ci in range(ncols):
            cell = table.cell(ri, ci)
            tcPr = cell._tc.get_or_add_tcPr()

            # Check every cell-level fill (tcPr may carry more than one).
            # Run-level text color lives under a:rPr and is intentionally ignored.
            for fill in tcPr.findall(qn("a:solidFill")):
                clr = fill.find(qn("a:srgbClr"))
                if clr is not None and clr.get("val") != WHITE:
                    fail("cell (%d,%d) has colored fill %s" % (ri, ci, clr.get("val")))

            for side in ("lnL", "lnR"):
                ln = tcPr.find(qn("a:" + side))
                if ln is None or ln.find(qn("a:noFill")) is None:
                    fail("cell (%d,%d) has a vertical rule on %s" % (ri, ci, side))

            top = tcPr.find(qn("a:lnT"))
            bottom = tcPr.find(qn("a:lnB"))
            if ri == 0 and (top is None or top.get("w") != str(RULE_THICK)):
                fail("header cell (%d,%d) missing thick top rule" % (ri, ci))
            if ri == 0 and (bottom is None or bottom.get("w") != str(RULE_THIN)):
                fail("header cell (%d,%d) missing thin separator rule" % (ri, ci))
            if ri == nrows - 1 and (bottom is None or bottom.get("w") != str(RULE_THICK)):
                fail("last row cell (%d,%d) missing thick bottom rule" % (ri, ci))

            para = cell.text_frame.paragraphs[0]
            if not para.runs:
                fail("cell (%d,%d) has no run" % (ri, ci))
                continue
            run = para.runs[0]
            bold = bool(run.font.bold)
            underline = bool(run.font.underline)

            if ri == 0:
                if not bold or underline:
                    fail("header run (%d,%d) must be bold-only" % (ri, ci))
            else:
                is_best = ri in best_rows or (ri, ci) in best_cells
                is_second = ri in second_rows or (ri, ci) in second_cells
                if is_best and (not bold or underline):
                    fail("best run (%d,%d) must be bold and not underlined" % (ri, ci))
                if is_second and (bold or not underline):
                    fail("second run (%d,%d) must be underlined and not bold" % (ri, ci))
                if not is_best and not is_second and (bold or underline):
                    fail("plain run (%d,%d) must be unstyled" % (ri, ci))

            if cells is not None:
                if ri >= len(cells) or ci >= len(cells[ri]):
                    fail("manifest cells shorter than table at (%d,%d)" % (ri, ci))
                elif cell.text != cells[ri][ci]:
                    fail("cell (%d,%d) text %r != manifest %r"
                         % (ri, ci, cell.text, cells[ri][ci]))

    return {"status": "PASS" if not issues else "FAIL", "issues": issues}


def _validate_emphasis_safe(emphasis, issues):
    """Best-effort manifest normalization for verification (never raises)."""
    if emphasis is None:
        return None
    if not isinstance(emphasis, dict):
        issues.append("emphasis must be a dict")
        return None
    direction = emphasis.get("direction")
    if direction is not None and direction not in ("higher", "lower"):
        issues.append("emphasis.direction must be 'higher' or 'lower'")
    return emphasis
