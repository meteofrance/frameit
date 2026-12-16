# FrameIt
*Focused Regional Analysis of Modeled Events with Integrated Tracking*

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/downloads/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22128192.svg)](https://doi.org/10.5281/zenodo.22128192)

FrameIt extracts fixed or moving regions from **AROME, Meso-NH, NEMO and CROCO**
outputs. A YAML file selects inputs, fields, tracking and optional polar sampling.
Products use NetCDF or sharded Zarr v3 for analysis with your own tools.

## Installation

On Linux, with Git and Conda/mamba:

```bash
git clone https://github.com/meteofrance/frameit
cd frameit
conda env create -f environment.yaml --solver libmamba
conda activate frameit_env
python -m pip check
frameit --help
```

The environment uses Python 3.13 and installs FrameIt in editable mode. Keep the
checkout: edits to it affect what runs. See [installation](https://meteofrance.github.io/frameit/getting_started/installation.html)
and [dependency troubleshooting](https://meteofrance.github.io/frameit/user_guide/fa_environment.html).

## Quick start

New to FrameIt? Follow [Your first run](https://meteofrance.github.io/frameit/getting_started/first_run.html).
For practice without model files, start with the
[analytical task fixtures](https://meteofrance.github.io/frameit/task_guides/generate_fixtures.html).

1. Create a starter:

```bash
frameit init arome
# For Meso-NH: frameit init mesonh --output model.yaml
# Coupled native scalars: frameit init arome --coupling nemo
```

2. Edit `frameit.yaml`: set input paths, quantities and levels, tracking method,
   wind declarations, domain and output directory. Relative paths use the YAML
   file's directory. Polar processing is off by default; select it and its fields
   explicitly when needed.

3. Check and run:

```bash
frameit inspect frameit.yaml --cli
frameit validate frameit.yaml --schema-only --cli  # Opens no datasets
frameit validate frameit.yaml --cli
frameit run frameit.yaml
```

The text inspection reports the full inventory. Run `frameit inspect frameit.yaml`
on its own for the sample-file terminal explorer; press `q` to leave it.
Validation may also read required
static support; requested field values are read during execution. See
[Quick start](https://meteofrance.github.io/frameit/getting_started/quick_start.html) for CLI tips.
Full validation saves a prepared plan under the configured output directory's
`preflight/` folder. `run` reuses it when the request, input-file fingerprints,
code and reader environment still match;
otherwise it prepares the inputs normally. Runtime data and output-safety checks
remain. See [validation reuse](https://meteofrance.github.io/frameit/user_guide/configuration_file.html#validation-reuse)
for plan location, refresh and fingerprint limitations.

For a quick **partial** check, use `frameit validate frameit.yaml --sample --cli`.
It reads one file per source and reports the inspected/discovered counts. It
does not save a prepared plan: `run` must still discover and check all used files.

`run` selects live terminal progress or timestamped batch logs automatically;
use `--plain` to force text. The full attempt log is under `output.directory/logs/`
after ownership, with a temporary log path reported for earlier failures.

4. Review `run-status.yaml` under `output.directory`, then open the listed NetCDF
   products with xarray or another ordinary reader. `resolved-config.yaml` records
   effective settings; `run-provenance.yaml` records input, geometry, unit and
   execution facts. A failed run can leave earlier complete products; use the
   status inventory. See [output files](https://meteofrance.github.io/frameit/user_guide/output_files.html).

Set `output.format: zarr` for `.zarr` stores instead of `.nc` files. See
[storage settings](https://meteofrance.github.io/frameit/user_guide/output_files.html#sharded-zarr-v3) and the
[configuration reference](https://meteofrance.github.io/frameit/user_guide/configuration_file.html).

## Supported tasks and limits

- **Extraction and tracking:** fixed boxes, prescribed tracks, pressure-wind and
  adaptive pressure-centroid tracking (AROME isobaric and Meso-NH native levels).
  For AROME and Meso-NH NetCDF, experimental surface options are
  [`mslp_centroid` and `mvc`](docs/source/tracker/surface_pressure.rst).
  The seeded multi-field vortex tracker is experimental, with scientific
  qualification pending. The optional [UTrack tracker](https://meteofrance.github.io/frameit/tracker/utrack.html)
  supports AROME NetCDF and GRIB with a trusted checkpoint and 850 hPa vorticity.
- **Coupled inputs:** sources share centres but keep their own grids, masks,
  quantities, clocks and products. Operations needing shared centres require
  an explicit time association. See
  [coupled sources](https://meteofrance.github.io/frameit/user_guide/fa_inputs.html).
- **Native FA:** EPyGrAM reads selected instantaneous AROME/SURFEX gridpoint
  records and explicitly associated native cubes. Declare units and sampling
  from producer evidence. Supported projected grids default to a spherical
  Earth radius of 6,371,229 m; declare the producer's radius for a nonstandard
  grid. Unresolved scaling fails by default. Spectral decoding and packed
  SURFEX reconstruction are unsupported.
  See [FA limits](https://meteofrance.github.io/frameit/user_guide/fa_baseline.html).
- **Optional polar sampling:** numeric fields default to bilinear point sampling
  without an area-budget conservation guarantee. `kind` is not required. Known
  categorical fields use nearest-neighbour; select nearest explicitly for unlabeled
  category codes. Shared targets are opt-in (`products.polar.shared_grid: true`);
  equal target coordinates do
  not imply equal source masks or quantities. Conservative, patch and additional
  vector-transport methods remain experimental.
- **Ocean inputs:** regional NEMO supports native scalars and separate components;
  CROCO also supports selected rho/Earth current analysis. Fixed/prescribed
  centres, source depths, time intervals and field-specific missingness are
  preserved. Check [ocean conventions and limits](https://meteofrance.github.io/frameit/user_guide/ocean_netcdf.html).

`frameit run-diag` can reuse a completed run's centres for experimental
[RSMC La Réunion comparison](https://meteofrance.github.io/frameit/task_guides/best_track_comparison.html).
Diagnostics run only when selected. Check scientific definitions, units, sampling
and reference frames before comparing products.

## Optional scientific checks and analytical examples

```bash
python -m frameit.testing.polar_qualification --output ./runs/polar-qualification
python -m frameit.testing.polar_qualification --example --output ./runs/analytical-vortex
```

Use fresh output directories. Qualification writes numerical JSON reports and
NetCDF examples with analytical errors, profiles, harmonics and coverage checks.
See [qualification](https://meteofrance.github.io/frameit/polar_projection/scientific_qualification.html) for
methods and tolerances. These analytical checks do not validate every real-data regime.

## Optional HPC / Slurm execution

Use one task on one node per configuration. Use the reference installation's
`environment.yaml` and `frameit_env`.
Portable launchers and an independent output checker are in `example/slurm/`.
See [HPC and Slurm](https://meteofrance.github.io/frameit/getting_started/hpc.html)
for environment setup, resource limits, isolated attempts, cancellation behavior,
and the results to collect. Site account/partition/module names must be supplied
from the current HPC documentation.

## Documentation

[Read the documentation](https://meteofrance.github.io/frameit/).
For errors, warnings, and unexpected results, see
[Troubleshooting](https://meteofrance.github.io/frameit/troubleshooting.html).
For your own data: [fields and levels](https://meteofrance.github.io/frameit/task_guides/field_selection.html),
[moving regions](https://meteofrance.github.io/frameit/task_guides/moving_region.html),
[coupled inputs](https://meteofrance.github.io/frameit/task_guides/coupled_inputs.html), and
[storage/resources](https://meteofrance.github.io/frameit/task_guides/storage_and_resources.html).

## Citation

If you use FrameIt in your research, please cite it as follows:

```bibtex
@software{soufflet_frameit_2026,
  author    = {Soufflet, Clément and Hoarau, Kevin and Colomb, Adrien and Laxenaire, Rémi and Deferrez, Maxence},
  title     = {FrameIt: Focused Regional Analysis of Modeled Events with Integrated Tracking},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.22128192},
  url       = {https://doi.org/10.5281/zenodo.22128192}
}
```

This DOI always resolves to the latest release. To cite the exact version you
used, add the corresponding `version` field and replace the DOI with the
version DOI listed on the [Zenodo record](https://doi.org/10.5281/zenodo.22128192).

## License

FrameIt is released under the Apache 2.0 License.

Copyright 2026 Clément Soufflet and Maxence DEFERREZ — Université de La Réunion

## Authors

FrameIt was developed at Météo-France.

- Clément Soufflet — Météo-France
- Kevin Hoarau — CNRS
- Adrien Colomb — Météo-France
- Rémi Laxenaire — Météo-France
- Maxence DEFERREZ — Université de La Réunion
