"""Bake story objects into the same NanoGS point layout as the plane and train.
Coordinates: X depth (negative toward camera), Y right, Z up. Units are metres.
"""
import math
from generate_b08_plane_splat import OUTPUT, write_ply


class Model:
    def __init__(self):
        self.points = []

    def dot(self, p, color):
        self.points.append((*p, color, .93, 'body'))

    def box(self, center, size, color):
        steps = [max(1, math.ceil(d/.05)) for d in size]
        for axis in range(3):
            b, c = (axis+1)%3, (axis+2)%3
            for side in (-.5, .5):
                p = list(center)
                p[axis] += side*size[axis]
                for i in range(steps[b]+1):
                    p[b] = center[b]+size[b]*(i/steps[b]-.5)
                    for j in range(steps[c]+1):
                        p[c] = center[c]+size[c]*(j/steps[c]-.5)
                        self.dot(p, color)

    def ball(self, center, radii, color):
        rx, ry, rz = radii
        n = max(12, math.ceil(4*math.pi*(rx*ry+ry*rz+rx*rz)/.006))
        for i in range(n):
            z = (2*i+1)/n-1
            r = math.sqrt(1-z*z)
            a = i*2.39996323
            self.dot((center[0]+rx*r*math.cos(a), center[1]+ry*r*math.sin(a), center[2]+rz*z), color)

    def rod(self, a, b, radius, color):
        n = max(1, math.ceil(math.dist(a,b)/.05))
        for i in range(n+1):
            self.ball(tuple(x+(y-x)*i/n for x,y in zip(a,b)), (radius,)*3, color)

    def wire(self, path, radius, color):
        for a,b in zip(path,path[1:]):
            self.rod(a,b,radius,color)


def generate():
    from objects_first import FIRST
    from objects_middle import MIDDLE
    from objects_last import LAST
    for key, draw in {**FIRST, **MIDDLE, **LAST}.items():
        m = Model()
        draw(m)
        assert len(m.points) >= 256
        print(key, write_ply(OUTPUT.with_name(f'GS_{key}.ply'), m.points))


if __name__ == '__main__':
    generate()
