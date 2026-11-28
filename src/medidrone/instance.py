"""CVRP instance + TSPLIB/CVRPLIB parser."""
import csv
import json
import math
import os
import re
from dataclasses import dataclass, replace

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


def _bks_table(path: str) -> dict[str, float]:
    """Best-known values from a bks.csv next to the .vrp file (name,bks,source). They override the file header,
    which for some CVRPLIB files holds an older value (A-n60-k9: 1408 instead of 1354)."""
    f = os.path.join(os.path.dirname(path), "bks.csv")
    if not os.path.exists(f):
        return {}
    with open(f, newline="") as fh:
        return {r["name"]: float(r["bks"]) for r in csv.DictReader(fh)}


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
        bks=_bks_table(path).get(name, float(b.group(1)) if b else None),
    )


# ---- MediDrone team instance ------------------------------------------------------------------

TEAM_SEED = 11019          # sum of the last 4 digits of the team members' student IDs (see report)
MEDIDRONE_PATH = "data/medidrone/medidrone-n100.json"


def _with_bosphorus(inst: Instance, penalty: float) -> Instance:
    """d'(i,j) = d(i,j) + penalty if i and j are on different sides. Still a metric (proof in the report)."""
    cross = inst.side[:, None] != inst.side[None, :]
    return replace(inst, dist=inst.dist + penalty * cross)


def make_medidrone(seed: int = TEAM_SEED, n: int = 100, penalty: float = 150.0, sigma: float = 60.0) -> Instance:
    """1000x1000 square, depot at the centre, Europe = x < 500, Asia = x >= 500 (so the depot is on the Asian side).

    4-6 Gaussian clusters (at least one centre on each side) hold 80% of the customers, the other 20% are
    uniform. Demands are uniform integers in [1, 30], Q = 100, K = ceil(sum(q) / Q) + 1.
    """
    rng = np.random.default_rng(seed)
    k = int(rng.integers(4, 7))
    while True:
        centers = rng.uniform(100, 900, size=(k, 2))
        if (centers[:, 0] < 500).any() and (centers[:, 0] >= 500).any():
            break
    n_uniform = round(0.2 * n)
    assign = np.arange(n - n_uniform) % k                      # every cluster is non-empty
    clustered = centers[assign] + rng.normal(0, sigma, size=(n - n_uniform, 2))
    uniform = rng.uniform(0, 1000, size=(n_uniform, 2))
    coords = np.vstack([[500.0, 500.0], np.clip(np.vstack([clustered, uniform]), 0, 1000).round(2)])
    demand = np.concatenate([[0], rng.integers(1, 31, size=n)])
    Q = 100
    K = math.ceil(int(demand.sum()) / Q) + 1
    side = (coords[:, 0] >= 500).astype(np.int8)
    inst = build_instance(f"medidrone-n{n}", coords, demand, Q, K, nint=False, side=side)
    return _with_bosphorus(inst, penalty)


def save_instance(inst: Instance, path: str, penalty: float = 150.0) -> None:
    with open(path, "w") as f:
        json.dump({"name": inst.name, "Q": inst.Q, "K": inst.K, "penalty": penalty,
                   "coords": inst.coords.tolist(), "demand": inst.demand.tolist(),
                   "side": inst.side.tolist()}, f)


def load_medidrone(path: str = MEDIDRONE_PATH) -> Instance:
    """Load the committed team instance. Everyone must use this file, not regenerate it
    (random streams can differ between numpy versions)."""
    with open(path) as f:
        d = json.load(f)
    inst = build_instance(d["name"], d["coords"], d["demand"], d["Q"], d["K"], nint=False,
                          side=np.asarray(d["side"], dtype=np.int8))
    return _with_bosphorus(inst, d["penalty"])


if __name__ == "__main__":      # python -m medidrone.instance  -> (re)writes the team instance file
    save_instance(make_medidrone(), MEDIDRONE_PATH)
    print("wrote", MEDIDRONE_PATH)
