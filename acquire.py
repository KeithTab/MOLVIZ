"""Host-side acquisition for public coordinate files. Called on cache miss."""

import gzip
import os
import re
import sys
import tempfile
import urllib.request
from pathlib import Path


def download_map(identifier, cache):
    match = re.fullmatch(r"EMD-([0-9]{4,8})", identifier.upper())
    if not match:
        raise ValueError(
            "Supply an EMDB accession such as EMD-1234 or a local .mrc file."
        )
    number = match[1]
    identifier = "EMD-" + number
    url = f"https://ftp.ebi.ac.uk/pub/databases/emdb/structures/{identifier}/map/emd_{number}.map.gz"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as output:
        path = Path(output.name)
        try:
            with (
                urllib.request.urlopen(url, timeout=60) as stream,
                gzip.GzipFile(fileobj=stream) as incoming,
            ):
                header = incoming.read(1024)
                if len(header) != 1024 or header[208:212] != b"MAP ":
                    raise ValueError("EMDB response is missing its MRC header.")
                output.write(header)
                while chunk := incoming.read(1024 * 1024):
                    output.write(chunk)
                    if output.tell() > 2 * 1024**3:
                        raise ValueError(
                            "Supply maps larger than 2 GiB as local files."
                        )
            output.close()
            os.replace(path, cache / (identifier + ".mrc"))
        finally:
            output.close()
            path.unlink(missing_ok=True)


def download(identifier, cache, source="pdb"):
    if source == "map":
        return download_map(identifier, cache)
    if not re.fullmatch(r"[0-9][A-Za-z0-9]{3}", identifier):
        raise ValueError("Supply a four-character PDB ID or an existing PDB file")
    identifier = identifier.upper()
    suffix = {"pdb": "pdb", "mmcif": "cif"}[source]
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as handle:
        temp = Path(handle.name)
    try:
        url = f"https://files.rcsb.org/download/{identifier}.{suffix}"
        with urllib.request.urlopen(url, timeout=30) as response:
            payload = response.read(64 * 1024 * 1024 + 1)
        if len(payload) > 64 * 1024 * 1024:
            raise ValueError("Download exceeds 64 MiB. Supply a local coordinate file.")
        if source == "pdb":
            matches = (
                payload.startswith(b"HEADER")
                and payload[62:66] == identifier.encode()
                and any(line.startswith(b"ATOM  ") for line in payload.splitlines())
            )
        else:
            matches = (
                payload.split(None, 1)[:1] == [b"data_" + identifier.encode()]
                and b"_atom_site.Cartn_x" in payload
            )
        if not matches:
            raise ValueError(f"Downloaded PDB header does not identify {identifier}")
        temp.write_bytes(payload)
        os.replace(temp, cache / f"{identifier}.{suffix}")
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        download(
            sys.argv[1], Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "pdb"
        )
    except (OSError, ValueError, EOFError) as err:
        sys.exit(
            f"[MOLVIZ] Structure acquisition failed ({err}). Supply a local file with --pdb."
        )
