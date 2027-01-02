"""Passe em movimento e ocupação de espaço, apenas no laboratório Webots."""
import math
from itertools import permutations

from treinamento import taticas as tactics
from treinamento.planejador_tatico import Decision, distance_to_segment
from .fisica import DRAG, clamp

TRIANGLE = ("triangulo", "triangulo_rl")
FAST = ("ritmo", "ritmo_rl", *TRIANGLE)
POLICIES = ("apoio", "aprendido", *FAST)


def launch(distance):
    # v² = vf² + 2ad. Limitar também a duração da janela de interceptação.
    return max(math.sqrt(1.65**2 + 2*DRAG*distance), distance/1.25 + DRAG*1.25/2)


def clear_lane(world, target, speed):
    """Amostra o segmento no tempo do voo. O defensor pode acelerar após reagir."""
    start = world.ball
    length = math.dist(start,target)
    for j in range(1,11):
        f = j/10
        t = tactics.arrival(f*length, speed)
        point = tuple(a+f*(b-a) for a,b in zip(start,target))
        # Travessia de até 0,46 m entre amostras também verificada pelo teste de segmento.
        for r in world.opponents:
            coast = min(.14,t)
            dt = t-coast
            reach = .16 + min(3*dt**2,1.65*dt)
            if math.dist(tactics._project(r,coast), point) < reach:
                return False
    return True


def candidate(world, mate, target, fast=False, cutback=False):
    start = world.ball
    length = math.dist(start, target)
    speed = math.sqrt(3.8**2 + 2*DRAG*length) if fast else launch(length)
    if not .48 <= length <= 4.6 or not tactics._legal(target) or speed > 4.5:
        return None
    flight = tactics.arrival(length, speed)
    # Reservar tempo para frear antes do contato, a 6 m/s².
    stop = math.hypot(*mate.velocity)/6
    rest = tuple(x + v*stop/2 for x,v in zip(mate.position, mate.velocity))
    t = max(0., flight - stop)
    accel = min(t/2, 1.65/6)
    if math.dist(rest, target) > 6*accel*(t-accel) + .065:
        return None
    progress = (target[0]-start[0])*world.attack
    if progress < (-1.65 if cutback else -.65) or (target[0]*world.attack < -1.35 and abs(target[1]) < 1.1):
        return None
    obstacles = world.opponents + tuple(r for r in world.teammates if r != mate)
    gap = min((distance_to_segment(tactics._predicted_blocker(r, start, target, speed),
                                   start, target) for r in obstacles), default=3.)
    if gap < .19 or any(math.dist(tactics._project(r, flight), target) < .38
                        for r in world.opponents):
        return None
    if fast and not clear_lane(world,target,speed):
        return None
    shot = tactics.shot(target, obstacles, world.attack)
    quality = (.26*progress + .37*min(gap, .7) - .1*length - .1*abs(target[1])
               + (.45 if shot and world.attack*target[0] > 1.8 else 0))
    return Decision("pass", target, mate.robot_id, quality,
                    (("speed", speed), ("flight_s", flight), ("gap", gap)))


def attack(world, carried, hint, window, aim, previous=None, counter=False):
    x,y = world.ball
    s = world.attack
    if window and s*x > 1.8 and abs(y) < 1.45:
        return aim(world, window)
    options = []
    for mate in world.teammates:
        if mate.goalkeeper:
            continue
        # Posição de parada e corrida curta à frente, inclusive na devolução.
        t = math.hypot(*mate.velocity)/12
        a,b = (p + t*v for p,v in zip(mate.position, mate.velocity))
        for target in ((a,b), (a+s*(.52 if counter else .28), b*.93)):
            option = candidate(world, mate, target)
            if option:
                bonus = .22 if mate.robot_id == previous and s*(target[0]-x) > .25 else 0.
                options.append((option.utility + bonus, option))
    if options:
        score, best = max(options, key=lambda pair: pair[0])
        if score > (.13 if hint == "pass" or counter else .24) or (carried > .48 and score > -.18):
            return best
    if window and (carried > .48 or s*x > (0. if hint == "shoot" else .85)):
        return aim(world, window)
    return Decision("advance", (clamp(x+.48*s,-3.32,3.32), y*.82), None, .1, ())


