"""Surface cyclone fixes from a pressure centroid or minimum azimuthal variance."""

import numpy as np
import xarray as xr

from frameit.processing.derived.wind import align_wind_pair, normalize_winds
from frameit.processing.requests import resolve_field_metadata, selected_native_indices
from frameit.utils.run_progress import tracking_progress
from frameit.utils.units import convert_units, normalize_geography, validity_limits

from .geographic import longitude_difference
from .pressure_centroid import (
    GEOD,
    REFERENCE_ANGLES,
    REFERENCE_RADIUS_M,
    LocalGridIndex,
    calculate_r80,
    geodesic_circle,
)
from .pressure_centroid_grid import StructuredGrid
from .surface_pressure_inputs import (
    _validate_vertical_labels,
    require_instantaneous,
    require_mean_sea_level_pressure,
)
from .tracker_core import TcTracker, register_tracker

AZIMUTH_STEP_DEG = 5
R80_MAX_KM = 250.
R80_STEP_KM = 2.5
CENTROID_TOLERANCE_DEG = .01
CENTROID_MAX_ITERATIONS = 40
MVC_SEARCH_KM = 15.
MVC_RING_COUNT = 36
MVC_REFINEMENT_M = 250.


def _mslp_centroid(center, pressure, grid, sample_p, sample_u, sample_v):
    bearings = np.linspace(0, 360, REFERENCE_ANGLES, endpoint=False)
    if center[1] == 0:
        raise ValueError("R80 cyclonic sign is undefined at the equator")
    for iteration in range(1, CENTROID_MAX_ITERATIONS + 1):
        ring = sample_p(*geodesic_circle(center, REFERENCE_RADIUS_M, bearings))
        if not np.isfinite(ring).all():
            raise ValueError("500-km MSLP reference ring requires complete finite support")
        environment = ring.mean()
        r80, radii, profile = calculate_r80(
            center, sample_u, sample_v, (0., 0.), R80_MAX_KM, R80_STEP_KM, AZIMUTH_STEP_DEG)
        if np.argmax(profile) == len(radii) - 1:
            raise ValueError("R80 wind maximum is at the outer sampling limit")
        radius_km = 2 * r80
        ids, _, _ = grid.disk(center, radius_km * 1000)
        values = pressure.flat[ids]
        if len(values) < 3 or not np.isfinite(values).all():
            raise ValueError("MSLP integration disk requires at least three finite cells "
                             "and no missing cells")
        # Ashcroft's equation uses signed deficits for individual grid points.
        weights = environment - values
        total = weights.sum()
        if not np.isfinite(total) or total <= np.finfo(float).eps * np.abs(weights).sum():
            raise ValueError("MSLP integration disk has no positive net pressure deficit")
        dlon = weights @ longitude_difference(grid.lon[ids], center[0]) / total
        dlat = weights @ (grid.lat[ids] - center[1]) / total
        next_center = (float((center[0] + dlon + 180) % 360 - 180), float(center[1] + dlat))
        displacement = GEOD.inv(*center, *next_center)[2]
        if not np.isfinite(displacement) or displacement > radius_km * 1000:
            raise ValueError("Signed MSLP centroid has moved outside its integration disk")
        if center[1] * next_center[1] <= 0:
            raise ValueError("MSLP centroid moved across the equator")
        if np.hypot(dlon, dlat) <= CENTROID_TOLERANCE_DEG:
            return next_center, (r80, radius_km, environment / 100, iteration)
        center = next_center
    raise ValueError(f"MSLP centroid did not converge in {CENTROID_MAX_ITERATIONS} iterations")


def _minimum_pressure_variance(seed, grid, sample_p, radius_km, spacing_m):
    rings_m = np.linspace(0, radius_km * 1000, MVC_RING_COUNT + 1)[1:, None]
    bearings = np.arange(0, 360, AZIMUTH_STEP_DEG)

    def best_candidate(candidates):
        scored = []
        for longitude, latitude in candidates:
            center = float(longitude), float(latitude)
            ring = sample_p(*geodesic_circle(center, rings_m, bearings))
            if np.isfinite(ring).all():
                variance = np.var(ring, axis=1).mean()
                if not np.isfinite(variance):
                    raise ValueError("MVC pressure variance exceeds the finite numerical range")
                scored.append((center, variance))
        if not scored:
            raise ValueError("MVC requires complete finite pressure rings for a candidate centre")
        return min(scored, key=lambda fix: fix[1])

    search_m = MVC_SEARCH_KM * 1000
    ids, _, _ = grid.disk(seed, search_m)
    if len(ids) < 2:
        raise ValueError("MVC needs multiple native grid points in the 15-km eye search")
    center, variance = best_candidate(zip(grid.lon[ids], grid.lat[ids], strict=True))

    while spacing_m > MVC_REFINEMENT_M:
        search_m /= 2
        spacing_m /= 2
        offsets = np.arange(-int(search_m / spacing_m), int(search_m / spacing_m) + 1)
        east, north = np.meshgrid(offsets * spacing_m, offsets * spacing_m)
        distances = np.hypot(east, north)
        keep = distances <= search_m
        azimuths = np.rad2deg(np.arctan2(east[keep], north[keep]))
        lon, lat = geodesic_circle(center, distances[keep], azimuths)
        center, variance = best_candidate(zip(lon, lat, strict=True))

    return center, (variance, radius_km, spacing_m)


