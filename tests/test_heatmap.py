import numpy as np
from scripts import heatmap


def colorize(values, inside):
    render = getattr(heatmap, 'colorize', None)
    assert callable(render), 'Zugängliche Rasterdarstellung fehlt'
    return render(values, inside)


def luminance(hex_color):
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in rgb]
    return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


def test_palette_has_seven_increasing_brightness_classes():
    palette = getattr(heatmap, 'COLORS', [])
    assert len(palette) == 7
    values = [luminance(color) for color in palette]
    assert all(a < b for a, b in zip(values, values[1:]))


def test_no_data_is_patterned_and_outside_is_transparent():
    values = np.full((16, 16), np.inf)
    inside = np.ones_like(values, dtype=bool)
    inside[0, 0] = False
    rgba = colorize(values, inside)
    assert rgba[0, 0, 3] == 0
    assert len(np.unique(rgba[inside, :3], axis=0)) == 2
    assert np.all(rgba[inside, 3] == 255)


def test_classes_use_opaque_palette_without_changing_distances():
    values = np.array([[0, 15, 30, 60, 120, 240, 360]], dtype=float)
    original = values.copy()
    rgba = colorize(values, np.ones_like(values, dtype=bool))
    assert np.all(rgba[:, :, 3] == 255)
    assert len(np.unique(rgba[0], axis=0)) == 7
    np.testing.assert_array_equal(values, original)


def test_nan_is_missing_not_a_long_distance():
    values = np.full((16, 16), np.nan)
    rgba = colorize(values, np.ones_like(values, dtype=bool))
    assert len(np.unique(rgba[:, :, :3].reshape(-1, 3), axis=0)) == 2
