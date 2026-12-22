"""Synthetic millimetre drawing and four-port balance fixture, not a production design.

Only the LINE, CIRCLE and TEXT subset of ASCII R12 used here is supported.
The two component envelopes exclude dimensions and annotation leaders.
"""
from decimal import Decimal
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory


def hatch(polygon):
    """Clip the lines y = x + k to a closed, stepped section."""
    for k in range(-35, 100, 8):
        hits = []
        for (x, y), (u, v) in zip(polygon, polygon[1:]):
            if (y - x < k) != (v - u < k):
                hits.append(x if x == u else y - k)
        hits.sort()
        for left, right in zip(hits[::2], hits[1::2]):
            yield (left, left + k), (right, right + k)


def generate(directory, *, section_origin=(110, 0), upper="0.021",
             crest_mm=250, mirror=False, last_branch=0.24999968):
    """Write independent exchange files. All geometry is in model-space mm."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    tags = [0, "SECTION", 2, "HEADER", 9, "$ACADVER", 1, "AC1009", 0, "ENDSEC",
            0, "SECTION", 2, "ENTITIES"]

    def line(layer, a, b, origin=(0, 0)):
        x, y = origin
        tags.extend([0, "LINE", 8, layer, 10, x+a[0], 20, y+a[1], 11, x+b[0], 21, y+b[1]])

    def outline(layer, vertices, origin=(0, 0)):
        for a, b in zip(vertices, vertices[1:] + vertices[:1]):
            line(layer, a, b, origin)

    def circle(x, y, r):
        tags.extend([0, "CIRCLE", 8, "MAIN_BORE", 10, x, 20, y, 40, r])

    plate = [(0, 0), (80, 0), (80, 94), (72, 100), (0, 100)]
    outline("MAIN_OUTLINE", [(80-x, y) for x, y in plate] if mirror else plate)
    for x in (10, 70):
        for y in (12, 88):
            circle(x, y, 3)
            line("MAIN_CENTER", (x-5, y), (x+5, y))
            line("MAIN_CENTER", (x, y-5), (x, y+5))
    circle(40, 50, 11)
    circle(40, 50, 13)
    line("MAIN_CENTER", (15, 50), (65, 50))
    line("MAIN_CENTER", (40, 25), (40, 75))
    spline = []
    for tooth in range(6):
        for angle, r in [(-12, 16), (-9, 19), (9, 19), (12, 16), (24, 16), (36, 16)]:
            a = math.radians(60 * tooth + angle)
            spline.append((round(40 + r*math.cos(a), 6), round(50 + r*math.sin(a), 6)))
    outline("MAIN_SPLINE", spline)

    # Four axial intervals, with the 22 mm seat between x=20 and x=32.
    for sign in (1, -1):
        profile = [(0, 50 + 50*sign), (40, 50 + 50*sign)]
        for x1, x2, radius in [(32, 40, 14), (20, 32, 11), (10, 20, 13), (0, 10, 16)]:
            profile.extend([(x2, 50 + sign*radius), (x1, 50 + sign*radius)])
        outline("SECTION_OUTLINE", profile, section_origin)
        for a, b in hatch(profile + profile[:1]):
            line("SECTION_HATCH", a, b, section_origin)
    line("SECTION_CENTER", (0, 50), (40, 50), section_origin)
    line("DIM", (26, 39), (47, 22), section_origin)
    line("DIM", (47, 22), (96, 22), section_origin)
    line("DIM", (26, 61), (47, 78), section_origin)
    sx, sy = section_origin
    for height, text in [(23, f"%%c22 H7 (+{upper} / 0)"), (78, "CYLINDRICITY 0.01")]:
        tags.extend([0, "TEXT", 8, "NOTES", 10, sx+48, 20, sy+height, 40, 2.5, 1, text])
    tags.extend([0, "ENDSEC", 0, "EOF"])
    (directory / "sheet.dxf").write_text("\n".join(map(str, tags)) + "\n", encoding="ascii")

    # Port order is inlet, load A, load B, recirculation. Elevations share one datum.
    manifold = {
        "peak_kg_s": [1, 0.4, 0.35, last_branch], "shutoff_kg_s": [0, 0, 0, 0],
        "peak_level_mm": 42, "shutoff_level_mm": 50,
        "relief_crest_mm": crest_mm, "dry_bus_mm": 85,
    }
    (directory / "manifold.json").write_text(json.dumps(manifold, indent=2), encoding="ascii")


def read_sheet(path):
    """Decode R12 group-code/value pairs directly from the saved file."""
    lines = path.read_text(encoding="ascii").splitlines()
    if len(lines) % 2:
        raise ValueError("truncated group pair")
    pairs = [(int(k), v.strip()) for k, v in zip(lines[::2], lines[1::2])]
    if pairs[:5] != [(0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1009"), (0, "ENDSEC")]:
        raise ValueError("expected R12 header")
    if pairs[5:7] != [(0, "SECTION"), (2, "ENTITIES")] or pairs[-2:] != [(0, "ENDSEC"), (0, "EOF")]:
        raise ValueError("invalid ENTITIES section")
    entities = []
    for code, value in pairs[7:-2]:
        if code == 0:
            if value not in ("LINE", "CIRCLE", "TEXT"):
                raise ValueError("unsupported entity")
            entities.append({0: value})
        elif not entities or code in entities[-1]:
            raise ValueError("malformed group")
        elif code in (1, 8):
            entities[-1][code] = value
        else:
            number = float(value)
            if not math.isfinite(number):
                raise ValueError("non-finite coordinate")
            entities[-1][code] = number
    return entities


def envelope(entities, prefix):
    points = []
    for e in entities:
        if not e[8].startswith(prefix):
            continue
        x, y = e[10], e[20]
        if e[0] == "LINE":
            points.extend([(x, y), (e[11], e[21])])
        elif e[0] == "CIRCLE" and e[40] > 0:
            r = e[40]
            points.extend([(x-r, y-r), (x+r, y+r)])
        else:
            raise ValueError("invalid view geometry")
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def audit(directory):
    """No generator parameters or stored verdicts enter this read-back."""
    directory = Path(directory)
    entities = read_sheet(directory / "sheet.dxf")
    failures = []
    if len(entities) != 101:
        failures.append("entity_count")
    x, y, right, top = envelope(entities, "MAIN_")
    sx, sy, sr, st = envelope(entities, "SECTION_")
    sizes = [[right-x, top-y], [sr-sx, st-sy]]
    if sizes != [[80, 100], [40, 100]]:
        failures.append("view_size")
    overlap = [max(0, min(right, sr) - max(x, sx)), max(0, min(top, st) - max(y, sy))]
    if all(overlap):
        failures.append("view_overlap")
    else:
        overlap = [0, 0]

    # Check the actual top-right bevel and both stepped walls in local coordinates.
    def edges(layer, x0, y0):
        return {frozenset(((e[10]-x0, e[20]-y0), (e[11]-x0, e[21]-y0)))
                for e in entities if e[8] == layer and e[0] == "LINE"}

    if frozenset(((80, 94), (72, 100))) not in edges("MAIN_OUTLINE", x, y):
        failures.append("chamfer_orientation")
    walls = edges("SECTION_OUTLINE", sx, sy)
    if not all(frozenset(((a, h), (b, h))) in walls
               for a, b, low, high in [(0, 10, 34, 66), (10, 20, 37, 63),
                                       (20, 32, 39, 61), (32, 40, 36, 64)]
               for h in (low, high)):
        failures.append("section_bore")
    circles = {(e[10]-x, e[20]-y, e[40]) for e in entities if e[0] == "CIRCLE" and e[8] == "MAIN_BORE"}
    if (40, 50, 11) not in circles:
        failures.append("bore_diameter")
    notes = [e[1].replace("%%c", "Ø") for e in entities if e[0] == "TEXT" and e[8] == "NOTES"]
    fits = [s for s in notes if s.startswith("Ø")]
    if fits != ["Ø22 H7 (+0.021 / 0)"]:
        failures.append("bore_fit")
    if "CYLINDRICITY 0.01" not in notes:
        failures.append("geometric_tolerance")

    spec = json.loads((directory / "manifold.json").read_text(encoding="ascii"), parse_float=Decimal)
    peak, off = spec["peak_kg_s"], spec["shutoff_kg_s"]
    if len(peak) != 4 or len(off) != 4 or not all(q > 0 for q in peak) or any(off):
        failures.append("port_state")
    residual = abs(peak[0] - sum(peak[1:]))
    if not residual < Decimal("1e-6"):
        failures.append("mass_balance")
    head = spec["relief_crest_mm"] - spec["shutoff_level_mm"]
    if not head >= 185:
        failures.append("shutoff_head")
    clearance = spec["dry_bus_mm"] - max(spec["peak_level_mm"], spec["shutoff_level_mm"])
    if not clearance > 0:
        failures.append("dry_side")
    return {"entities": len(entities), "views_mm": sizes, "overlap_mm": overlap,
            "fit": fits, "mass_residual_kg_s": float(residual), "shutoff_head_mm": float(head),
            "dry_clearance_mm": float(clearance), "failures": failures}


def run():
    cases = {
        "reference": ({}, []),
        "drift": (dict(section_origin=(56, 7), upper="0.035", crest_mm=190),
                  ["view_overlap", "bore_fit", "shutoff_head"]),
        "mirrored": (dict(mirror=True), ["chamfer_orientation"]),
        "unbalanced": (dict(last_branch=0.249999), ["mass_balance"]),
    }
    receipts = {}
    with TemporaryDirectory() as tmp:
        for name, (params, expected) in cases.items():
            directory = Path(tmp) / name
            generate(directory, **params)
            result = audit(directory)
            if result["failures"] != expected:
                raise ValueError(f"unexpected {name} verdict: {result}")
            receipts[name] = result
    drift = receipts["drift"]
    if (drift["overlap_mm"] != [24, 93] or drift["shutoff_head_mm"] != 140
            or drift["fit"] != ["Ø22 H7 (+0.035 / 0)"]):
        raise ValueError("drift witness changed")
    return receipts


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
