import os

import numpy as np
import pytest

from medidrone.instance import MEDIDRONE_PATH, TEAM_SEED, load_medidrone, make_medidrone, save_instance


@pytest.fixture(scope="module")
def inst():
    return make_medidrone(TEAM_SEED)


def test_spec(inst):
    assert (inst.n, inst.Q) == (100, 100)
    assert inst.K == -(-int(inst.demand.sum()) // 100) + 1
    assert inst.demand[0] == 0 and inst.demand[1:].min() >= 1 and inst.demand[1:].max() <= 30
    assert inst.demand.dtype.kind == "i"
    assert inst.coords[0].tolist() == [500.0, 500.0]
    assert inst.coords.min() >= 0 and inst.coords.max() <= 1000


def test_sides_and_depot(inst):
    assert (inst.side == (inst.coords[:, 0] >= 500)).all()
    assert inst.side[0] == 1                       # depot at x=500 is on the Asian side
    assert 0 < inst.side[1:].sum() < inst.n        # customers on both sides


def test_bosphorus_penalty_exact(inst):
    eu = np.sqrt(((inst.coords[:, None] - inst.coords[None]) ** 2).sum(-1))
    cross = inst.side[:, None] != inst.side[None, :]
    assert np.allclose(inst.dist - eu, 150.0 * cross)
    assert np.array_equal(inst.dist, inst.dist.T) and (np.diag(inst.dist) == 0).all()


def test_still_metric(inst):
    """Task 1.4: d'(i,j) <= d'(i,k) + d'(k,j) for every triple."""
    d = inst.dist
    for k in range(len(d)):                                      # d(i,j) <= d(i,k) + d(k,j)
        assert (d <= d[:, k][:, None] + d[k, :][None, :] + 1e-9).all()


def test_deterministic_and_seed_sensitive():
    a, b, c = make_medidrone(5), make_medidrone(5), make_medidrone(6)
    assert np.array_equal(a.coords, b.coords) and np.array_equal(a.demand, b.demand)
    assert not np.array_equal(a.coords, c.coords)


def test_save_load_roundtrip(inst, tmp_path):
    p = tmp_path / "m.json"
    save_instance(inst, str(p))
    back = load_medidrone(str(p))
    assert np.array_equal(back.coords, inst.coords) and np.array_equal(back.demand, inst.demand)
    assert np.array_equal(back.side, inst.side) and np.allclose(back.dist, inst.dist)
    assert (back.K, back.Q, back.n) == (inst.K, inst.Q, inst.n)


@pytest.mark.skipif(not os.path.exists(MEDIDRONE_PATH), reason="team instance file not generated")
def test_committed_file_is_valid():
    m = load_medidrone()
    assert (m.n, m.Q) == (100, 100) and m.side[0] == 1