class _SurfacePressureTracker(TcTracker):
    logical_fields = ("mslp",)

    def __init__(self, conf):
        super().__init__(var_aliases=conf.tracking_var_aliases)
        self.conf = conf

    @classmethod
    def from_config(cls, conf):
        return cls(conf)

    def _track_method(self, ds):
        ds = normalize_geography(ds, self.conf)
        support = None
        if getattr(self.conf, "schema_version", None) == 3:
            sources = self.conf.simulation_parameter["request_plan"]["sources"]
            support = sources[self.conf.source_name]["tracker_support"]
        for name in self.logical_fields:
            field = self._field(ds, name)
            attrs = resolve_field_metadata(field.attrs, {}, str(field.name))["attributes"]
            require_instantaneous(field.name, attrs)
            if support is None:
                _validate_vertical_labels(ds, field, attrs, pressure=name == "mslp")
            lower, upper = validity_limits(field)
            if lower is not None:
                field = field.where(field >= lower)
            if upper is not None:
                field = field.where(field <= upper)
            ds[field.name] = field
        if "u10m" in self.logical_fields and support is None:
            ds = normalize_winds(ds, self.conf, "surface")
        spatial = self.conf.name_lat_dim, self.conf.name_lon_dim
        dims = ("time", *spatial)
        if "time" not in ds.coords or ds.time.dims != ("time",):
            raise ValueError(f"{self.name} requires a labelled time axis")
        times = ds.time.values
        if (not np.issubdtype(times.dtype, np.datetime64) or not times.size
                or np.isnat(times).any() or np.any(times[1:] <= times[:-1])):
            raise ValueError(f"{self.name} requires strictly increasing valid times")
        if support is None and (bounds_name := ds.time.attrs.get("bounds")):
            if (bounds_name not in ds
                    or not bool((ds[bounds_name] == ds.time).all())):
                raise ValueError(f"{self.name} requires instantaneous time support")
        offsets = []
        for dim in spatial:
            start = 0
            if "c_grid_dynamic_range" in ds[dim].attrs:
                indices = selected_native_indices(ds, {"level_domain": "physical"}, dim)
                start, stop = indices[0], indices[-1] + 1
                if stop - start != len(indices):
                    raise ValueError(f"{self.name} requires contiguous physical {dim} support")
                ds = ds.isel({dim: slice(start, stop)})
            offsets.append(start)

        pressure = self._field(ds, "mslp")
        require_mean_sea_level_pressure(pressure.attrs)
        inputs = [convert_units(pressure, "pressure")]
        winds = []
        for name in self.logical_fields[1:]:
            wind = self._field(ds, name)
            basis = (support.get("wind_basis") if support is not None
                     else wind.attrs.get("wind_reference_frame"))
            if basis != "earth":
                raise ValueError(f"{self.name} requires Earth-relative 10-m winds")
            winds.append(convert_units(wind, "velocity"))
        if winds:
            # The v3 binder has validated each component in its owning file.
            # The merged dataset's global wind attributes cannot establish either basis.
            inputs.extend(align_wind_pair(*winds))
        if any(set(da.dims) != set(dims) for da in inputs):
            raise ValueError(f"{self.name} requires collocated fields with dimensions {dims}")
        inputs = [da.transpose(*dims) for da in inputs]
        coords = [ds[name] for name in (self.conf.name_longitude, self.conf.name_latitude)]

        def geography(k):
            static = [da.isel(time=k, drop=True) if "time" in da.dims else da for da in coords]
            return tuple(np.asarray(da.transpose(*spatial), float) for da in xr.broadcast(*static))

        longitude, latitude = geography(0)
        geometry = StructuredGrid(longitude, latitude, compute_area=False)
        grid = LocalGridIndex(longitude, latitude)
        time_dependent_grid = any("time" in da.dims for da in coords)
        fixes = []
        tracking_progress(f"calculating {self.name} centres", 0, len(times), "centres")
        for k, stamp in enumerate(times):
            if k and time_dependent_grid:
                current_lon, current_lat = geography(k)
                if not (np.array_equal(current_lon, longitude)
                        and np.array_equal(current_lat, latitude)):
                    raise ValueError(f"{self.name} requires a stationary native grid")
            values = [np.asarray(da.isel(time=k), float) for da in inputs]
            p = values[0]
            try:
                finite = np.isfinite(p)
                valid_p = p[finite]
                if not valid_p.size or np.any(valid_p <= 0):
                    raise ValueError("MSLP must contain finite positive absolute pressures")
                if valid_p.min() == valid_p.max():
                    raise ValueError("A constant pressure field cannot identify a storm centre")
                first = int(np.argmin(np.where(finite, p, np.inf)))
                seed = float(grid.lon[first]), float(grid.lat[first])
                center, diagnostics = self._fix(seed, grid, geometry, *values)
            except ValueError as exc:
                raise ValueError(f"{self.name} at {stamp}: {exc}") from exc
            cell, offset = grid.nearest(center)
            cy, cx = np.unravel_index(cell, longitude.shape)
            fixes.append((*center, cy + offsets[0], cx + offsets[1], offset, *diagnostics))
            tracking_progress(f"calculating {self.name} centres", len(fixes), len(times), "centres")

        variables = (
            ("lon", "degrees_east", "continuous storm centre longitude"),
            ("lat", "degrees_north", "continuous storm centre latitude"),
            ("cy", "1", "nearest native grid row index"),
            ("cx", "1", "nearest native grid column index"),
            ("grid_center_offset_m", "m", "distance from continuous centre to native cell"),
            *self.diagnostics,
        )
        result = xr.Dataset(
            {name: ("time", list(values), {"units": unit, "long_name": description})
             for (name, unit, description), values in zip(
                variables, zip(*fixes, strict=True), strict=True)},
            coords={"time": ds.time},
            attrs=dict(
                tracking_method=self.name, method_maturity="experimental_surface_implementation",
                pressure_source=str(pressure.name), pressure_source_units=pressure.attrs["units"],
                pressure_reference="mean_sea_level", horizontal_interpolation="native_bilinear",
                geodesic_ellipsoid="WGS84", **self.method_attributes,
            ),
        )
        if winds:
            result.attrs["r80_wind_sources"] = ",".join(str(wind.name) for wind in winds)
        if support and (overrides := support.get("wind_reference_frame_overrides")):
            result.attrs["wind_reference_frame_override"] = "\n".join(dict.fromkeys(
                fact["message"] for fact in overrides))
        return result


