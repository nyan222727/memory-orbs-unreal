"""Draw a miniature coastal railcar in metres. X is depth, Y runs along the track."""
import math
import random
from generate_b08_plane_splat import OUTPUT, write_ply


def railcar():
    rng = random.Random(16)
    points = []
    ivory, orange = (.99, .84, .56), (.99, .31, .075)
    glass, steel, lamp = (.055, .16, .24), (.23, .27, .31), (1., .96, .62)

    def dot(x, y, z, color):
        pos = [v + rng.uniform(-.009, .009) for v in (x, y, z)]
        points.append((*pos, color, rng.uniform(.73, .96), 'body'))

    for side in (-1, 1):
        for i in range(-32, 33):
            y = i * .05
            for j in range(-7, 10):
                z = j * .05
                color = orange if j <= -3 or j == 8 else ivory
                if 0 <= j <= 5 and abs(i) % 8 not in (0, 7):
                    color = glass
                    if j == 5:
                        color = (.35, .59, .72)
                if abs(i) in (24, 31) and j < 7:
                    color = steel
                dot(side * .39, y, z, color)
            for j in range(9):
                x = j * .05
                dot(side * x, y, .55 - .6 * x*x, (.62, .67, .7))
        for i in range(-7, 8):
            for j in range(-7, 10):
                color = orange if j < -2 else ivory
                if 0 <= j <= 5 and 1 <= abs(i) <= 6:
                    color = glass
                if j == -4 and abs(i) in (4, 5):
                    color = lamp
                dot(i*.05, side*1.61, j*.05, color)
        for hub in (-1.25, -.87, .87, 1.25):
            for i in range(20):
                angle = math.tau * i / 20
                dot(side*.31, hub+.14*math.cos(angle), -.43+.14*math.sin(angle), steel)
        for i in range(-35, 36):
            dot(side*.31, i*.05, -.59, (.62, .5, .34))
    return points


if __name__ == '__main__':
    path = OUTPUT.with_name('GS_Y16_Train.ply')
    points = railcar()
    assert len(points) > 3000 and max(abs(p[1]) for p in points) < 1.8
    print(path, write_ply(path, points))
