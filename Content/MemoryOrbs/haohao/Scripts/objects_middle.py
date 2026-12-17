"""Sculpture, music, conversation, dinner, coffee and home."""
import math


IVORY = (.99, .91, .72)
GOLD = (1., .64, .12)
TEAL = (.03, .36, .38)
INK = (.05, .10, .22)
CORAL = (1., .19, .23)


def bust(m):
    stone = (.80, .90, .96)
    shadow = (.32, .48, .64)
    curls = (.48, .67, .81)
    m.box((0, 0, -1.47), (.94, 1.45, .22), INK)
    m.box((0, 0, -1.32), (.83, 1.27, .09), GOLD)
    m.ball((0, 0, -1.06), (.54, 1.15, .37), stone)
    m.ball((.05, 0, -.65), (.37, .39, .62), stone)
    m.ball((.04, 0, .52), (.66, .73, .95), stone)
    m.ball((-.12, 0, .19), (.49, .57, .63), stone)
    for s in (-1, 1):
        m.ball((0, s*.69, .39), (.15, .15, .25), stone)
        m.ball((-.56, s*.28, .49), (.08, .17, .066), shadow)
        m.rod((-.61, s*.13, .63), (-.54, s*.44, .69), .057, curls)
        m.ball((-.41, s*.61, .89), (.20, .18, .29), curls)
    m.ball((-.64, 0, .33), (.17, .105, .26), IVORY)
    m.ball((-.605, 0, -.015), (.051, .19, .048), shadow)
    m.ball((.11, 0, 1.06), (.68, .78, .49), curls)
    for i in range(-3, 4):
        m.ball((-.47 + .029*i*i, .212*i, 1.25 - .022*i*i),
               (.24, .226, .26 + .045*(i % 2)), curls if i % 2 else stone)
    m.wire([(-.73 + .032*i*i, .218*i, 1.07 + .012*i*i)
            for i in range(-3, 4)], .052, GOLD)


def notes(m):
    for y, z, color in ((-.89, -1.13, CORAL), (.93, -.73, GOLD)):
        m.box((0, y, z + .965), (.21, .215, 2.13), color)
        m.ball((-.04, y - .34, z), (.30, .51, .35), color)
        m.ball((-.302, y - .47, z + .108), (.04, .15, .057), IVORY)
    # Short adjacent facets give the joined eighth notes a rising beam.
    for i in range(16):
        m.box((0, -.83 + .122*i, .91 + .4*i/15), (.23, .126, .38), (.22, .76, .98))


def speech_heart(m):
    m.ball((0, 0, .22), (.4, 1.62, 1.08), IVORY)
    for i in range(9):
        m.ball((0, -.52 - .072*i, -.48 - .099*i),
               (.24 - .022*i, .46 - .047*i, .21 - .014*i), IVORY)
    for s in (-1, 1):
        m.ball((-.395, .30*s, .49), (.13, .385, .365), CORAL)
    for i in range(11):
        m.ball((-.397, 0, .35 - .069*i), (.12 - .007*i, .642 - .058*i, .094), CORAL)
    m.ball((-.52, -.37, .63), (.022, .092, .055), IVORY)


def place_setting(m):
    silver = (.78, .90, 1.)
    m.ball((.08, 0, 0), (.20, 1.10, 1.10), TEAL)
    m.ball((-.015, 0, 0), (.15, 1., 1.), GOLD)
    m.ball((-.055, 0, 0), (.14, .94, .94), IVORY)
    m.ball((-.113, 0, 0), (.10, .72, .72), (.56, .78, .85))
    m.ball((-.15, 0, 0), (.09, .65, .65), (.99, .98, .91))
    for y in (-1.39, 1.39):
        m.box((0, y, -.48), (.13, .17, .96), silver)
        m.ball((0, y, -.93), (.079, .095, .11), silver)
        m.box((0, y, -.10), (.15, .19, .10), GOLD)
    m.box((0, -1.39, .19), (.11, .14, .42), silver)
    m.box((0, -1.39, .414), (.12, .42, .18), silver)
    for i in range(4):
        m.box((0, -1.57 + .12*i, .74), (.083, .062, .56), silver)
    m.box((0, 1.36, .36), (.105, .28, .76), silver)
    m.ball((0, 1.36, .71), (.055, .14, .34), silver)


def coffee(m):
    espresso = (.21, .085, .041)
    # Tapered paper wall and contrasting wrap, following the same slope.
    for i in range(48):
        a = math.tau*i/48
        x, y = math.cos(a), math.sin(a)
        m.rod((.57*x, .57*y, -1.4), (.85*x, .85*y, 1.01), .059, IVORY)
        m.rod((.695*x, .695*y, -.65), (.825*x, .825*y, .46), .063, TEAL)
    m.ball((0, 0, -1.4), (.62, .62, .092), IVORY)
    m.ball((0, 0, 1.04), (1.01, 1.01, .16), espresso)
    m.ball((0, 0, 1.22), (.92, .92, .21), espresso)
    m.box((0, .52, 1.415), (.34, .29, .12), espresso)
    m.ball((-.82, 0, -.095), (.097, .418, .418), GOLD)
    m.ball((-.906, 0, -.095), (.058, .185, .286), espresso)
    m.wire([(-.96, .054, .134), (-.968, -.049, -.04),
            (-.968, .05, -.17), (-.96, -.045, -.32)], .024, GOLD)


def house_key(m):
    brass = (.78, .36, .058)
    # Local coordinates run along and across the diagonal shaft.
    def point(u, v, x=0):
        return (x, .8*u + .6*v, -.6*u + .8*v)

    for radius, color in ((.49, brass), (.60, GOLD), (.71, GOLD)):
        m.wire([point(-.95 + radius*math.cos(i*math.tau/32), radius*math.sin(i*math.tau/32))
                for i in range(33)], .075, color)
    for i in range(-2, 3):
        m.rod(point(-.35, .095*i), point(1.53, .095*i), .069, brass if i == -2 else GOLD)
    m.rod(point(-.11, .098, -.06), point(1.43, .098, -.06), .036, IVORY)
    for u, height in ((.01, .36), (.73, .51), (1.15, .42), (1.45, .57)):
        for offset in (-.051, .051):
            m.rod(point(u + offset, .36 if u == .01 else -.17),
                  point(u + offset, -height), .072, GOLD)


MIDDLE = {
    'Y07': bust,
    'Y09': notes,
    'Y10': speech_heart,
    'B11': place_setting,
    'Y12': coffee,
    'Y13': house_key,
}
