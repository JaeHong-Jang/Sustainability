import cv2
import numpy as np

# GoPro HERO9, 105.4 degrees across the diagonal
# camera axes: x to the right, y down, z forward
W, H = 2048, 1536
F = np.hypot(W, H) / 2 / np.tan(np.radians(105.38560485839844 / 2))
CENTER = np.array([W / 2, H / 2])


def down(tilt, roll):
    # direction of gravity for a camera tilted by these angles (degrees)
    z, x = np.sin(np.radians(tilt)), np.sin(np.radians(roll))
    return np.stack([x, np.sqrt(np.maximum(1 - x * x - z * z, 1e-6)), z], -1)


def tilt_and_roll(gravity):
    # from the camera's gravity vector, photos taken from buses have none
    size = np.linalg.norm(gravity)
    if size < 0.5:
        return None
    x, _, z = np.degrees(np.arcsin(np.asarray(gravity) / size))
    return z, x


def above_horizon(points, g):
    # angle above the horizontal plane, degrees
    points = np.atleast_2d(points)
    ray = np.column_stack([(points - CENTER) / F, np.ones(len(points))])
    return np.degrees(np.arcsin(-(ray / np.linalg.norm(ray, axis=1, keepdims=True)) @ g))


def pixels(azimuth, elevation, g):
    # where a direction appears in the photo
    front = np.array([0, 0, 1]) - g * g[2]
    front /= np.linalg.norm(front)
    a, e = np.radians(azimuth)[..., None], np.radians(elevation)[..., None]
    d = np.cos(e) * np.cos(a) * front + np.cos(e) * np.sin(a) * np.cross(g, front) - np.sin(e) * g
    return CENTER + F * d[..., :2] / d[..., 2:]


def middle_and_step(lines):
    return (lines[:, :2] + lines[:, 2:]) / 2, lines[:, 2:] - lines[:, :2]


def lengths(lines):
    return np.hypot(*(lines[:, 2:] - lines[:, :2]).T)


def off_vertical(lines, g):
    # angle between each line and the plumb line through its middle
    m, d = middle_and_step(lines)
    g = g[..., None]
    x = CENTER[0] * g[..., 2, :] + F * g[..., 0, :] - m[:, 0] * g[..., 2, :]
    y = CENTER[1] * g[..., 2, :] + F * g[..., 1, :] - m[:, 1] * g[..., 2, :]
    angle = np.degrees(np.arctan2(d[:, 0] * y - d[:, 1] * x, d[:, 0] * x + d[:, 1] * y))
    return (angle + 90) % 180 - 90


def off_point(lines, p):
    # angle between each line and the direction to p, and the distance to p
    m, d = middle_and_step(lines)
    x, y = np.moveaxis(np.asarray(p)[..., None, :] - m, -1, 0)
    return np.degrees(np.arctan2(np.abs(d[:, 0] * y - d[:, 1] * x), np.abs(d[:, 0] * x + d[:, 1] * y))), np.hypot(x, y)