def shape(world, plan, counter=False, previous=None, triangle=False):
    """Apoio curto, ruptura, cobertura central e balanço pelo lado da bola."""
    x,y = world.ball
    s = world.attack
    side = math.copysign(1.,y)
    mates = [r for r in world.teammates if not r.goalkeeper]
    if len(mates) != 4:
        return {}
    line = min(3.2, s*x + (2.65 if counter else 1.9))
    near = min(3.,s*x+.95)
    cover = clamp(s*x-1.25,-2.95,-.45)
    points = [(near*s, clamp(y-1.18*side,-2.,2.)), (line*s,side*.6),
              (cover*s,side*.92), (-2.2*s,-side*.52)]
    if triangle and s*x > .35:
        # Fixar o terceiro vértice na entrada da área, fora do cone do chute.
        points[:2] = [(3.18*s,side*.57), (2.85*s,-side*.95)]
    # Desmarcação lateral em torno dos dois vértices de ataque.
    for i,(a,b) in enumerate(points[:2]):
        def space(p):
            return min((math.dist(p,r.position) for r in world.opponents),default=3.) - .32*abs(p[1]-b)
        points[i] = max(((a,b+d) for d in (0.,.42,-.42)),key=space)
    result = {}
    if plan and plan.receiver_id is not None:
        result[plan.receiver_id] = plan.target
        mates = [r for r in mates if r.robot_id != plan.receiver_id]
        points.remove(min(points[:2], key=lambda p: math.dist(p,plan.target)))
    def cost(order):
        return sum(math.dist(r.position,p) - (1. if i==0 and r.robot_id==previous else 0.)
                   for i,(r,p) in enumerate(zip(order,points)))
    order = min(permutations(mates),key=cost)
    result.update((r.robot_id,p) for r,p in zip(order,points))
    return result


def quick(world, carried, hint, window, aim, previous=None, counter=False, triangle=False):
    """Buscar a finalização curta. Só arriscar o passe com margem para a defesa."""
    x,y = world.ball
    s = world.attack
    if triangle and window and 1.5 < s*x < 2.65 and abs(y) < 1.55 and carried < .38:
        goalward = (x+s*.44, y*.74)
        if all(distance_to_segment(o.position,world.ball,goalward) > .32 for o in world.opponents):
            return Decision("advance", goalward,None,.5,())
    if window and s*x > 1.75 and abs(y) < 1.45:
        return aim(world, window)
    options = []
    for r in world.teammates:
        if r.goalkeeper:
            continue
        stop = math.hypot(*r.velocity)/12
        a,b = (p+stop*v for p,v in zip(r.position,r.velocity))
        # Com bola rápida, apontar para o ponto de frenagem.
        best = candidate(world, r, (a,b), fast=True)
        if triangle and s*x > .4 and abs(y) > 1.32 and s*a > 2.35 and abs(b) < 1.3:
            # Incluir a devolução para trás quando o cobrador já passou da linha da área.
            cross = candidate(world,r,(a,b),fast=True,cutback=True)
            if cross:
                options.append((cross.utility + 1.4,cross))
        if not best or (s*a < -.75 and s*x < -1.5):
            continue
        score = best.utility + (.25 if previous==r.robot_id and s*(a-x) > .1 else 0.)
        if s*a > 2.55 and abs(b) < 1.3:
            score += .55
        options.append((score,best))
    if options:
        score, best = max(options,key=lambda p:p[0])
        if score > (.38 if hint == "pass" or counter else .62) or (carried > .44 and score > -.08):
            return best
    if window and (carried > .44 or s*x > (0. if hint == "shoot" else .8)):
        return aim(world,window)
    fallback = tactics.choose(world,hint)
    if fallback.action == "shoot":
        return aim(world,window) if window else fallback
    if fallback.action == "advance" and abs(y) < 1.9:
        return fallback
    return Decision("advance", (clamp(x+.5*s,-3.28,3.28), y*.75), None, .1, ())
