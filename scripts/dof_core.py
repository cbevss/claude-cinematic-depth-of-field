"""Depth-of-field optics. Standard library only; no file or tool access.

Units: focal length, circle of confusion and blur diameters in millimetres on
the sensor; subject and focus distances in metres. Distances are measured along
the optical axis from the entrance pupil of a thin lens (for a CG camera: from
the camera origin), so they are planar depths, not straight-line distances to
off-axis points.

Two projection models are provided:

thin     A thin lens focused by extending it from the sensor. Image distance is
         f*s/(s-f), so blur grows by s/(s-f) near the close-focus end. This is
         the model behind printed depth-of-field tables.
pinhole  A pinhole projection with a finite aperture: the field of view does not
         change with focus. This is how Blender Cycles renders (aperture radius
         f/2N, rays converging on the focus plane).
"""
from __future__ import annotations

import math

MODELS = ("thin", "pinhole")

# Active image areas in mm (width, height). Real cameras differ by a few tenths
# of a millimetre and by recording mode: read the manufacturer's sheet for a job.
SENSORS = {
    "full-frame": (36.0, 24.0),
    "super35": (24.89, 18.66),
    "aps-c": (23.5, 15.6),
    "micro-four-thirds": (17.3, 13.0),
    "1-inch": (13.2, 8.8),
    "super16": (12.52, 7.41),
}


def _positive(**values: float) -> None:
    for name, value in values.items():
        if not value > 0 or math.isnan(value):
            raise ValueError(f"{name} must be greater than zero, got {value!r}")


def coc_from_diagonal(width_mm: float, height_mm: float, divisor: float = 1500.0) -> float:
    """Circle of confusion as a fraction of the sensor diagonal (d/1500 by default)."""
    _positive(width_mm=width_mm, height_mm=height_mm, divisor=divisor)
    return math.hypot(width_mm, height_mm) / divisor


def coc_from_pixels(blur_px: float, sensor_width_mm: float, image_width_px: float) -> float:
    """Circle of confusion that spans blur_px pixels of the delivered image."""
    _positive(blur_px=blur_px, sensor_width_mm=sensor_width_mm, image_width_px=image_width_px)
    return blur_px * sensor_width_mm / image_width_px


def mm_to_px(value_mm: float, sensor_width_mm: float, image_width_px: float) -> float:
    _positive(sensor_width_mm=sensor_width_mm, image_width_px=image_width_px)
    return value_mm * image_width_px / sensor_width_mm


def _lens_check(focal_mm: float, fstop: float, focus_m: float) -> float:
    _positive(focal_mm=focal_mm, fstop=fstop, focus_m=focus_m)
    s = focus_m * 1000.0
    if s <= focal_mm:
        raise ValueError(f"focus distance {focus_m} m is not beyond the focal length {focal_mm} mm")
    return s


def hyperfocal_m(focal_mm: float, fstop: float, coc_mm: float) -> float:
    """H = f^2 / (N c) + f."""
    _positive(focal_mm=focal_mm, fstop=fstop, coc_mm=coc_mm)
    return (focal_mm**2 / (fstop * coc_mm) + focal_mm) / 1000.0


def blur_mm(focal_mm: float, fstop: float, focus_m: float, object_m: float, model: str = "thin") -> float:
    """Diameter on the sensor of the blur disc made by a point at object_m (may be inf)."""
    s = _lens_check(focal_mm, fstop, focus_m)
    _positive(object_m=object_m)
    if model not in MODELS:
        raise ValueError(f"model must be one of {MODELS}, got {model!r}")
    ratio = 0.0 if math.isinf(object_m) else s / (object_m * 1000.0)
    lever = s - focal_mm if model == "thin" else s
    return (focal_mm / fstop) * focal_mm / lever * abs(1.0 - ratio)


def limits_m(focal_mm: float, fstop: float, coc_mm: float, focus_m: float,
             model: str = "thin") -> tuple[float, float]:
    """Near and far distances at which the blur disc equals coc_mm. Far may be inf."""
    s = _lens_check(focal_mm, fstop, focus_m)
    _positive(coc_mm=coc_mm)
    if model not in MODELS:
        raise ValueError(f"model must be one of {MODELS}, got {model!r}")
    lever = s - focal_mm if model == "thin" else s
    # blur(d) = k * |1 - s/d| with k = f^2 / (N * lever)
    k = focal_mm**2 / (fstop * lever)
    q = coc_mm / k
    near = s / (1.0 + q)
    far = math.inf if q >= 1.0 - 1e-12 else s / (1.0 - q)
    return near / 1000.0, far / 1000.0


