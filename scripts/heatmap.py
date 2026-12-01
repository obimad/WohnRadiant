"""Von der Routenberechnung getrennte, zugängliche Rasterdarstellung."""

import numpy as np

# Seven samples of Matplotlib's Cividis, ordered by increasing lightness.
COLORS = ["#00224e", "#2a3f6d", "#575d6d", "#7d7c78", "#a59c74", "#d2c060", "#fee838"]
# More people = darker; accessibility already uses darker for shorter distances.
DENSITY_COLORS = list(reversed(COLORS))
BREAKS = [15, 30, 60, 120, 240, 360]
VISUALIZATION = {"palette": "cividis", "near": "dunkelblau", "far": "gelb", "no_data": "grau-weiss schraffiert", "classes": 7}


def numeric_png(values,inside):
    known=inside&np.isfinite(values)
    metres=np.zeros(values.shape,dtype=np.uint32)
    metres[known]=np.clip(np.rint(values[known]*(4000/60)),0,16777215).astype(np.uint32)
    rgba=np.zeros((*values.shape,4),dtype=np.uint8)
    rgba[...,0]=(metres>>16)&255;rgba[...,1]=(metres>>8)&255;rgba[...,2]=metres&255
    rgba[inside,3]=128;rgba[known,3]=255
    return rgba


def colorize(values, inside, *, colors=COLORS, breaks=BREAKS):
    values, inside = np.asarray(values), np.asarray(inside, dtype=bool)
    rgba = np.zeros((*values.shape, 4), dtype=np.uint8)
    available = inside & np.isfinite(values)
    missing = inside & ~available
    rows, columns = np.indices(values.shape)
    stripe = (rows + columns) % 8 < 2
    pattern = np.where(stripe[..., None], [199, 209, 221], [248, 250, 252]).astype(np.uint8)
    rgba[missing, :3] = pattern[missing]
    rgb = np.array([[int(color[i:i + 2], 16) for i in (1, 3, 5)] for color in colors], dtype=np.uint8)
    rgba[available, :3] = rgb[np.digitize(values[available], breaks)]
    rgba[inside, 3] = 255
    return rgba
