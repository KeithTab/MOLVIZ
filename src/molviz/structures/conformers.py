"""Read deposited 3D CTfile geometry for display. Never infer bonds or coordinates."""

from math import dist, isfinite
from pathlib import Path

from .selection import Atom, Structure

ELEMENTS = frozenset("""
H D T He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn
Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr
Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra
Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og
""".split())


def _record(path, number):
    """Keep only the selected connection table, never titles or SDF data fields in a snapshot."""
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Select a MOL or SDF file under 64 MiB.")
    count, lines, active, ended = 0, [], False, False
    with path.open("rb") as stream:
        for raw in stream:
            if raw.strip() == b"$$$$":
                if active:
                    count += 1
                active = False
                continue
            active |= bool(raw.strip())
            if count + 1 == number and not ended:
                if len(lines) >= 65536 or len(raw) > 65536:
                    raise ValueError("The selected MOL connection table is too large.")
                line = raw.rstrip(b"\r\n").decode("latin-1")
                lines.append(line)
                ended = line.rstrip() == "M  END"
    count += int(active)
    if not 1 <= number <= count:
        raise ValueError(f"Select a molecule record in 1..{count}." if count else "Empty molecule file.")
    if not ended or len(lines) < 5:
        raise ValueError("Incomplete MOL or SDF record. Check its header and M  END line.")
    return lines, count


def _counts(n, m):
    if not (1 <= n <= 10000 and 0 <= m <= 30000):
        raise ValueError("Select a 3D molecule with 1–10000 atoms and at most 30000 bonds.")


def _v2000(lines):
    n, m = int(lines[3][:3]), int(lines[3][3:6])
    _counts(n, m)
    if len(lines) < 5 + n + m:
        raise ValueError("Truncated MOL atom or bond block.")
    atoms, bonds, charges = {}, [], {}
    for i, row in enumerate(lines[4:4+n], 1):
        xyz = tuple(float(row[k:k+10]) for k in (0, 10, 20))
        code = int(row[36:39].strip() or 0)
        if not 0 <= code <= 7:
            raise ValueError("Unknown MOL charge code.")
        atoms[i] = row[31:34].strip(), xyz
        charges[i] = 4 - code if code else 0
    for row in lines[4+n:4+n+m]:
        bonds.append((int(row[:3]), int(row[3:6]), int(row[6:9])))
    overridden = False
    for row in lines[4+n+m:-1]:
        if row.startswith(("M  CHG", "M  RAD")):
            if not overridden:
                charges.clear()
                overridden = True
            if row.startswith("M  CHG"):
                values = list(map(int, row[6:].split()))
                if not values or not 1 <= values[0] <= 8 or len(values) != 1 + 2 * values[0]:
                    raise ValueError("Malformed M  CHG property.")
                charges.update(zip(values[1::2], values[2::2]))
    return atoms, bonds, charges


