"""Readers for the GPJATK dataset (Kwolek et al. 2019). The data itself stays in
training/data/gpjatk/ (git-ignored; CC BY-NC-ND 4.0 + release agreement)."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "data" / "gpjatk"
MOCAP_HZ = 100.0
VIDEO_FPS = 25.0


@dataclass
class Camera:
    name: str
    f: float
    kappa1: float
    cx: float
    cy: float
    sx: float
    R: np.ndarray
    T: np.ndarray
    width: int
    height: int

    @property
    def vfov_deg(self) -> float:
        return float(np.degrees(2 * np.arctan((self.height / 2) / self.f)))

    @property
    def centre_world(self) -> np.ndarray:
        return -self.R.T @ self.T

    @property
    def axis_world(self) -> np.ndarray:
        """Optical axis (camera +z) in world coordinates."""
        return self.R.T @ np.array([0.0, 0.0, 1.0])

    def project(self, X: np.ndarray) -> np.ndarray:
        """World points (n, 3) in mm -> pixel coordinates (n, 2), Tsai model with radial distortion."""
        Xc = X @ self.R.T + self.T
        xu = self.f * Xc[:, 0] / Xc[:, 2]
        yu = self.f * Xc[:, 1] / Xc[:, 2]
        # undistorted -> distorted: xu = xd (1 + k r_d^2); solve by fixed-point iteration
        xd, yd = xu.copy(), yu.copy()
        for _ in range(20):
            r2 = xd ** 2 + yd ** 2
            xd, yd = xu / (1 + self.kappa1 * r2), yu / (1 + self.kappa1 * r2)
        return np.stack([self.sx * xd + self.cx, yd + self.cy], axis=1)


def _tsai_R(rx, ry, rz) -> np.ndarray:
    sa, ca, sb, cb, sg, cg = np.sin(rx), np.cos(rx), np.sin(ry), np.cos(ry), np.sin(rz), np.cos(rz)
    return np.array([
        [cb * cg, cg * sa * sb - ca * sg, sa * sg + ca * cg * sb],
        [cb * sg, sa * sb * sg + ca * cg, ca * sb * sg - cg * sa],
        [-sb, cb * sa, ca * cb],
    ])


def load_camera(path: Path) -> Camera:
    root = ET.parse(path).getroot()
    g, i, e = root.find("Geometry").attrib, root.find("Intrinsic").attrib, root.find("Extrinsic").attrib
    R = _tsai_R(float(e["rx"]), float(e["ry"]), float(e["rz"]))
    T = np.array([float(e["tx"]), float(e["ty"]), float(e["tz"])])
    return Camera(root.attrib["name"], float(i["focal"]), float(i["kappa1"]), float(i["cx"]), float(i["cy"]),
                  float(i["sx"]), R, T, int(g["width"]), int(g["height"]))


def _tolerant_c3d():
    """Some GPJATK c3d files repeat a metadata parameter (e.g. BODYMASS); the c3d
    package refuses them. Keep the first copy instead; marker data is unaffected."""
    import c3d
    group = c3d.c3d.Group
    if not getattr(group, "_gaitsafe_tolerant", False):
        original = group.add_param

        def add_param(self, name, **kwargs):
            if isinstance(name, str) and name.upper() in self._params:
                return
            return original(self, name, **kwargs)
        group.add_param = add_param
        group._gaitsafe_tolerant = True
    return c3d


def load_markers(path: Path, names: list[str]) -> tuple[dict[str, np.ndarray], int]:
    """Marker trajectories in mm (NaN where missing) and the c3d first frame number."""
    c3d = _tolerant_c3d()
    with open(path, "rb") as fh:
        r = c3d.Reader(fh)
        labels = [l.strip() for l in r.point_labels]
        idx = {n: labels.index(n) for n in names}
        frames = []
        for _, points, _ in r.read_frames():
            frames.append(points[:, :4].copy())
        first = r.first_frame
    P = np.stack(frames)                         # (n, points, 4): x, y, z, residual
    out = {}
    for n, k in idx.items():
        x = P[:, k, :3].astype(float)
        x[P[:, k, 3] < 0] = np.nan               # c3d: negative residual = invalid sample
        out[n] = x
    return out, int(first)


def sequences() -> list[dict]:
    """Rows from ListOfSequences.txt: id, person, start frame, frame count, offset, has mocap."""
    text = (ROOT / "ListOfSequences.txt").read_text(encoding="latin-1")
    out = []
    for m in re.finditer(r"\* (p(\d+)s(\d+)) - .*?\n\s*start frame: (\d+), number of frames: (\d+), "
                         r"frames offset: (-?\d+), MoCap data: (\w+)", text):
        out.append({"id": m.group(1), "person": int(m.group(2)), "seq": int(m.group(3)),
                    "start": int(m.group(4)), "frames": int(m.group(5)), "offset": int(m.group(6)),
                    "mocap": m.group(7).lower() == "yes"})
    return out


def heights() -> dict[int, float]:
    out = {}
    for line in (ROOT / "ActorsData.txt").read_text(encoding="latin-1").splitlines():
        parts = [x for x in line.strip().split("	") if x.strip()]
        if len(parts) >= 4 and re.fullmatch(r"p\d+", parts[0].strip()):
            out[int(parts[0].strip()[1:])] = float(parts[3])
    return out
