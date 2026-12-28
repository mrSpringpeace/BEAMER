"""Uložení / načtení projektu (JSON v souboru `.beam` nebo `.json`)."""
from __future__ import annotations

import json
import os
from dataclasses import asdict

from .model import (
    Material, Support, Hinge, Load, LoadCase, LoadCombination,
    CrossSectionDef, SectionSegment, ProjectState, Body, ControlPoint, Property,
    migrate_combinations_to_loads,
)

PROJECT_FORMAT_VERSION = 2

# Obsah je v obou případech stejný JSON; `.beam` je hlavní přípona projektu,
# `.json` zůstává volitelná a kvůli starším projektům se dál otevírá.
PROJECT_EXT = ".beam"
JSON_EXT = ".json"
PROJECT_EXTS = (PROJECT_EXT, JSON_EXT)


def suggested_project_path(path: str) -> str:
    """Název nabízený v Uložit jako: vždy s příponou `.beam`."""
    stem, ext = os.path.splitext(path)
    return (stem if ext.lower() in PROJECT_EXTS else path) + PROJECT_EXT


def resolve_save_path(path: str, json_selected: bool = False) -> str:
    """Doplní příponu k cestě z dialogu Uložit jako.

    Výslovně zvolený typ JSON má přednost před nabídnutým `.beam`; jinak platí
    přípona, kterou uživatel napsal. Jiná koncovka (`kridlo.v2`) je součást názvu."""
    stem, ext = os.path.splitext(path)
    ext = ext.lower()
    if json_selected:
        return (stem if ext == PROJECT_EXT else path) + JSON_EXT if ext != JSON_EXT else path
    return path if ext in PROJECT_EXTS else path + PROJECT_EXT


def state_to_dict(state: ProjectState) -> dict:
    return {
        "format_version": PROJECT_FORMAT_VERSION,
        "length": state.length,
        "supports": [asdict(s) for s in state.supports],
        "hinges": [asdict(h) for h in state.hinges],
        "control_points": [asdict(c) for c in state.control_points],
        "load_cases": [asdict(c) for c in state.load_cases],
        "load_combinations": [asdict(c) for c in state.load_combinations],
        "loads": [asdict(l) for l in state.loads],
        "materials": [asdict(m) for m in state.materials],
        "selected_material_id": state.selected_material_id,
        "cross_section": asdict(state.cross_section),
        "sections": [asdict(s) for s in getattr(state, "sections", [])],
        "section_segments": [asdict(s) for s in state.section_segments],
        "properties": [asdict(p) for p in getattr(state, "properties", [])],
        "additional_factor": state.additional_factor,
        "plasticity_enabled": state.plasticity_enabled,
        "plasticity_method": state.plasticity_method,
        "rf_basis": getattr(state, "rf_basis", "min"),
        "sigma_red_mode": getattr(state, "sigma_red_mode", "exact"),
        "tau_mode": getattr(state, "tau_mode", "conservative"),
        "theory": state.theory,
        "torsion_theory": getattr(state, "torsion_theory", "saint-venant"),
        "selected_active_combination_id": state.selected_active_combination_id,
    }


def _csdef(d):
    if d is None:
        return None
    bodies_raw = d.get("bodies")
    bodies = None
    if bodies_raw:
        bodies = [
            Body(
                points=list(b.get("points") or []),
                holes=list(b.get("holes") or []),
                material_id=b.get("material_id"),
            )
            for b in bodies_raw
        ]
    return CrossSectionDef(
        type=d.get("type", "i_section"),
        params=d.get("params", {}),
        polygon_points=d.get("polygon_points"),
        polygon_holes=d.get("polygon_holes"),
        polygon_thickness=d.get("polygon_thickness"),
        polygon_closed=d.get("polygon_closed", False),
        bodies=bodies,
        shapes=d.get("shapes"),
        id=d.get("id"),
        name=d.get("name", ""),
        rotation=d.get("rotation", 0.0),
    )


def dict_to_state(d: dict) -> ProjectState:
    if not isinstance(d, dict):
        raise ValueError("Projekt BEAMER musí být objekt JSON.")
    format_version = d.get("format_version", 0)
    if not isinstance(format_version, int) or format_version < 0:
        raise ValueError("Projekt BEAMER má neplatnou verzi formátu.")
    if format_version > PROJECT_FORMAT_VERSION:
        raise ValueError(
            f"Projekt používá novější formát {format_version}; "
            f"tato verze podporuje nejvýše {PROJECT_FORMAT_VERSION}."
        )
    cs = d.get("cross_section", {})
    st = ProjectState(
        length=d.get("length", 2000),
        supports=[Support(**s) for s in d.get("supports", [])],
        hinges=[Hinge(**h) for h in d.get("hinges", [])],
        control_points=[ControlPoint(**c) for c in d.get("control_points", [])],
        load_cases=[LoadCase(**c) for c in d.get("load_cases", [])],
        load_combinations=[LoadCombination(**c) for c in d.get("load_combinations", [])],
        loads=[Load(**l) for l in d.get("loads", [])],
        materials=[Material(**m) for m in d.get("materials", [])],
        selected_material_id=d.get("selected_material_id", ""),
        cross_section=_csdef(cs),
        sections=[_csdef(s) for s in d.get("sections", [])],
        section_segments=[
            SectionSegment(
                x1=s.get("x1", 0), x2=s.get("x2", 0),
                sec1=_csdef(s.get("sec1")), sec2=_csdef(s.get("sec2")),
                sec1_id=s.get("sec1_id"), sec2_id=s.get("sec2_id"),
                E=s.get("E"), material_id=s.get("material_id"),
                property_id=s.get("property_id"),
                buckling_mu=s.get("buckling_mu", 1.0),
                local_buckling_length=s.get("local_buckling_length"),
            ) for s in d.get("section_segments", [])
        ],
        properties=[
            Property(
                id=p.get("id"), pid=p.get("pid", 0), name=p.get("name", ""),
                material_id=p.get("material_id"),
                sec1=_csdef(p.get("sec1")), sec2=_csdef(p.get("sec2")),
                sec1_id=p.get("sec1_id"), sec2_id=p.get("sec2_id"),
                composite_parts=p.get("composite_parts"),
                rotation=p.get("rotation", 0.0),
            ) for p in d.get("properties", [])
        ],
        additional_factor=d.get("additional_factor",
                                 d.get("fitting_factor", 1.0)),  # zpětná kompat.
        plasticity_enabled=d.get("plasticity_enabled", False),
        plasticity_method=d.get("plasticity_method", "analytic"),
        rf_basis=d.get("rf_basis", "min"),
        sigma_red_mode=d.get("sigma_red_mode", "exact"),
        tau_mode=d.get("tau_mode", "conservative"),
        theory=d.get("theory", "euler-bernoulli"),
        torsion_theory=d.get("torsion_theory", "saint-venant"),
        selected_active_combination_id=d.get("selected_active_combination_id", ""),
    )
    # starý model s faktory jednotlivých zatížení → jednoznačný faktor×stav
    migrate_combinations_to_loads(st)
    return st


def save_project(state: ProjectState, path: str):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state_to_dict(state), f, ensure_ascii=False, indent=2)


def load_project(path: str) -> ProjectState:
    with open(path, "r", encoding="utf-8") as f:
        return dict_to_state(json.load(f))