def _v3000(lines):
    """Simple V30 atom/bond tables with explicit integer IDs and formal charges."""
    rows = []
    for row in lines[4:-1]:
        if not row.startswith("M  V30 ") or row.endswith("-"):
            raise ValueError("Use a simple V3000 connection table without continued lines.")
        rows.append(row[7:].split())
    if (len(rows) < 5 or rows[0] != ["BEGIN", "CTAB"] or rows[-1] != ["END", "CTAB"]
            or rows[1][:1] != ["COUNTS"] or rows[2] != ["BEGIN", "ATOM"]):
        raise ValueError("Check the V3000 counts and atom table.")
    n, m = int(rows[1][1]), int(rows[1][2])
    _counts(n, m)
    if (rows[3+n] != ["END", "ATOM"] or
            (m and (rows[4+n] != ["BEGIN", "BOND"] or rows[5+n+m] != ["END", "BOND"]))):
        raise ValueError("Inconsistent V3000 counts.")
    tail = rows[5+n+m+1:-1] if m else rows[4+n:-1]
    if not m and tail[:2] == [["BEGIN", "BOND"], ["END", "BOND"]]:
        tail = tail[2:]
    if tail and (tail[0] != ["BEGIN", "COLLECTION"] or tail[-1] != ["END", "COLLECTION"]
                 or any(part[:1] in (["BEGIN"], ["END"]) for part in tail[1:-1])):
        raise ValueError("Unsupported or mismatched V3000 block.")
    atoms, bonds, charges, seen = {}, [], {}, set()
    for row in rows[3:3+n]:
        i = int(row[0])
        if i in atoms or not 1 <= i <= 2147483647 or len(row) < 6:
            raise ValueError("Invalid or duplicate V3000 atom ID.")
        atoms[i] = row[1], tuple(map(float, row[2:5]))
        for prop in row[6:]:
            if prop.startswith("CHG="):
                charges[i] = int(prop[4:])
    for row in rows[5+n:5+n+m]:
        idx = int(row[0])
        if idx < 1 or idx in seen or any(x.startswith("ENDPTS=") for x in row):
            raise ValueError("Invalid, duplicate or multi-center V3000 bond.")
        seen.add(idx)
        bonds.append((int(row[2]), int(row[3]), int(row[1])))
    return atoms, bonds, charges


def load_conformer(path, spec):
    """BioFig molecule display semantics applied to an existing 3D record only."""
    if spec.get("chain", "*") != "*":
        raise ValueError("MOL and SDF files use a record number instead of a chain.")
    number = spec.get("model", 1)
    lines, count = _record(Path(path), number)
    version = lines[3].rstrip()[-5:]
    if version not in ("V2000", "V3000"):
        raise ValueError("Supply a 3D V2000 or V3000 MOL or SDF file.")
    try:
        atoms, bonds, charges = (_v2000 if version == "V2000" else _v3000)(lines)
    except (IndexError, ValueError) as err:
        raise ValueError(f"Invalid {version} connection table. {err}") from err
    for symbol, xyz in atoms.values():
        if symbol.capitalize() not in ELEMENTS:
            raise ValueError("Use element symbols in the MOL atom table. Query atoms are unsupported.")
        if any(not isfinite(x) or abs(x) > 1e6 for x in xyz):
            raise ValueError("Invalid coordinates in the selected conformer.")
    if any(i not in atoms or not -15 <= q <= 15 for i, q in charges.items()):
        raise ValueError("Invalid MOL atom charge or atom ID.")
    dim = lines[1][20:22].upper()
    if dim == "2D" or (dim != "3D" and all(xyz[2] == 0 for _, xyz in atoms.values())):
        raise ValueError("2D or unspecified drawing. Supply a verified 3D MOL or SDF conformer.")
    edges = {}
    for i, j, order in bonds:
        key = tuple(sorted((i, j)))
        if i not in atoms or j not in atoms or i == j or key in edges:
            raise ValueError("Invalid or duplicate bond in the molecule.")
        if order not in (1, 2, 3, 4):
            raise ValueError("Use explicit single, double, triple or aromatic bonds.")
        if dist(atoms[i][1], atoms[j][1]) < .001:
            raise ValueError("Coincident bonded atoms in the molecule.")
        edges[key] = order
    center = tuple(sum(a) / len(atoms) for a in zip(*(p for _, p in atoms.values())))
    selected = [Atom(i, f"{e}{i}", "MOL", "", 1, "", 0, True, e.upper(),
                     tuple(x - c for x, c in zip(p, center))) for i, (e, p) in atoms.items()]
    axes = list(zip(*(a.xyz for a in selected)))
    return Structure(selected, {}, (), list(edges), (tuple(map(min, axes)), tuple(map(max, axes))), center,
                     chemistry=dict(record=number, records=count, bond_orders=list(edges.values()),
                                    formal_charges=[charges.get(i, 0) for i in atoms]))
