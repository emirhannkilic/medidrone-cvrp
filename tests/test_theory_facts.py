import importlib

import numpy as np
import pytest

from medidrone.clarke_wright import clarke_wright
from medidrone.instance import build_instance, load_medidrone
from medidrone.viz import crossing_summary


@pytest.fixture
def facts(monkeypatch):
    monkeypatch.syspath_prepend("experiments")
    return importlib.import_module("theory_facts")


def test_min_crossings_by_hand(facts):
    # depot in Asia (x >= 500); Europe holds demand 60 + 50 = 110 > Q = 100, so two routes must go there
    coords = [(500, 500), (100, 500), (200, 800), (900, 500)]
    side = np.array([1, 0, 0, 1], dtype=np.int8)
    inst = build_instance("toy", coords, [0, 60, 50, 30], Q=100, K=3, side=side)
    assert facts.min_crossings(inst) == (2, 4)


def test_min_crossings_holds_for_a_real_solution(facts):
    team = load_medidrone()
    routes, crossings = facts.min_crossings(team)
    assert (routes, crossings) == (11, 22)                     # European demand 1024, Q = 100
    s = crossing_summary(team, clarke_wright(team))
    assert s["routes_crossing"] >= routes and s["crossings"] >= crossings
