"""Přípony souborů projektu: hlavní `.beam`, volitelně `.json`."""
from __future__ import annotations

import os

from beamer.defaults import create_default_state
from beamer.project_io import (
    load_project, resolve_save_path, save_project, state_to_dict,
    suggested_project_path,
)


def test_save_as_suggests_beam_extension():
    assert suggested_project_path("projekt") == "projekt.beam"
    assert suggested_project_path("stary.json") == "stary.beam"
    assert suggested_project_path("novy.beam") == "novy.beam"
    assert suggested_project_path("kridlo.v2") == "kridlo.v2.beam"


def test_save_path_defaults_to_beam_and_respects_typed_json():
    assert resolve_save_path("nosnik") == "nosnik.beam"
    assert resolve_save_path("kridlo.v2") == "kridlo.v2.beam"
    assert resolve_save_path("nosnik.beam") == "nosnik.beam"
    assert resolve_save_path("nosnik.JSON") == "nosnik.JSON"


def test_selected_json_type_wins_over_suggested_extension():
    assert resolve_save_path("nosnik.beam", json_selected=True) == "nosnik.json"
    assert resolve_save_path("nosnik", json_selected=True) == "nosnik.json"
    assert resolve_save_path("kridlo.v2", json_selected=True) == "kridlo.v2.json"
    assert resolve_save_path("nosnik.json", json_selected=True) == "nosnik.json"


def test_project_round_trips_identically_in_both_extensions(tmp_path):
    state = create_default_state()
    for name in ("a.beam", "a.json"):
        path = os.path.join(str(tmp_path), name)
        save_project(state, path)
        assert state_to_dict(load_project(path)) == state_to_dict(state)
