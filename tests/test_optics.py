"""Known-answer tests. Published values come from the ZEISS Supreme Prime
depth-of-field tables in metres (circle of confusion 0.025 mm)."""
import math

import pytest

import dof_core as core

# (focal mm, f-number, focus m, near m, far m) as printed, rounded to 1 mm.
ZEISS = [
    (50, 1.52, 3, 2.871, 3.141), (50, 2.0, 3, 2.833, 3.188), (50, 2.828, 3, 2.769, 3.273),
    (50, 1.52, 1, 0.986, 1.015), (50, 2.0, 10, 8.340, 12.484), (50, 4.0, 2, 1.855, 2.169),
    (50, 8.0, 5, 3.582, 8.278), (50, 16.0, 3, 2.038, 5.682),
    (25, 2.0, 6, 4.060, 11.494), (25, 2.828, 6, 3.579, 18.540), (25, 4.0, 1.5, 1.214, 1.963),
]


@pytest.mark.parametrize("focal,fstop,focus,near,far", ZEISS)
def test_limits_match_published_table(focal, fstop, focus, near, far):
    got_near, got_far = core.limits_m(focal, fstop, 0.025, focus)
    assert got_near == pytest.approx(near, rel=0.0015, abs=0.001)
    assert got_far == pytest.approx(far, rel=0.0015, abs=0.001)


def test_hyperfocal_worked_example():
    # 50 mm, f/8, 0.03 mm: about 10.467 m.
    assert core.hyperfocal_m(50, 8, 0.03) == pytest.approx(10.4667, abs=1e-3)


def test_focusing_at_hyperfocal_holds_half_of_it_to_infinity():
    h = core.hyperfocal_m(35, 4, 0.025)
    near, far = core.limits_m(35, 4, 0.025, h)
    assert math.isinf(far)
    assert near == pytest.approx(h / 2, rel=0.005)


def test_limits_are_where_blur_equals_coc():
    for model in core.MODELS:
        near, far = core.limits_m(85, 2, 0.02, 1.4, model)
        assert core.blur_mm(85, 2, 1.4, near, model) == pytest.approx(0.02)
        assert core.blur_mm(85, 2, 1.4, far, model) == pytest.approx(0.02)


def test_blur_matches_textbook_formula_and_infinity():
    f, n, s, d = 85.0, 1.8, 1200.0, 3000.0
    expected = (f / n) * abs(d - s) / d * f / (s - f)
    assert core.blur_mm(f, n, s / 1000, d / 1000) == pytest.approx(expected)
    assert core.blur_mm(f, n, s / 1000, math.inf) == pytest.approx(f * f / (n * (s - f)))


def test_pinhole_fstop_reproduces_thin_lens_blur():
    adjusted = core.pinhole_fstop_for_thin_lens(100, 2.8, 0.4)
    assert adjusted == pytest.approx(2.1)
    assert core.blur_mm(100, adjusted, 0.4, 0.6, "pinhole") == pytest.approx(core.blur_mm(100, 2.8, 0.4, 0.6))


@pytest.mark.parametrize("near,far", [(0.55, 0.62), (2.0, 5.0), (3.0, math.inf)])
def test_solver_round_trips(near, far):
    focus, fstop = core.focus_and_fstop_for_range(50, 0.025, near, far)
    got_near, got_far = core.limits_m(50, fstop, 0.025, focus)
    assert got_near == pytest.approx(near)
    assert got_far == pytest.approx(far) if not math.isinf(far) else math.isinf(got_far)


def test_coc_conventions():
    assert core.coc_from_diagonal(36, 24) == pytest.approx(0.02884, abs=1e-5)
    assert core.coc_from_pixels(2, 36, 3840) == pytest.approx(0.01875)


def test_airy_tstop_and_equivalence():
    assert core.airy_diameter_mm(8) == pytest.approx(0.01074, abs=1e-5)
    # 75 % transmission: f/2 is about T2.3.
    assert core.fstop_from_tstop(2 / math.sqrt(0.75), 0.75) == pytest.approx(2.0)
    focal, fstop = core.equivalent_lens(50, 2.8, 36, 24.89)
    a = core.blur_mm(50, 2.8, 3, math.inf) / 36
    b = core.blur_mm(focal, fstop, 3, math.inf) / 24.89
    assert a == pytest.approx(b, rel=0.01)


@pytest.mark.parametrize("fit,size,expected", [
    ("AUTO", (1920, 1080), 36.0), ("AUTO", (1080, 1920), 20.25), ("HORIZONTAL", (1080, 1920), 36.0),
    ("VERTICAL", (1080, 1920), 13.5),
])
def test_sensor_width_across_the_image(fit, size, expected):
    assert core.image_width_on_sensor_mm(36, 24, fit, *size) == pytest.approx(expected)


def test_ease_and_reciprocal_interpolation():
    for name in core.EASES:
        assert core.ease(name, 0) == pytest.approx(0)
        assert core.ease(name, 1) == pytest.approx(1)
    assert core.ease("settle", 0.7) == pytest.approx(1.04)
    assert core.interpolate_focus_m(0.5, 2.0, 0.5) == pytest.approx(0.8)  # harmonic, not 1.25


@pytest.mark.parametrize("call", [
    lambda: core.blur_mm(50, 0, 2, 3), lambda: core.blur_mm(50, 2, 0.04, 3),
    lambda: core.limits_m(50, 2, -1, 3), lambda: core.ease("bounce", 0.5),
    lambda: core.blur_mm(50, 2, 2, 3, "fisheye"),
])
def test_bad_input_is_rejected(call):
    with pytest.raises(ValueError):
        call()
