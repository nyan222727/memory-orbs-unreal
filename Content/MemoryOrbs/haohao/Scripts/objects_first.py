"""Story objects viewed from -X, with +Y to the right and +Z up."""
import math


INK = (.055, .075, .15)
BRASS = (1., .64, .16)
IVORY = (1., .94, .76)
MINT = (.15, .91, .84)


def microphone(m):
    steel = (.56, .78, .88)
    blue = (.10, .25, .42)
    m.ball((0, 0, -1.47), (.45, .76, .13), blue)
    m.ball((0, 0, -1.40), (.39, .65, .075), steel)
    m.box((0, 0, -1.03), (.20, .21, .76), blue)
    for z in (-1.31, -.75):
        m.box((0, 0, z), (.24, .27, .095), BRASS)

    # A fork with pivot screws suspends the capsule above the desk stand.
    m.wire([(0, -.79, .36), (0, -.79, -.25), (0, -.51, -.60),
            (0, .51, -.60), (0, .79, -.25), (0, .79, .36)], .077, steel)
    for side in (-1, 1):
        m.ball((0, side*.68, .36), (.16, .21, .16), blue)
        m.ball((-.14, side*.76, .36), (.065, .11, .11), BRASS)
        for r in (.50, .75):
            m.wire([(0, side*(.59+r*math.cos(t)), .73+r*math.sin(t))
                    for t in (-.69, -.35, 0, .35, .69)], .045, MINT)

    m.ball((0, 0, .58), (.43, .62, .96), steel)
    # Bend the dark grill slots around the ellipsoidal face.
    for z in (-.37, -.16, .05, .26, .47, .68):
        scale = math.sqrt(1-(z/.96)**2)
        m.wire([(-.44*scale*math.cos(i*.24), .62*scale*math.sin(i*.24), .58+z)
                for i in range(-4, 5)], .054, INK)
    m.wire([(-.47*math.cos(i*.21), 0, .58+.96*math.sin(i*.21))
            for i in range(-3, 6)], .066, BRASS)
    m.ball((-.32, 0, -.06), (.09, .15, .15), INK)
    m.ball((-.405, 0, -.06), (.05, .095, .095), (1., .075, .12))


def violin(m):
    maple = (.98, .43, .075)
    edge = (.52, .13, .045)
    ebony = (.105, .045, .075)
    # Wide lower bout, pinched waist, smaller upper bout.
    for z, width, height in ((-.94, .68, .61), (-.54, .39, .45), (-.15, .55, .45)):
        m.ball((.045, 0, z), (.19, width, height), edge)
        m.ball((-.075, 0, z), (.15, width-.045, height-.035), maple)
    m.box((0, 0, .72), (.17, .21, 1.16), edge)
    m.box((-.21, 0, .43), (.09, .23, 1.52), ebony)
    m.ball((0, 0, 1.40), (.135, .18, .23), maple)
    m.ball((-.13, 0, 1.43), (.055, .115, .12), edge)
    m.ball((-.18, 0, 1.43), (.035, .06, .06), BRASS)
    for i in range(4):
        y = (-1 if i % 2 else 1)*.22
        z = .93+i*.115
        m.rod((0, 0, z), (0, y, z), .032, BRASS)
        m.ball((0, y, z), (.064, .088, .064), ebony)

    for side in (-1, 1):
        m.wire([(-.226, side*y, z) for y, z in
                ((.23, -.32), (.31, -.31), (.30, -.43), (.245, -.65), (.24, -.77), (.32, -.74))], .034, ebony)
    m.ball((-.225, 0, -1.18), (.065, .15, .32), ebony)
    m.ball((-.175, -.34, -1.28), (.095, .24, .14), ebony)
    m.box((-.25, 0, -.58), (.115, .41, .085), IVORY)
    for i in (-3, -1, 1, 3):
        m.wire([(-.28, i*.021, 1.15), (-.325, i*.032, -.58), (-.30, i*.025, -1.05)], .012, IVORY)

    # A separate tipped bow, with a pale ribbon of horsehair.
    m.rod((0, .76, -1.39), (0, 1.22, 1.36), .043, edge)
    m.wire([(0, .76, -1.17), (0, .67, -1.15), (0, 1.11, 1.32), (0, 1.22, 1.36)], .027, IVORY)
    m.box((0, .74, -1.17), (.12, .20, .15), ebony)
    m.ball((-.07, .74, -1.17), (.024, .045, .045), IVORY)