def find_lines(image):
    gray = cv2.createCLAHE(2.0, (8, 8)).apply(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
    lines = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(gray)[0].reshape(-1, 4)
    return lines[lengths(lines) >= 42]


def vertical_lines(lines):
    # poles, building edges
    x, y = np.abs(middle_and_step(lines)[1]).T
    length, top = lengths(lines), np.minimum(lines[:, 1], lines[:, 3])
    k = (np.degrees(np.arctan2(x, y)) < 24) & (length >= 50) & (top < H * 0.55)
    return lines[k], np.minimum(length[k], 320)


def fit_vertical(lines, weight, sensor, start=None):
    # tilt and roll that agree with most vertical lines, kept near the sensor reading
    def best(tilt, roll, width):
        tilt, roll = (x.ravel() for x in np.meshgrid(tilt, roll, indexing="ij"))
        score = (weight * np.exp(-0.5 * (off_vertical(lines, down(tilt, roll)) / width) ** 2)).sum(1)
        if sensor is not None:
            score -= 175 * (((tilt - sensor[0]) / 3) ** 2 + ((roll - sensor[1]) / 2) ** 2)
        k = score.argmax()
        return tilt[k], roll[k]

    steps = 0.4, 0.15
    if start is None:
        steps = 0.3, 0.1
        if sensor is None:
            start = best(np.arange(-12, 26, 0.5), np.arange(-12, 12.1, 0.5), 0.8)
        else:
            start = best(sensor[0] + np.arange(-8, 8.1, 0.5), sensor[1] + np.arange(-6, 6.1, 0.5), 0.8)
    for step in steps:
        start = best(start[0] + step * np.arange(-4, 5), start[1] + step * np.arange(-4, 5), 0.6)
    return start


def road_lines(lines, g):
    # below the horizon, neither level nor vertical
    length = lengths(lines)
    ends = np.array([above_horizon(lines[:, :2], g), above_horizon(lines[:, 2:], g)])
    low, high = ends.min(0), ends.max(0)
    angle = np.degrees(np.arctan2(lines[:, 3] - lines[:, 1], lines[:, 2] - lines[:, 0]))
    level = np.abs((angle - np.degrees(np.arctan2(-g[0], g[1])) + 90) % 180 - 90) <= 8
    upright = (np.abs(off_vertical(lines, g)) < 5) & (high > -7)
    k = (low < -2.5) & (high < 1) & ~level & ~upright
    return lines[k], np.minimum(length[k], 420) * np.clip(-low[k] / 6, 0.3, 1.5)


def first_guess(lines, weight, g, direction):
    # vanishing point near the direction of the mapped link
    azimuth, elevation = np.meshgrid(np.arange(direction - 16, direction + 16.1, 0.5), np.arange(-12, 12.1, 0.4))
    points = pixels(azimuth, elevation, g).reshape(-1, 2)
    angle, distance = off_point(lines, points)
    return points[(weight * np.exp(-0.5 * (angle / 0.9) ** 2) * (distance > 70)).sum(1).argmax()]


def fit_vanishing_point(lines, weight, p):
    for _ in range(12):
        angle, distance = off_point(lines, p)
        k = (angle < 1.1) & (distance > 70)
        if k.sum() < 3:
            return None
        normal = np.column_stack([lines[k, 3] - lines[k, 1], lines[k, 0] - lines[k, 2]])
        normal /= np.linalg.norm(normal, axis=1, keepdims=True)
        w = weight[k] / np.maximum(distance[k], 60)
        old, p = p, np.linalg.lstsq(normal * w[:, None], (normal * lines[k, :2]).sum(1) * w, rcond=None)[0]
        if np.hypot(*(p - old)) < 0.3:
            break
    return p if -500 < p[0] < W + 500 and -400 < p[1] < H + 400 else None


def measure(path, sensor, direction, draws=60):
    # slope of the road (%), the angle between its vanishing point and the horizontal plane
    lines = find_lines(cv2.imread(str(path)))
    vertical, vertical_weight = vertical_lines(lines)
    if sensor is None and len(vertical) < 3:
        return None
    pose = fit_vertical(vertical, vertical_weight, sensor) if len(vertical) else sensor
    g = down(*pose)
    road, weight = road_lines(lines, g)
    p = fit_vanishing_point(road, weight, first_guess(road, weight, g, direction)) if len(road) >= 4 else None
    if p is None:
        return None

    # standard error, resampling the lines
    rng, angles = np.random.default_rng(1), []
    for _ in range(draws):
        g_i = g
        if len(vertical):
            i = rng.integers(0, len(vertical), len(vertical))
            g_i = down(*fit_vertical(vertical[i], vertical_weight[i], sensor, pose))
        j = rng.integers(0, len(road), len(road))
        p_i = fit_vanishing_point(road[j], weight[j], p)
        if p_i is not None:
            angles.append(above_horizon(p_i, g_i)[0])
    error = np.std(angles) if len(angles) > draws / 2 else 9

    on_plumb = vertical[np.abs(off_vertical(vertical, g)) < 1]
    angle, distance = off_point(road, p)
    return {"slope": 100 * np.tan(np.radians(above_horizon(p, g)[0])), "error": 100 * np.tan(np.radians(error)),
            "vertical_lines": len(on_plumb), "spread": np.ptp(on_plumb[:, [0, 2]].mean(1)) if len(on_plumb) else 0,
            "azimuth": np.degrees(np.arctan2(p[0] - CENTER[0], F)),
            "g": g, "point": p, "edges": road[(angle < 1.1) & (distance > 70)]}
