"""Offscreen PNG renders of the enclosure (trimesh mesh -> matplotlib Poly3DCollection)."""
import tempfile
from pathlib import Path
from typing import Literal

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from build123d import Part, export_stl  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

COLORS = {"base": "#5b7fa6", "lid": "#d9d4c7", "stand": "#8a8a8a", "board": "#2f7d4a"}
VIEWS = {"iso": (28, -55), "front": (90, -90), "exploded": (22, -60)}


def _mesh(part: Part) -> trimesh.Trimesh:
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "m.stl"
        export_stl(part, str(f), tolerance=0.2, angular_tolerance=0.3)
        return trimesh.load(f, force="mesh")


def render_png(parts: dict[str, Part], view: Literal["iso", "front", "exploded"], path: Path) -> None:
    fig = plt.figure(figsize=(8, 6), dpi=120)
    ax = fig.add_subplot(projection="3d")
    light = np.array([0.3, -0.5, 0.8])
    light /= np.linalg.norm(light)
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for name, part in parts.items():
        m = _mesh(part)
        tris = m.vertices[m.faces]
        shade = 0.45 + 0.55 * np.clip(m.face_normals @ light, 0, 1)
        base = np.array(matplotlib.colors.to_rgb(COLORS.get(name, "#999999")))
        fc = np.clip(base * shade[:, None], 0, 1)
        coll = Poly3DCollection(tris, facecolors=fc, edgecolors=fc, linewidths=0.3)
        ax.add_collection3d(coll)
        lo, hi = np.minimum(lo, m.bounds[0]), np.maximum(hi, m.bounds[1])
    c, r = (lo + hi) / 2, (hi - lo).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r)
    ax.set_ylim(c[1] - r, c[1] + r)
    ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(*VIEWS[view])
    ax.set_axis_off()
    ax.set_title(view)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