def cat(m):
    ginger = (1., .52, .115)
    cinnamon = (.68, .205, .065)
    pink = (1., .44, .49)
    # Curl the striped tail up beside the seated haunches.
    for i, (y, z) in enumerate(((.36, -1.20), (.60, -1.27), (.85, -1.22),
                                (1.03, -1.06), (1.12, -.84), (1.09, -.62), (.98, -.45))):
        color = IVORY if i == 6 else (cinnamon if i % 2 else ginger)
        m.ball((.19, y, z), (.175, .18, .19), color)
    m.ball((.09, -.12, -.66), (.51, .62, .84), ginger)
    m.ball((-.33, -.12, -.61), (.18, .41, .57), IVORY)
    for s in (-1, 1):
        m.ball((.01, -.12+s*.49, -1.08), (.40, .32, .41), ginger)
        m.ball((-.40, -.12+s*.26, -1.02), (.20, .19, .43), ginger)
        m.ball((-.49, -.12+s*.26, -1.40), (.265, .235, .15), IVORY)
    m.ball((-.04, -.12, -.17), (.51, .57, .135), (.025, .62, .65))
    m.ball((-.56, -.12, -.30), (.11, .16, .16), BRASS)
    m.ball((-.665, -.12, -.35), (.025, .047, .047), INK)

    for s in (-1, 1):
        for i in range(6):
            y = -.12+s*(.51+.036*i)
            z = .94+.114*i
            w = .305-.048*i
            m.ball((0, y, z), (.8*w, w, .145), ginger)
            if i < 5:
                m.ball((-.73*w, y, z), (.052, .62*w, .10), pink)
    m.ball((0, -.12, .55), (.60, .87, .735), ginger)
    for i in (-1, 0, 1):
        m.ball((-.423, -.12+.19*i, 1.015), (.077, .065, .205-.04*abs(i)), cinnamon)
    for s in (-1, 1):
        y = -.12+s*.345
        m.ball((-.555, y, .56), (.078, .13, .16), INK)
        m.ball((-.627, y-.034, .615), (.025, .048, .05), IVORY)
        m.ball((-.495, -.12+s*.49, .335), (.045, .12, .059), pink)
        m.ball((-.56, -.12+s*.126, .31), (.102, .196, .15), IVORY)
        for dz in (-.09, .09):
            m.rod((-.54, -.12+s*.56, .285+dz*.4), (-.51, -.12+s*.98, .26+dz), .019, IVORY)
        m.wire([(-.67, -.12, .34), (-.67, -.12+s*.07, .27), (-.66, -.12+s*.14, .31)], .019, INK)
    m.ball((-.665, -.12, .395), (.05, .083, .055), (.57, .11, .18))


def shooting_star(m):
    # Three separate sweeps tuck behind the head of the comet.
    for strand, color in enumerate(((1., .23, .49), BRASS, MINT)):
        def point(t):
            return (.14, -1.60+.23*strand+(2.42-.23*strand)*t,
                    -.49-.315*strand+(1.65+.315*strand)*t-.74*t*t)
        for i in range(12):
            m.rod(point(i/12), point((i+1)/12), .025+.0045*i, color)

    center = (.80, .42)
    outline = []
    for i in range(10):
        angle = i*math.pi/5+.16
        r = .89 if i % 2 == 0 else .425
        outline.append((center[0]+r*math.sin(angle), center[1]+r*math.cos(angle)))
    # Fill each of the five points from its broad base to its tip.
    lemon = (1., .89, .22)
    m.ball((0, *center), (.19, .43, .43), lemon)
    for i in range(0, 10, 2):
        y, z = outline[i]
        for j in range(9):
            t = j/9
            endpoints = [(-.105*(1-t), a+(y-a)*t, b+(z-b)*t)
                         for a, b in (outline[i-1], outline[i+1])]
            m.rod(*endpoints, .048, lemon)
    m.wire([(-.06, y, z) for y, z in outline+[outline[0]]], .056, (1., .49, .06))
    for y, z, size in ((-1.16, .43, .16), (-.50, .78, .105), (.18, -.78, .125)):
        m.rod((0, y-size*.67, z), (0, y+size*.67, z), .032, IVORY)
        m.rod((0, y, z-size), (0, y, z+size), .032, IVORY)


