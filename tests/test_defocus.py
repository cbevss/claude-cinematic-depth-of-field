import math

import numpy as np
import pytest

import dof_core as core
import defocus

PIL = pytest.importorskip("PIL.Image")


def test_kernel_is_normalised_and_round():
    k = defocus.aperture_kernel(21)
    assert k.sum() == pytest.approx(1, abs=1e-5)
    support = (k > k.max() / 2).sum()
    assert support == pytest.approx(math.pi * 10.5**2, rel=0.06)


def test_ratio_two_halves_the_width():
    k = defocus.aperture_kernel(40, ratio=2.0)
    rows, cols = np.nonzero(k > k.max() / 2)
    assert np.ptp(rows) + 1 == pytest.approx(40, abs=1)
    assert np.ptp(cols) + 1 == pytest.approx(20, abs=1)


def test_triangle_has_a_vertex_on_the_left_like_blender():
    k = defocus.aperture_kernel(41, blades=3)
    cols = (k > k.max() / 2).sum(axis=0)
    used = np.nonzero(cols)[0]
    assert cols[used[0]] < cols[used[-1]] / 4


def test_signed_blur_matches_the_calculator():
    depth = np.array([[1.0, 2.0, 4.0, 1e10]])
    got = defocus.signed_blur_px(depth, 50, 2, 2.0, 36, 1920)
    for value, d in zip(got[0], [1.0, 2.0, 4.0, math.inf]):
        assert abs(value) == pytest.approx(core.mm_to_px(core.blur_mm(50, 2, 2.0, d), 36, 1920), rel=1e-4)
    assert got[0, 0] < 0 < got[0, 2]


def test_flat_field_and_point_energy_are_preserved():
    flat = np.full((64, 64, 3), 0.4, np.float32)
    out = defocus.defocus([(flat, np.full((64, 64), 12.0), None)])
    assert np.allclose(out, 0.4, atol=1e-3)
    point = np.zeros((129, 129, 3), np.float32)
    point[64, 64] = 100.0
    out = defocus.defocus([(point, np.full((129, 129), 20.0), None)])
    assert out[..., 0].sum() == pytest.approx(100, rel=0.01)
    assert (out[..., 0] > out.max() / 2).sum() == pytest.approx(math.pi * 100, rel=0.08)


def test_in_focus_pixels_are_untouched():
    rng = np.random.default_rng(1)
    image = rng.random((32, 32, 3)).astype(np.float32)
    out = defocus.defocus([(image, np.zeros((32, 32)), None)])
    assert np.allclose(out, image, atol=1e-6)


def test_blurred_background_does_not_bleed_onto_a_sharp_subject():
    image = np.zeros((64, 64, 3), np.float32)
    image[..., 1] = 1.0  # green background
    image[20:44, 20:44] = (1.0, 0.0, 0.0)
    blur = np.full((64, 64), 16.0)
    blur[20:44, 20:44] = 0.0
    out = defocus.defocus([(image, blur, None)])
    assert np.allclose(out[24:40, 24:40], (1, 0, 0), atol=1e-4)


def test_defocused_foreground_has_a_soft_edge_over_a_sharp_background():
    image = np.zeros((64, 96, 3), np.float32)
    image[..., 1] = 1.0
    image[:, :48] = (1.0, 0.0, 0.0)
    blur = np.zeros((64, 96))
    blur[:, :48] = -16.0
    out = defocus.defocus([(image, blur, None)])
    row = out[32, :, 0]
    assert 0.35 < row[47] < 0.65 and 0.35 < row[48] < 0.65  # half covered at the edge
    assert row[30] > 0.99 and row[70] < 0.01


def test_png_and_npy_round_trip_through_the_command_line(tmp_path):
    PIL.fromarray(np.full((40, 60, 3), 128, np.uint8)).save(tmp_path / "in.png")
    np.save(tmp_path / "z.npy", np.full((40, 60), 4.0, np.float32))
    code = defocus.main(["--image", str(tmp_path / "in.png"), "--depth", str(tmp_path / "z.npy"),
                         "--lens", "50", "--fstop", "2", "--focus", "2", "--out", str(tmp_path / "out.png")])
    assert code == 0
    with PIL.open(tmp_path / "out.png") as out:
        assert np.abs(np.asarray(out, np.int16) - 128).max() <= 1


def test_mismatched_depth_is_an_error(tmp_path):
    PIL.new("RGB", (8, 8)).save(tmp_path / "in.png")
    np.save(tmp_path / "z.npy", np.ones((4, 4), np.float32))
    assert defocus.main(["--image", str(tmp_path / "in.png"), "--depth", str(tmp_path / "z.npy"), "--lens", "50",
                         "--fstop", "2", "--focus", "2", "--out", str(tmp_path / "o.png")]) == 2


def test_sequence_with_per_frame_focus(tmp_path):
    checker = (np.indices((40, 60)).sum(0) % 2 * 255).astype(np.uint8)
    for frame in (7, 8):
        PIL.fromarray(np.dstack([checker] * 3)).save(tmp_path / f"in_{frame:04d}.png")
    np.save(tmp_path / "z.npy", np.full((40, 60), 4.0, np.float32))  # one static depth map is allowed
    (tmp_path / "focus.csv").write_text("frame,focus_m\n7,4.0\n8,1.0\n", encoding="utf-8")
    args = ["--image", str(tmp_path / "in_####.png"), "--depth", str(tmp_path / "z.npy"), "--lens", "50",
            "--fstop", "1.4", "--focus-csv", str(tmp_path / "focus.csv"), "--out", str(tmp_path / "out_####.png")]
    assert defocus.main([*args, "--frames", "7", "8"]) == 0
    sharp, soft = (np.asarray(PIL.open(tmp_path / f"out_{f:04d}.png"), float).std() for f in (7, 8))
    assert sharp > 100 and soft < 20
    assert defocus.main([*args, "--frames", "7", "9"]) == 2  # no focus for frame 9
    (tmp_path / "in_0008.png").unlink()
    (tmp_path / "out_0007.png").unlink()
    assert defocus.main([*args, "--frames", "7", "8"]) == 2  # a gap stops it before any work
    assert not (tmp_path / "out_0007.png").exists()
