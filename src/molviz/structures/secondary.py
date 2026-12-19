"""Translate deposited secondary structure ranges into local backbone assignments.

Author numbers, insertion codes and label numbers are different namespaces.
A range is applied only within a single selected polymer segment. No assignment
is inferred from an image or transferred by index between different structures.
"""

from collections import Counter

from molviz.geometry import helix_runs


def clean(value):
    return "" if value in (None, ".", "?") else value


class Assignments:
    def __init__(self):
        self.ranges = []
        self.labels = {}

    def pdb(self, line, tag):
        i, j, digits = (19, 31, 5) if tag == "HELIX" else (21, 32, 4)
        try:
            def end(k):
                stop = k + 1 + digits
                return line[k], int(line[k + 1:stop]), line[stop:stop + 1].strip()

            self.ranges.append(("H" if tag == "HELIX" else "E", [("auth", end(i), end(j))]))
        except (IndexError, ValueError):
            # Optional incomplete records should not invalidate usable coordinates.
            return

    def cif_atom(self, atom, row):
        if not atom.hetero and atom.name == "CA":
            self.labels[atom.residue] = clean(row.get("label_seq_id"))

    def cif(self, category, row):
        if category == "_struct_conf" and not row.get("conf_type_id", "").upper().startswith("HELX"):
            return
        code = "H" if category == "_struct_conf" else "E"
        choices = []
        for domain in ("label", "auth"):
            def end(side):
                prefix = f"{side}_{domain}_"
                cid = clean(row.get(prefix + "asym_id"))
                seq = clean(row.get(prefix + "seq_id"))
                insertion = clean(row.get(f"pdbx_{side}_pdb_ins_code"))
                return cid, int(seq), insertion if domain == "auth" else ""

            try:
                first, last = end("beg"), end("end")
                if first[0] and first[0] == last[0]:
                    choices.append((domain, first, last))
            except (TypeError, ValueError):
                continue
        if choices:
            self.ranges.append((code, choices))

    def resolve(self, backbone):
        if not self.ranges:
            return {}
        result = {}
        # Use actual residue order, including nonconsecutive author numbering.
        lookups = {"auth": {}, "label": {}}
        for i, a in enumerate(backbone):
            lookups["auth"].setdefault((a.chain, a.seq, a.insertion), []).append(i)
            label = self.labels.get(a.residue)
            if label and label.lstrip("-").isdigit():
                lookups["label"].setdefault((a.segment, int(label), ""), []).append(i)
        for code, choices in self.ranges:
            # Prefer unambiguous label IDs. Try author IDs only as a fallback.
            for domain, first, last in choices:
                start = lookups[domain].get(first, ())
                stop = lookups[domain].get(last, ())
                if len(start) != 1 or len(stop) != 1 or start[0] > stop[0]:
                    continue
                a, b = backbone[start[0]], backbone[stop[0]]
                if (a.chain, a.segment) != (b.chain, b.segment):
                    continue
                for k in range(start[0], stop[0] + 1):
                    c = backbone[k]
                    if (a.chain, a.segment) == (c.chain, c.segment):
                        result.setdefault(c.residue, code)
                break
        return result


def trace_annotations(mol, traces):
    """A code string per intact trace, with an explicit source for the UI."""
    annotated = {res[:2] for res in mol.secondary}
    records = []
    for chain, indices in traces:
        ca = [mol.atoms[i] for i in indices]
        if ca[0].name != "CA":
            codes, method = "N" * len(ca), "nucleotide"
        elif (chain, ca[0].segment) in annotated:
            codes = "".join(mol.secondary.get(a.residue, "C") for a in ca)
            method = "deposited"
        else:
            # Conservative cartoon estimate, never label an estimated helix as deposited.
            spans = helix_runs([a.xyz for a in ca], 6.15)
            codes = ["C"] * len(ca)
            for start, end in spans:
                codes[start:end + 1] = ["H"] * (end + 1 - start)
            codes, method = "".join(codes), "estimated"
        records.append(dict(codes=codes, method=method))
    return records


def summary(records):
    counts = Counter("".join(record["codes"] for record in records))
    return dict(methods=dict(Counter(r["method"] for r in records)),
                helical=counts["H"], strand=counts["E"], other=counts["C"],
                nucleotide=counts["N"])