@register_tracker
class MslpCentroidTracker(_SurfacePressureTracker):
    name = "mslp_centroid"
    logical_fields = ("mslp", "u10m", "v10m")
    method_attributes = dict(
        references="Ashcroft et al. (2021), doi:10.1002/qj.4171",
        r80_wind_height_m_agl=10., r80_wind_reference="earth",
        r80_radial_step_km=R80_STEP_KM, r80_max_distance_km=R80_MAX_KM,
        azimuth_step_deg=AZIMUTH_STEP_DEG, reference_radius_km=REFERENCE_RADIUS_M / 1000,
        reference_azimuth_count=REFERENCE_ANGLES, centroid_weighting="signed_pressure_deficit",
        tolerance_deg=CENTROID_TOLERANCE_DEG, max_iterations=CENTROID_MAX_ITERATIONS,
    )
    diagnostics = (
        ("r80_km", "km", "inner 80 percent tangential wind radius"),
        ("radius_km", "km", "pressure integration radius, twice R80"),
        ("environment_hpa", "hPa", "mean sea-level pressure on the 500-km ring"),
        ("iterations", "1", "pressure centroid iterations"),
    )

    def _fix(self, seed, grid, geometry, pressure, u, v):
        return _mslp_centroid(seed, pressure, grid, geometry.interpolator(pressure),
                              geometry.interpolator(u), geometry.interpolator(v))


@register_tracker
class MinimumPressureVarianceTracker(_SurfacePressureTracker):
    name = "mvc"
    method_attributes = dict(
        references="Yang et al. (2020), doi:10.2151/jmsj.2020-020; "
                   "Tsujino et al. (2021), doi:10.1175/JAS-D-20-0049.1",
        search_radius_km=MVC_SEARCH_KM, radial_ring_count=MVC_RING_COUNT,
        azimuth_step_deg=AZIMUTH_STEP_DEG, refinement_target_m=MVC_REFINEMENT_M,
    )
    diagnostics = (
        ("pressure_variance", "Pa2", "mean azimuthal variance of sea-level pressure"),
        ("radius_km", "km", "outer pressure variance sampling radius"),
        ("refinement_spacing_m", "m", "final spacing of centre candidates"),
    )

    def _fix(self, seed, grid, geometry, pressure):
        radius = self.conf.mvc_radius_km
        spacing = self.conf.resolution
        if not np.isfinite(radius) or not 0 < radius <= 500:
            raise ValueError("MVC radius_km must be positive and at most 500 km")
        if not np.isfinite(spacing) or spacing <= 0:
            raise ValueError("MVC requires a positive nominal grid spacing in metres")
        if spacing > MVC_SEARCH_KM * 1000:
            raise ValueError("MVC nominal grid spacing must not exceed its 15-km eye search")
        return _minimum_pressure_variance(seed, grid, geometry.interpolator(pressure),
                                          radius, spacing)
