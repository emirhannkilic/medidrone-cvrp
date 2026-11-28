"""CVRP instance + TSPLIB/CVRPLIB parser."""
import re
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, eq=False)
class Instance:
    name: str
    n: int                      # number of customers (nodes are 0..n, 0 = depot)
    Q: int                      # vehicle capacity
    K: int                      # fleet size (at most K routes)
    demand: np.ndarray          # int64, len n+1, demand[0] == 0
    dist: np.ndarray            # float64, (n+1, n+1), symmetric
    coords: np.ndarray          # float64, (n+1, 2)
    side: np.ndarray | None = None   # medidrone only: 0 = Europe, 1 = Asia
    bks: float | None = None


def euclid_matrix(coords: np.ndarray, nint: bool) -> np.ndarray:
    diff = coords[:, None, :] - coords[None, :, :]
    d = np.sqrt((diff ** 2).sum(axis=-1))
    # CVRPLIB BKS values assume nearest-integer distances.
    return np.floor(d + 0.5) if nint else d


def build_instance(name, coords, demand, Q, K, nint=False, side=None, bks=None) -> Instance:
    coords = np.asarray(coords, dtype=np.float64)
    demand = np.asarray(demand, dtype=np.int64)
    n = len(coords) - 1
    if len(demand) != n + 1 or demand[0] != 0:
        raise ValueError("demand must have length n+1 with demand[0] == 0")
    if (demand[1:] <= 0).any() or (demand[1:] > Q).any():
        raise ValueError("every customer demand must be in [1, Q]")
    return Instance(name, n, int(Q), int(K), demand, euclid_matrix(coords, nint), coords, side, bks)


def load_vrp(path: str) -> Instance:
    """Parse a CVRPLIB (Augerat) .vrp file. Distances are rounded to nearest int."""
    header, section, coords, demand, depots = {}, None, {}, {}, []
    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if not line or line == "EOF":
                continue
            if line.endswith("_SECTION"):
                section = line[:-len("_SECTION")]
                continue
            if section is None or ":" in line:
                key, _, val = line.partition(":")
                header[key.strip()] = val.strip()
                section = None
                continue
            parts = line.split()
            if section == "NODE_COORD":
                coords[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif section == "DEMAND":
                demand[int(parts[0])] = int(parts[1])
            elif section == "DEPOT":
                depots.append(int(parts[0]))

    if header.get("EDGE_WEIGHT_TYPE") != "EUC_2D":
        raise ValueError(f"unsupported EDGE_WEIGHT_TYPE: {header.get('EDGE_WEIGHT_TYPE')}")
    ids = sorted(coords)
    if len(ids) != int(header["DIMENSION"]) or set(ids) != set(demand):
        raise ValueError("DIMENSION / NODE_COORD / DEMAND mismatch")
    if depots[:1] != [ids[0]]:
        raise ValueError("depot must be the first node")

    name = header["NAME"]
    m = re.search(r"-k(\d+)$", name)
    if m is None:
        raise ValueError(f"cannot read fleet size K from name {name!r}")
    comment = header.get("COMMENT", "")
    b = re.search(r"(?:Optimal|Best) value:\s*([\d.]+)", comment)
    return build_instance(
        name,
        [coords[i] for i in ids],
        [demand[i] for i in ids],
        int(header["CAPACITY"]),
        int(m.group(1)),
        nint=True,
        bks=float(b.group(1)) if b else None,
    )
