<h1>
  <img src="assets/beamer_icon.png" alt="" width="44" valign="middle">
  BEAMER
</h1>

**Desktop application for static analysis of a straight beam and stress
evaluation across the cross-section.** Built for structural / strength
engineering work: internal forces, deflection, accurate section properties and
reserve-factor assessment.

Python · PySide6 · NumPy · Matplotlib · SciPy.

Current release: **1.48** · **[⬇ Download BEAMER for Windows (.exe)](https://github.com/mrSpringpeace/BEAMER/releases/latest)**

[![tests](https://github.com/mrSpringpeace/BEAMER/actions/workflows/tests.yml/badge.svg)](https://github.com/mrSpringpeace/BEAMER/actions/workflows/tests.yml)
[![Discord](https://img.shields.io/badge/Discord-join%20the%20chat-5865F2?logo=discord&logoColor=white)](https://discord.gg/qHYEwrkfWm)

> ⚠️ This repository is **read-only**. Issues are welcome, but external pull
> requests are not accepted at this time.
>
> 💬 Questions, feedback or ideas? Join the
> [BEAMER Discord server](https://discord.gg/qHYEwrkfWm).

![BEAMER v1.48 – beam with a distributed load, a point force and self-weight: load card, internal forces and the results overview](assets/screenshot.png)

> ### ⚠️ Disclaimer
>
> BEAMER is an **engineering aid and learning tool**, not a certified design
> tool. It is provided **as is**, without any warranty (see [LICENSE](LICENSE)).
> Results may contain errors. **Always verify any result with an independent
> method** before using it in design, analysis or certification. The author
> accepts no responsibility for decisions made on the basis of its output.

---

## Features

- **Beam solver** — direct stiffness method with the backward-compatible
  **6-DOF Saint-Venant model** and an optional **7th warping DOF** for Vlasov
  torsion. Handles
  statically indeterminate beams; choice of **Euler–Bernoulli** or **Timoshenko**
  theory. The mesh is refined automatically for accurate deflection.
- **Biaxial bending** — loads in both transverse planes (vertical *Fz* and
  horizontal *Fy*, or a force at any angle around the beam), with **skew-bending
  coupling** through the product of inertia *Iyz* for unsymmetric/rotated
  sections. A purely vertical (planar) problem behaves exactly as before.
- **Internal forces & deformations** — axial force *N*, shears *V_z*/*V_y*,
  bending moments *M_y*/*M_z*, torsion *Mk*, Saint-Venant/warping torque,
  bimoment, twist and deflections *w*/*v* along the beam, with extrema marked.
- **Segment-based model** — the beam is built from segments; each segment has
  its own **length**, **material** (from the library) and **cross-section**
  (including tapered transitions). The solver uses per-segment *E*, *G* and
  material strengths (*Re*, *Rm*).
- **Cross-section library** — rectangle, hollow rectangle (RHS), circle, tube
  (CHS), I, T, L, U/C, an arbitrary **polygonal** section, and a **direct**
  section defined by its properties *A*, *Iy*, *Iz*, *IT* (for tabulated
  profiles).
- **Composite (multi-body) sections** — a section may contain several separate
  bodies, each with its own outline and any number of holes. The whole assembly
  is evaluated as one section (composite *A*, *Iy*, *Iz*, *IT*).
- **Accurate section properties** — area *A* and moments *Iy*, *Iz*, *Iyz* from
  the exact Green's-theorem integration; torsion constant *IT*, warping constant
  *Iω*, shear-center location and effective shear areas from a finite-element
  **Saint-Venant solver** (quadratic T6 triangles). Principal moments, radii of
  gyration, section moduli and plastic moduli are reported as well.
- **Stress & assessment** — normal and shear stress, von Mises equivalent
  stress, and the **reserve factor (RF)** against yield and ultimate strength
  along the entire beam (RF ≥ 1 means the section passes). An optional exact
  2D FEM shear field is available in addition to the legacy shear model.
- **Supports & loads** — pin / roller (at an angle) / fixed, plus **elastic
  springs** and, for rigid supports, a **clearance** (unilateral contact) or a
  **prescribed settlement**. Point forces, moments, torsion, distributed loads
  (including from a pasted *x, q* curve) and **thermal** loads — uniform ΔT
  (axial) and a **through-depth gradient** (thermal curvature / bending).
- **Loads by mass & self-weight** — point loads from a mass *m* [kg], distributed
  loads from *m′* [kg/m] or a total mass *M*, and an automatic **beam
  self-weight** *q(x) = −ρ·A(x)·g* derived per segment from material density and
  section area (tapers and composite sections included). A load factor *n* is
  applied as the load-case factor.
- **Load combinations & envelope** — combinations with one factor per load
  case, an **envelope** of internal forces and RF across all combinations, plus
  a **conservative** hand-analysis-style check.
- **Column buckling** — a per-segment Johnson–Euler check (weak axis, editable
  buckling-length factor μ) and a **system eigenvalue buckling analysis** (phase
  2): the critical load factor and mode shape from the geometric stiffness
  matrix, with the effective length following from the boundary conditions.
- **Local stability** — elastic plate buckling and Needham/Gerard crippling for
  parameterized I/T/L/U/box thin-walled sections with explicit wall topology.
- **Material library** — common aerospace alloys and steel; custom materials
  with arbitrary *E*, *G*, *ν*, *Re*, *Rm*, *ρ*.
- **Files & export** — projects saved as `.beam` (human-readable JSON inside;
  plain `.json` can also be saved and opened); polygon import from text
  coordinates and a planar IGES/IGS subset; text and **DOCX** reports; PNG
  export of diagrams.
- **Bilingual UI** — English / Czech (switchable in Settings); supports high
  Windows display scaling (150–300 %) with an extra "Interface scale" setting.

---

## Download

A ready-to-run Windows build is attached to every
[release](https://github.com/mrSpringpeace/BEAMER/releases/latest): download
`BEAMER_vX.XX.exe` and run it, no Python or installation needed. The first
start takes a few seconds while the single-file build unpacks.

> The executable is not code-signed. Windows SmartScreen may show *"Windows
> protected your PC"*; click **More info → Run anyway**. Some antivirus tools
> flag packed Python applications by mistake. Each release lists the SHA-256
> checksum of the file.

## Installation (from source)

Requires **Python 3.11+**.

```bash
pip install -r requirements.txt
```

Dependencies: PySide6, NumPy, Matplotlib, SciPy.

> SciPy is required for the exact FEM torsion / warping properties of arbitrary
> (polygonal) sections. Without it, those properties fall back to approximate
> estimates.

## Running

```bash
python main.py
```

On Windows you can also use `BEAMER.bat`, which launches the app without a
console window. It uses the `venv` or `.venv` folder in the project when there is
one, and tells you what to install if the libraries are missing.

To package BEAMER into a single standalone `.exe`, see
[BUILD_EXECUTABLE.md](BUILD_EXECUTABLE.md).

---

## Documentation

A full user manual is available:
[manual/BEAMER_manual_EN_v1.47.docx](manual/BEAMER_manual_EN_v1.47.docx)
(covers v1.47; older editions are kept in [manual/](manual/)).

## Tests

A verification suite checks the results against closed-form solutions
(cantilever / simply supported / fixed-fixed beams, torsion, Timoshenko vs
Euler–Bernoulli, stress sign convention):

```bash
pip install -r requirements-dev.txt
python -m pytest beamer/tests/ -v
```

GUI smoke tests are skipped automatically when PySide6 is not installed (the
`tests` CI workflow runs headless, the `quality` workflow runs the full suite).

---

## How it works (short)

The beam is solved as a planar frame element by the direct stiffness method and
discretized at supports, hinges, loads and segment boundaries. Section
properties combine an exact Green's-theorem evaluation of *A*, *Iy*, *Iz*,
*Iyz* with a FEM Saint-Venant solution for torsion, warping, shear center and
shear areas. Stress is assembled from the internal-force contributions
(σ = N/A + M·z/Iy, τ = V·Q/(Iy·b) + Mk·t/IT, …) and reduced by the von Mises
criterion; the reserve factor is RF = min(Re, Rm)/σ_red.

---

## Validation

Section properties are checked against closed-form analytical values. Area and
moments of inertia (*A*, *Iy*, *Iz*, *Iyz*) come from exact Green's-theorem
integration and match analytical results to machine precision; torsion,
warping and shear-center quantities come from the FEM solver and show the small
mesh-dependent deviations expected of a discretized solution.

| Case | Quantity | Analytical | BEAMER |
|------|----------|-----------:|-------:|
| Rectangle 100 × 60 mm | *A* | 6 000 mm² | 6 000 |
| | *Iy* = b·h³/12 | 1 800 000 mm⁴ | 1 800 000 |
| | *Iz* = h·b³/12 | 5 000 000 mm⁴ | 5 000 000 |
| Square 100 × 100 mm, centered 40 × 40 hole | *A* | 8 400 mm² | 8 400 |
| | *Iy* = *Iz* = (100⁴ − 40⁴)/12 | 8 120 000 mm⁴ | 8 120 000 |
| Composite: two 100 × 20 flanges at z = ±90 mm | *A* | 4 000 mm² | 4 000 |
| | *Iy* = 2·(b·t³/12 + A·d²) | 32 533 333 mm⁴ | 32 533 333 |
| | centroid / shear center | (0, 0) | (0, 0) |

The FEM Saint-Venant core (torsion constant *J/IT*, warping constant *Iω*,
shear center, shear areas) follows the formulation in
W. D. Pilkey, *Analysis and Design of Elastic Beams* (Wiley, 2002), and was
cross-checked against reference section-property tools.

This is a starting set, not exhaustive coverage. If you find a case where the
output disagrees with a trusted reference, please open an issue.

---

## License

Licensed under the **Apache License 2.0** — see [LICENSE](LICENSE).
Copyright © 2026 mrSpringpeace.

The Windows executable also contains third-party libraries under their own
licenses, among them Qt and PySide6 (GNU LGPL 3) and GEOS (GNU LGPL 2.1). The
list, the license texts and links to the source code are in
[THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt). To use another version of
these libraries, run BEAMER from source or build the executable again, see
[BUILD_EXECUTABLE.md](BUILD_EXECUTABLE.md).
