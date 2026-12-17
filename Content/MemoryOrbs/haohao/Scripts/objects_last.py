import math


INK = (.055, .065, .14)
IVORY = (1., .96, .79)
GOLD = (1., .65, .09)
CORAL = (.97, .18, .12)
AQUA = (.26, .91, 1.)


def vintage_camera(m):
    chrome = (.82, .89, .92)
    leather = (.06, .42, .41)
    m.box((.13, 0, -.19), (.78, 3.14, 1.49), leather)
    m.box((.13, 0, -.96), (.8, 3.14, .15), chrome)
    m.box((.13, 0, .61), (.8, 3.14, .35), chrome)
    m.box((.13, 0, .96), (.72, 1.02, .42), INK)
    m.box((-.25, 0, .96), (.07, .68, .24), IVORY)
    m.box((-.3, 0, .96), (.05, .5, .15), (.16, .39, .55))
    m.ball((.1, -.99, .81), (.24, .24, .14), CORAL)
    m.box((-.29, 1.07, .6), (.07, .55, .22), INK)
    m.box((-.34, 1.07, .6), (.05, .41, .12), IVORY)
    m.ball((-.28, -1.18, .11), (.06, .12, .12), GOLD)

    # Stepped focusing barrel, glass and reflected light.
    for x, depth, radius, color in [
        (-.34, .27, .81, INK), (-.53, .19, .73, chrome),
        (-.65, .16, .62, INK), (-.76, .12, .47, (.09, .52, .73)),
        (-.82, .12, .38, (.04, .12, .27)),
    ]:
        m.ball((x, 0, -.13), (depth, radius, radius), color)
    m.ball((-.93, -.15, .04), (.04, .12, .09), IVORY)
    m.ball((-.93, .17, -.29), (.03, .06, .06), AQUA)


def paper_lamp(m):
    lacquer = (.35, .075, .045)
    m.wire([(0, .46*math.cos(i*math.pi/12), 1.13+.55*math.sin(i*math.pi/12))
            for i in range(13)], .045, lacquer)
    m.ball((0, 0, .13), (1.02, 1.2, 1.1), (1., .42, .07))
    m.ball((-.18, 0, .13), (.9, 1.13, .95), (1., .76, .21))
    m.ball((-.48, 0, .13), (.65, .88, .75), (1., .96, .62))
    # Hoops follow the bulging shade; the centre shows the brightest paper.
    for z in (-.84, -.56, -.28, 0, .28, .56, .84):
        r = math.sqrt(1-(z/1.1)**2)
        m.wire([(1.15*r*math.cos(i*math.tau/24), 1.21*r*math.sin(i*math.tau/24), .13+z)
                for i in range(25)], .023, (.86, .32, .055))
    for z in (-.91, 1.17):
        m.ball((0, 0, z), (.55, .61, .15), lacquer)
    m.ball((0, 0, -1.13), (.13, .13, .14), GOLD)
    for side in (-1, 0, 1):
        m.rod((0, side*.04, -1.25), (0, side*.14, -1.64), .062, CORAL)


def hourglass(m):
    brass = (.78, .36, .08)
    for sign in (-1, 1):
        m.ball((0, 0, sign*1.47), (.76, 1.12, .17), brass)
        m.ball((0, 0, sign*1.35), (.68, .98, .09), GOLD)
        m.rod((0, sign*.94, -1.38), (0, sign*.94, 1.38), .073, brass)
        for end in (-1, 1):
            m.ball((0, sign*.94, end*1.2), (.12, .12, .14), GOLD)
        # Clear glass: draw the silhouette and leave the chambers open.
        profile = [(.09, 0), (.13, .17), (.53, .61), (.68, .82),
                   (.72, 1.), (.65, 1.19), (.48, 1.31)]
        for side in (-1, 1):
            m.wire([(0, side*r, sign*z) for r, z in profile], .044, AQUA)
        m.wire([(-.3, -.49, sign*.79), (-.32, -.55, sign*.95),
                (-.3, -.52, sign*1.07)], .032, IVORY)

    # A level reservoir drains into a conical pile.
    for i in range(9):
        r = .08+.061*i
        m.ball((0, 0, .1+.079*i), (r, r, .078), GOLD)
        m.ball((0, 0, -.77-.057*i), (r, r, .073), GOLD)
    m.rod((0, 0, .11), (0, 0, -.77), .039, IVORY)


