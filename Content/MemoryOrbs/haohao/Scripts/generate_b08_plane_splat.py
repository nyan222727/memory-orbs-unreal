"""Generate a compact, deterministic Gaussian-splat plane silhouette PLY.

The PLY coordinates follow the NanoGS importer's COLMAP conversion:
PLY (x, y, z) maps to Unreal (z, x, -y). Points are in meters.
"""
import math
import random
import struct
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[1] / "Sources" / "GS_B08_Plane.ply"
SEED = 808
STEP = 0.045
SH_C0 = 0.28209479177387814


def plane_region(x, y):
    span = abs(y)
    # Swept wings: wide near the fuselage, narrowing toward rounded tips.
    if span <= 1.58:
        t = span / 1.58
        if -0.43 + 0.10 * t <= x <= 0.30 - 0.48 * t:
            return "wing"
    # Fuselage and nose, tapered toward both ends.
    if -1.38 <= x <= 1.33:
        t = (x + 1.38) / 2.71
        body_width = 0.045 + 0.10 * math.sin(math.pi * t) ** 0.65
        if span <= body_width:
            return "body"
    # Horizontal tailplane.
    if span <= 0.54 and -1.43 + 0.10 * (span / 0.54) <= x <= -1.02:
        return "tail"
    return None


def rgb_for(region, x, y, rng):
    if region == "body":
        base = (0.78, 0.83, 1.00) if rng.random() > 0.2 else (0.98, 0.86, 0.72)
        if x > 0.86:  # small bright nose cluster
            base = (0.70, 0.91, 1.00)
    elif region == "wing":
        base = (0.42, 0.58, 1.00) if abs(y) > 0.72 else (0.66, 0.57, 1.00)
    else:
        base = (0.90, 0.70, 1.00)
    tint = rng.uniform(0.90, 1.06)
    return tuple(min(0.98, c * tint) for c in base)


def make_points():
    rng = random.Random(SEED)
    points = []
    y = -1.62
    while y <= 1.62:
        x = -1.48
        while x <= 1.40:
            region = plane_region(x, y)
            if region:
                # Slight jitter and thickness keep this from reading as a flat decal.
                px = x + rng.uniform(-0.012, 0.012)
                py = y + rng.uniform(-0.012, 0.012)
                pz = rng.gauss(0.0, 0.035 if region != "body" else 0.045)
                rgb = rgb_for(region, x, y, rng)
                alpha = rng.uniform(0.78, 0.96)
                points.append((px, py, pz, rgb, alpha, region))
            x += STEP
        y += STEP

    # Vertical tail fin: a small volume above the rear fuselage.
    for _ in range(90):
        x = rng.uniform(-1.43, -1.05)
        y = rng.uniform(-0.095, 0.095)
        z = rng.uniform(0.025, 0.28)
        rgb = (0.74, 0.68, 1.00)
        points.append((x, y, z, rgb, rng.uniform(0.72, 0.92), "fin"))

    # A sparse, asymmetric particle wake around the nose and wingtips.
    anchors = ((1.38, 0.0, 0.0), (0.10, -1.63, 0.0), (0.10, 1.63, 0.0), (-1.48, 0.0, 0.0))
    for ax, ay, az in anchors:
        for _ in range(22):
            x = ax + rng.gauss(0.0, 0.10)
            y = ay + rng.gauss(0.0, 0.10)
            z = az + rng.gauss(0.0, 0.10)
            rgb = rng.choice(((0.50, 0.72, 1.00), (0.80, 0.67, 1.00), (0.98, 0.83, 0.68)))
            points.append((x, y, z, rgb, rng.uniform(0.35, 0.72), "dust"))
    return points


def write_ply(path=OUTPUT, points=None):
    if points is None:
        points = make_points()
    # xyz, SH DC RGB, opacity logit, log-scales XYZ, quaternion WXYZ.
    props = ["x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2", "opacity",
             "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3"]
    header = ["ply", "format binary_little_endian 1.0",
              "comment haohao " + path.stem,
              "element vertex %d" % len(points)]
    header.extend("property float %s" % name for name in props)
    header.append("end_header")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as stream:
        stream.write(("\n".join(header) + "\n").encode("ascii"))
        for x, y, z, rgb, alpha, region in points:
            # Importer maps PLY (x, y, z) to UE (z, x, -y).
            sh = tuple((channel - 0.5) / SH_C0 for channel in rgb)
            opacity_logit = math.log(alpha / (1.0 - alpha))
            size = 0.045 if region not in ("dust", "fin") else 0.032
            vals = (y, -z, x, *sh, opacity_logit,
                    math.log(size), math.log(size * 0.72), math.log(size),
                    1.0, 0.0, 0.0, 0.0)
            stream.write(struct.pack("<14f", *vals))
    return len(points)


def write_preview(path=OUTPUT.with_suffix(".svg")):
    points = make_points()
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="780" viewBox="0 0 1000 780">',
        '<defs><filter id="soft"><feGaussianBlur stdDeviation="3.5"/></filter></defs>',
        '<rect width="1000" height="780" rx="34" fill="#090c20"/>',
        '<text x="52" y="72" fill="#dfe5ff" font-family="Arial,sans-serif" font-size="25" letter-spacing="3">B08 / EXCHANGE APPLICATION</text>',
        '<text x="52" y="108" fill="#8794c6" font-family="Arial,sans-serif" font-size="14" letter-spacing="2">GAUSSIAN SPLAT PLANE · TOP VIEW SOURCE PREVIEW</text>',
        '<g>',
    ]
    ordered = sorted(points, key=lambda point: point[1])
    for x, y, z, rgb, alpha, region in ordered:
        color = "#%02x%02x%02x" % tuple(round(max(0, min(1, c)) * 255) for c in rgb)
        sx = 500 + x * 150
        sy = 390 - y * 150 - z * 48
        halo = 5.3 if region != "dust" else 4.2
        core = 2.2 if region != "dust" else 1.7
        svg.append('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s" opacity="%.3f" filter="url(#soft)"/>' % (sx, sy, halo, color, alpha * 0.27))
        svg.append('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s" opacity="%.3f"/>' % (sx, sy, core, color, alpha))
    svg.extend([
        '</g>',
        '<text x="52" y="724" fill="#7782ad" font-family="Arial,sans-serif" font-size="13">1,246 splats · binary PLY source · isolated haohao prototype</text>',
        '</svg>',
    ])
    path.write_text("\n".join(svg), encoding="utf-8")
    return path


if __name__ == "__main__":
    count = write_ply()
    preview = write_preview()
    print("Wrote %d Gaussian splats to %s; preview %s" % (count, OUTPUT, preview))