def mechanical_tower(m):
    blue = (.085, .245, .39)
    copper = (.90, .32, .095)
    m.box((0, 0, -1.48), (.78, 1.54, .18), blue)
    m.box((0, 0, -1.33), (.68, 1.35, .12), BRASS)
    m.box((0, 0, -.225), (.51, 1.10, 2.11), INK)
    for side in (-1, 1):
        m.box((0, side*.53, -.22), (.63, .13, 2.12), blue)
        m.box((-.33, side*.53, -.22), (.055, .052, 2.06), BRASS)
        m.wire([(.13, side*.53, -1.18), (.13, side*.79, -.99),
                (.13, side*.79, -.32), (.13, side*.53, -.17)], .068, copper)
    for z in (-.23, .85):
        m.box((0, 0, z), (.72, 1.40, .11), BRASS)

    # Exposed cogs on the lower storey.
    for y, z, r, color in ((-.18, -.88, .31, BRASS), (.235, -.565, .20, copper)):
        m.ball((-.32, y, z), (.07, r, r), color)
        m.ball((-.39, y, z), (.036, r*.64, r*.64), blue)
        m.ball((-.435, y, z), (.05, r*.28, r*.28), color)
        for i in range(8):
            angle = i*math.pi/4
            m.box((-.32, y+r*math.cos(angle), z+r*math.sin(angle)), (.115, .11, .11), color)

    m.ball((-.32, 0, .315), (.15, .536, .536), copper)
    m.ball((-.407, 0, .315), (.112, .465, .465), IVORY)
    for i in range(12):
        a = i*math.pi/6
        m.rod((-.51, .343*math.cos(a), .315+.343*math.sin(a)),
              (-.51, .397*math.cos(a), .315+.397*math.sin(a)), .025, blue)
    m.wire([(-.55, -.205, .46), (-.55, 0, .315), (-.55, .24, .535)], .042, INK)
    m.ball((-.58, 0, .315), (.042, .069, .069), copper)
    for i in range(4):
        m.box((0, 0, .975+.12*i), (.74-.125*i, 1.31-.29*i, .13), blue if i % 2 else copper)
    m.rod((0, 0, 1.37), (0, 0, 1.61), .045, BRASS)
    m.ball((0, 0, 1.61), (.10, .10, .10), BRASS)


def wig(m):
    rose = (1., .17, .51)
    grape = (.46, .18, .88)
    peach = (1., .57, .34)
    teal = (.055, .53, .59)
    # A faceless milliner's dummy on a spindle with a fitted velvet bodice.
    m.ball((0, 0, -1.54), (.32, .53, .09), BRASS)
    m.rod((0, 0, -1.46), (0, 0, -1.07), .075, BRASS)
    m.ball((0, 0, -1.07), (.245, .435, .085), INK)
    m.ball((0, 0, -.85), (.27, .41, .35), teal)
    m.ball((0, 0, -.56), (.34, .655, .32), teal)
    m.ball((0, 0, -.365), (.275, .69, .195), IVORY)
    m.box((0, 0, -.08), (.29, .32, .46), IVORY)
    m.ball((0, 0, -.165), (.215, .255, .078), INK)
    m.ball((-.24, 0, -.235), (.055, .085, .095), BRASS)
    for s in (-1, 1):
        m.wire([(-.265, .46*s, -.48), (-.35, .23*s, -.63),
                (-.28, .18*s, -.84), (-.19, .235*s, -1.07)], .025, BRASS)

    m.ball((0, 0, .60), (.455, .52, .66), IVORY)
    m.ball((.18, 0, .84), (.52, .755, .735), grape)
    # Long outer locks curl out and then under, framing the ivory face.
    for s, outer, inner in ((-1, rose, peach), (1, MINT, grape)):
        m.ball((.01, .625*s, .68), (.38, .26, .67), outer)
        m.ball((-.215, .527*s, .60), (.19, .148, .515), inner)
        m.ball((0, .735*s, .15), (.30, .26, .30), outer)
        m.ball((-.21, .805*s, .10), (.15, .21, .17), inner)
        m.ball((-.28, .934*s, .185), (.08, .11, .14), outer)
    for y, z, color in ((-.49, 1.07, peach), (-.265, 1.20, rose),
                        (0, 1.25, rose), (.25, 1.17, grape), (.46, 1.05, MINT)):
        m.ball((-.32, y, z), (.245, .229, .34), color)
    # Swept fringe and a small golden flower clip.
    for i, color in enumerate((rose, rose, grape, grape)):
        m.ball((-.49, -.30+i*.153, .94+i*.073), (.105, .18, .15), color)
    for i in range(5):
        a = i*2*math.pi/5
        m.ball((-.54, .48+.115*math.sin(a), .91+.115*math.cos(a)), (.05, .082, .082), BRASS)
    m.ball((-.59, .48, .91), (.045, .076, .076), IVORY)


FIRST = {
    'Y01': microphone,
    'P02': violin,
    'B03': cat,
    'Y04': shooting_star,
    'Y05': mechanical_tower,
    'Y06': wig,
}