def bouncing_ball(m):
    # Successive bounces get taller and brighter on the way to the ball.
    for left, right, height, radius, color in [
        (-1.62, -.86, .72, .038, (.17, .52, .88)),
        (-.86, .09, 1.39, .055, AQUA),
    ]:
        m.wire([(.07, left+(right-left)*i/16, -.91+height*i*(16-i)/64)
                for i in range(17)], radius, color)
    m.wire([(.07, .09+.7*i/12, -.91+1.63*(1-(1-i/12)**2))
            for i in range(13)], .069, GOLD)
    for y in (-.86, .09):
        m.ball((0, y, -1.), (.19, .22, .065), CORAL)
        for side in (-1, 1):
            m.rod((0, y+side*.15, -1.15), (0, y+side*.31, -1.33), .041, GOLD)

    m.ball((0, .79, .72), (.77,)*3, CORAL)
    # Two circular seams tilted around the depth axis.
    for offset, color in ((-.13, GOLD), (.08, IVORY)):
        r = math.sqrt(.78**2-offset**2)
        m.wire([(r*math.cos(a), .79+.8*r*math.sin(a)-.6*offset,
                 .72+.6*r*math.sin(a)+.8*offset)
                for a in (i*math.tau/24 for i in range(25))], .065, color)
    m.ball((-.63, .5, 1.07), (.055, .15, .1), IVORY)


def theatrical_mask(m):
    plum = (.34, .1, .53)
    # Side-by-side flutes lift the temples and taper to a low chin.
    for side, color in ((-1, IVORY), (1, plum)):
        for i in range(12):
            t = (i+.5)/12
            r = math.sqrt(1-t*t)
            m.ball((0, side*1.29*t, .37*t*t), (.39*r, .11, 1.55*r), color)

    for side in (-1, 1):
        m.ball((-.35, side*.56, .26), (.07, .46, .27), GOLD)
        m.ball((-.365, side*.56, .26), (.095, .39, .205), INK)
        m.wire([(-.37, side*.19, .6), (-.38, side*.5, .85),
                (-.29, side*.79, .86), (-.23, side*1.03, .72)], .064, GOLD)
    m.ball((-.42, 0, -.1), (.15, .125, .28), GOLD)
    m.ball((-.36, -.7, -.14), (.06, .094, .16), AQUA)
    m.ball((-.35, .7, -.17), (.055, .14, .13), CORAL)
    # A crescent grin with raised corners and a bright lower lip.
    for i in range(-10, 11):
        t = i/10
        m.ball((-.36, .69*t, -.77+.34*t*t), (.065, .063, .18-.14*t*t), INK)
    m.wire([(-.41, .69*i/10, -.97+.49*(i/10)**2) for i in range(-10, 11)], .042, CORAL)


def open_folder(m):
    blue = (.055, .31, .66)
    m.box((.36, -.11, -.15), (.09, 2.82, 1.94), blue)
    m.box((.36, -.98, .94), (.09, 1.08, .31), blue)
    m.box((.16, .26, .39), (.06, 1.88, 1.84), (.56, .86, .98))
    m.box((.01, -.09, .35), (.065, 2.11, 1.63), IVORY)
    m.box((-.04, -.74, .88), (.04, .45, .22), CORAL)
    for y, z, width in ((.19, .9, .96), (-.07, .59, 1.75), (-.27, .36, 1.35)):
        m.box((-.04, y, z), (.04, width, .075), blue)

    # The pocket opens toward the camera and leans to the right.
    m.box((.11, -.11, -1.09), (.51, 2.82, .1), blue)
    for i in range(15):
        m.box((-.14-.033*i, -.11+.029*i, -1.04+.084*i), (.082, 2.82, .09),
              IVORY if i == 14 else GOLD)
    m.box((-.56, -.63, -.29), (.07, .93, .35), blue)
    m.box((-.61, -.63, -.29), (.04, .67, .105), IVORY)


LAST = {
    'Y14': vintage_camera,
    'Y15': paper_lamp,
    'B17': hourglass,
    'Y18': bouncing_ball,
    'P19': theatrical_mask,
    'B20': open_folder,
}
