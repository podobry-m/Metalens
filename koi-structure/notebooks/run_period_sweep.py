"""Build the 635 nm cylindrical meta-atom library with Lumerical FDTD."""

import argparse
import csv
import json
from pathlib import Path
import sys

WAVELENGTH_NM = 635
PERIODS_NM = (300, 350, 400, 450)
HEIGHT_NM = 530
DIAMETER_STEP_NM = 10
EXAMPLE_MAX_DIAMETER_NM = 360
MAX_PHASE_GAP_DEG = 90
NM = 1e-9
GLASS = "SiO2 (Glass) - Palik"
MATERIAL = "aSiCH"
LUMERICAL = Path(r"C:\Program Files\ANSYS Inc\v252\Lumerical")
MATERIAL_DB = Path.home() / "Yandex.Disk/Achromatic/aSiCH_material.mdf"
OUTPUT = Path(__file__).resolve().parents[1] / "runs" / "period-sweep-aSiCH"
LIBRARY_FIELDS = ("period_nm", "diameter_nm", "height_nm", "phase_deg", "transmission")
COVERAGE_FIELDS = ("period_nm", "coverage_deg", "max_gap_deg", "full_coverage")


def diameters(period_nm):
    return range(DIAMETER_STEP_NM, min(period_nm - 1, EXAMPLE_MAX_DIAMETER_NM) + 1,
                 DIAMETER_STEP_NM)


def model(fdtd, period_nm):
    span = period_nm * NM
    height = HEIGHT_NM * NM
    lateral = dict(x=0, y=0, x_span=span, y_span=span)
    fdtd.addrect(
        name="substrate", **lateral, z_min=-4e-6, z_max=0, material=GLASS
    )
    fdtd.addfdtd(
        **lateral, z_min=-1e-6, z_max=height + 1e-6,
        x_min_bc="Periodic", x_max_bc="Periodic",
        y_min_bc="Periodic", y_max_bc="Periodic",
        z_min_bc="PML", z_max_bc="PML", mesh_accuracy=2,
    )
    fdtd.addcircle(
        name="pillar", x=0, y=0, z_min=0, z_max=height,
        radius=DIAMETER_STEP_NM * NM / 2, material=MATERIAL, enabled=False,
    )
    fdtd.addprofile(name="transmitted", **lateral, z=height + 0.5e-6)
    fdtd.addplane(
        name="illumination", **lateral, z=-0.5e-6, injection_axis="z-axis",
        direction="Forward", polarization_angle=0,
        wavelength_start=WAVELENGTH_NM * NM, wavelength_stop=WAVELENGTH_NM * NM,
    )
    fdtd.setglobalmonitor("frequency points", 1)


def measure(fdtd, np):
    fdtd.run()
    x = np.ravel(fdtd.getdata("transmitted", "x"))
    y = np.ravel(fdtd.getdata("transmitted", "y"))
    ex = np.asarray(fdtd.getdata("transmitted", "Ex"))
    if ex.shape[:2] != (x.size, y.size) or ex.size != x.size * y.size:
        raise ValueError(f"Unexpected Ex monitor dimensions: {ex.shape}")
    field = np.trapezoid(
        np.trapezoid(ex.reshape(x.size, y.size), x=y, axis=1), x=x
    ) / ((x[-1] - x[0]) * (y[-1] - y[0]))
    transmission = np.asarray(fdtd.getresult("transmitted", "T")["T"]).item()
    if not np.isfinite(field) or abs(field) == 0 or not np.isfinite(transmission):
        raise ValueError("Invalid transmitted field or power")
    return field, float(transmission)


def summarize(period_nm, phases):
    if not phases:
        raise ValueError("Coverage requires at least one phase")
    ordered = sorted(phase % 360 for phase in phases)
    gaps = [b - a for a, b in zip(ordered, ordered[1:] + [ordered[0] + 360])]
    uncovered = [gap for gap in gaps if gap > MAX_PHASE_GAP_DEG]
    return (period_nm, 360 - sum(uncovered), max(gaps), not uncovered)


def run(output=OUTPUT, material_db=MATERIAL_DB, smoke=False):
    import numpy as np

    sys.path.insert(0, str(LUMERICAL / "api" / "python"))
    import lumapi

    output = Path(output).resolve()
    material_db = Path(material_db).resolve(strict=True)
    output.mkdir(parents=True, exist_ok=True)
    prefix = "smoke_" if smoke else ""
    partial = output / f"{prefix}library.partial.csv"
    periods = PERIODS_NM[:1] if smoke else PERIODS_NM
    coverage = []

    for name in ("library.csv", "coverage.csv", "protocol.json"):
        if (output / (prefix + name)).exists():
            raise FileExistsError(f"Existing output: {output / (prefix + name)}")

    print(f"Opening Lumerical FDTD. Material database: {material_db}", flush=True)
    with lumapi.FDTD() as fdtd, partial.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(LIBRARY_FIELDS)
        for period in periods:
            fdtd.newproject()
            fdtd.importmaterialdb(str(material_db))
            model(fdtd, period)
            fdtd.save(str(output / f"{prefix}cell_{period}.fsp"))
            reference, reference_t = measure(fdtd, np)
            print(f"P={period} nm, glass reference T={reference_t:.8g}", flush=True)
            phases = []
            grid = diameters(period)
            if smoke:
                grid = (100,)
            for diameter in grid:
                fdtd.switchtolayout()
                fdtd.setnamed("pillar", "radius", diameter * NM / 2)
                fdtd.setnamed("pillar", "enabled", True)
                field, transmission = measure(fdtd, np)
                phase = float(np.degrees(np.angle(field / reference)) % 360)
                phases.append(phase)
                writer.writerow((period, diameter, HEIGHT_NM, phase, transmission))
                stream.flush()
                print(f"P={period} D={diameter} nm phase={phase:.6g} T={transmission:.6g}",
                      flush=True)
            if not smoke:
                coverage.append(summarize(period, phases))

    if not smoke:
        with (output / "coverage.csv").open("x", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(COVERAGE_FIELDS)
            writer.writerows(coverage)
    protocol = {
        "lumerical_version": "2025 R2 (v252)",
        "wavelength_nm": WAVELENGTH_NM,
        "periods_nm": periods,
        "height_nm": HEIGHT_NM,
        "diameters_nm": {
            str(period): [100] if smoke else list(diameters(period)) for period in periods
        },
        "material": MATERIAL,
        "material_db": str(material_db),
        "substrate_material": GLASS,
        "substrate_z_nm": [-4000, 0],
        "fdtd_z_nm": [-1000, HEIGHT_NM + 1000],
        "source_z_nm": -500,
        "monitor_z_nm": HEIGHT_NM + 500,
        "source": "Normal incidence, +z, x-polarized plane wave",
        "boundaries": "Periodic x/y, PML z",
        "mesh_accuracy": 2,
        "phase": "Phase of the area-averaged transmitted Ex relative to bare glass",
        "transmission": "Power flux at transmitted monitor divided by source power",
        "coverage_max_gap_deg": MAX_PHASE_GAP_DEG,
        "transmission_filter": None,
        "smoke": smoke,
    }
    with (output / f"{prefix}protocol.json").open("x", encoding="utf-8") as stream:
        json.dump(protocol, stream, indent=2)
    partial.rename(output / f"{prefix}library.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--material-db", type=Path, default=MATERIAL_DB)
    parser.add_argument("--smoke", action="store_true", help="Run the reference and one cylinder")
    args = parser.parse_args()
    run(args.output, args.material_db, args.smoke)