def focus_and_fstop_for_range(focal_mm: float, coc_mm: float, near_m: float,
                              far_m: float) -> tuple[float, float]:
    """Focus distance and widest f-number that hold near_m..far_m (thin lens).

    Focus sits at the harmonic mean 2nf/(n+f), not the midpoint.
    """
    _positive(focal_mm=focal_mm, coc_mm=coc_mm, near_m=near_m, far_m=far_m)
    if far_m <= near_m:
        raise ValueError("far must be greater than near")
    n = near_m * 1000.0
    focus = 2.0 * n if math.isinf(far_m) else 2.0 * n * far_m * 1000.0 / (n + far_m * 1000.0)
    if focus <= focal_mm:
        raise ValueError("the range is closer than the lens can focus")
    fstop = focal_mm**2 * (focus / n - 1.0) / (coc_mm * (focus - focal_mm))
    return focus / 1000.0, fstop


def airy_diameter_mm(fstop: float, wavelength_nm: float = 550.0) -> float:
    """Diameter of the Airy disc to its first dark ring: 2.44 * wavelength * N."""
    _positive(fstop=fstop, wavelength_nm=wavelength_nm)
    return 2.44 * wavelength_nm * 1e-6 * fstop


def fstop_from_tstop(tstop: float, transmittance: float) -> float:
    """N = T * sqrt(transmittance). Depth of field follows N, exposure follows T."""
    _positive(tstop=tstop, transmittance=transmittance)
    if transmittance > 1:
        raise ValueError("transmittance cannot exceed 1")
    return tstop * math.sqrt(transmittance)


def image_width_on_sensor_mm(sensor_width_mm: float, sensor_height_mm: float, fit: str,
                             width: float, height: float) -> float:
    """Millimetres of a Blender camera's sensor that span the image width.

    width and height are the render size (times pixel aspect). With fit AUTO,
    sensor_width covers the longer side, so a 36 mm sensor rendered 1080x1920
    shows only 20.25 mm across the frame.
    """
    _positive(sensor_width_mm=sensor_width_mm, sensor_height_mm=sensor_height_mm, width=width, height=height)
    if fit == "VERTICAL":
        return sensor_height_mm * width / height
    if fit == "HORIZONTAL" or (fit == "AUTO" and width >= height):
        return sensor_width_mm
    if fit == "AUTO":
        return sensor_width_mm * width / height
    raise ValueError(f"fit must be AUTO, HORIZONTAL or VERTICAL, got {fit!r}")


def equivalent_lens(focal_mm: float, fstop: float, from_width_mm: float,
                    to_width_mm: float) -> tuple[float, float]:
    """Same framing and nearly the same background blur on another sensor width."""
    _positive(focal_mm=focal_mm, fstop=fstop, from_width_mm=from_width_mm, to_width_mm=to_width_mm)
    k = to_width_mm / from_width_mm
    return focal_mm * k, fstop * k


def pinhole_fstop_for_thin_lens(focal_mm: float, fstop: float, focus_m: float) -> float:
    """f-number to give a pinhole-model renderer so its blur equals a real lens at this focus."""
    s = _lens_check(focal_mm, fstop, focus_m)
    return fstop * (s - focal_mm) / s


# ---------------------------------------------------------------- focus pulls

def ease(name: str, t: float, overshoot: float = 0.04) -> float:
    """Map 0..1 pull time to 0..1 pull progress."""
    t = min(1.0, max(0.0, t))
    if name == "linear":
        return t
    if name == "ease-in":
        return t**3
    if name == "ease-out":
        return 1.0 - (1.0 - t) ** 3
    if name == "ease-in-out":
        return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)  # smootherstep
    if name == "settle":
        # arrives at 70 % of the time, runs past by `overshoot`, eases back
        if t < 0.7:
            return (1.0 + overshoot) * ease("ease-in-out", t / 0.7)
        return 1.0 + overshoot * (1.0 - ease("ease-in-out", (t - 0.7) / 0.3))
    raise ValueError(f"unknown ease {name!r}")


EASES = ("linear", "ease-in", "ease-out", "ease-in-out", "settle")


def interpolate_focus_m(start_m: float, end_m: float, progress: float) -> float:
    """Interpolate in 1/distance, so blur on each subject changes evenly.

    An overshoot past a distant target could cross infinity; it stops at four
    times the further distance so the result is always a usable focus setting.
    """
    _positive(start_m=start_m, end_m=end_m)
    inv = (1.0 - progress) / start_m + progress / end_m
    return 1.0 / max(inv, 0.25 / max(start_m, end_m))
