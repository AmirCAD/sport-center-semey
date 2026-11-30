"""Предварительный расчёт узлов: EN 1993-1-8 (болты, сварка, эквивалентный Т-образный фланец),
EN 1992-4 (анкеры, упрощённо), EN 1992-1-1 (анкеровка и нахлёст арматуры).
Усилия берутся из calc.py. Единицы: кН, мм, МПа, кНм.
"""
import math

import calc

PI = math.pi
GM0, GM2, GMC = 1.0, 1.25, 1.5
FU = 490.0                      # S355, MPa
FVW = FU / (math.sqrt(3) * 0.9 * GM2)   # fillet weld design shear strength, MPa
STRESS_AREA = {12: 84.3, 16: 157.0, 20: 245.0, 24: 353.0}
FUB = {"4.6": 400.0, "8.8": 800.0}


def bolt(d, grade):
    """(tension, shear) resistance of one bolt, threads in the shear plane, kN."""
    As, fub = STRESS_AREA[d], FUB[grade]
    return 0.9 * fub * As / GM2 / 1000, 0.6 * fub * As / GM2 / 1000


def anchor_shear(d, grade="4.6", fyb=240.0):
    return (0.44 - 0.0003 * fyb) * FUB[grade] * STRESS_AREA[d] / GM2 / 1000


def weld(a, length):
    """Fillet weld, simplified method (direction of force ignored), kN."""
    return a * length * FVW / 1000


def bearing(d, d0, t, e1, e2, p1=None):
    """Bearing resistance of one bolt in a plate of grade S355, kN."""
    alpha = min(e1 / (3 * d0), 1.0)
    if p1:
        alpha = min(alpha, p1 / (3 * d0) - 0.25)
    k1 = min(2.8 * e2 / d0 - 1.7, 2.5)
    return k1 * alpha * FU * d * t / GM2 / 1000


def tstub(l1, l2, t, fy, m, n, sum_ft):
    """EN 1993-1-8 table 6.2, prying forces present. Returns (resistance kN, mode, modes)."""
    mpl1 = 0.25 * l1 * t**2 * fy / GM0 / 1e6
    mpl2 = 0.25 * l2 * t**2 * fy / GM0 / 1e6
    modes = (4 * mpl1 / (m / 1000), (2 * mpl2 + n / 1000 * sum_ft) / ((m + n) / 1000), sum_ft)
    r = min(modes)
    return r, modes.index(r) + 1, modes


def leff_single(m, e, e1=None):
    """Individual bolt row beside a web (column flange or end plate), unstiffened formulas."""
    if e1 is None:
        cp, nc = 2 * PI * m, 4 * m + 1.25 * e
    else:   # row near a free end
        cp = min(2 * PI * m, PI * m + 2 * e1)
        nc = min(4 * m + 1.25 * e, 2 * m + 0.625 * e + e1)
    return min(cp, nc), nc


def leff_group(m, e, z):
    """Group of consecutive rows at positions z, no free end."""
    cp = nc = 0.0
    for k, zk in enumerate(z):
        if k in (0, len(z) - 1):
            p = abs(z[1] - z[0]) if k == 0 else abs(z[-1] - z[-2])
            cp += PI * m + p
            nc += 2 * m + 0.625 * e + 0.5 * p
        else:
            p = abs(z[k + 1] - z[k - 1]) / 2
            cp += 2 * p
            nc += p
    return min(cp, nc), nc


def leff_extension(mx, ex, e, w, bp):
    """End-plate extension outside the tension flange (table 6.6)."""
    cp = min(2 * PI * mx, PI * mx + w, PI * mx + 2 * e)
    nc = min(4 * mx + 1.25 * ex, e + 2 * mx + 0.625 * ex, 0.5 * bp, 0.5 * w + 2 * mx + 0.625 * ex)
    return min(cp, nc), nc


class Plate:
    """One connected part (column flange or end plate) with its T-stub geometry."""

    def __init__(self, t, fy, w, web, root, width):
        self.t, self.fy, self.w = t, fy, w
        self.m = (w - web) / 2 - 0.8 * root
        self.e = (width - w) / 2
        self.width = width


def web_tension(leff, tw, fy, avc=None):
    omega = 1.0 if avc is None else 1 / math.sqrt(1 + 1.3 * (leff * tw / avc)**2)
    return omega * leff * tw * fy / GM0 / 1000


def tension_rows(z, plate, ft, bolt_d_e, column=None, ext=None, beam_web=None, e_min=None):
    """Resistance of each tension bolt row, rows listed from the one farthest from compression.

    z       row positions, mm
    plate   end plate (Plate)
    column  dict(part=Plate, tw, fy, avc, e1) for a column side, or None
    ext     dict(mx, ex) when z[0] is outside the tension flange (separate from the other rows)
    """
    forces, log = [], []
    first_inner = 1 if ext else 0
    for i, zi in enumerate(z):
        options = {}
        sum_ft = 2 * ft
        if column:
            c = column["part"]
            n = min(c.e, plate.e, 1.25 * c.m)
            l1, l2 = leff_single(c.m, c.e, column["e1"] if i == 0 else None)
            options["полка колонны"] = tstub(l1, l2, c.t, c.fy, c.m, n, sum_ft)[0]
            options["стенка колонны на растяжение"] = web_tension(l1, column["tw"], column["fy"], column["avc"])
        if ext and i == 0:
            n = min(ext["ex"], 1.25 * ext["mx"])
            l1, l2 = leff_extension(ext["mx"], ext["ex"], plate.e, plate.w, plate.width)
            options["торцевой лист"] = tstub(l1, l2, plate.t, plate.fy, ext["mx"], n, sum_ft)[0]
        else:
            n = min(plate.e, column["part"].e if column else plate.e, 1.25 * plate.m)
            l1, l2 = leff_single(plate.m, plate.e)
            options["торцевой лист"] = tstub(l1, l2, plate.t, plate.fy, plate.m, n, sum_ft)[0]
            options["стенка балки на растяжение"] = web_tension(l1, beam_web[0], beam_web[1])
        # groups ending at this row; groups never cross the stiffener / beam flange after row 0
        for start in range(first_inner, i):
            rows = z[start:i + 1]
            used = sum(forces[start:i])
            sum_g = 2 * ft * len(rows)
            if column:
                c = column["part"]
                n = min(c.e, plate.e, 1.25 * c.m)
                g1, g2 = leff_group(c.m, c.e, rows)
                tag = f" (группа {start + 1}–{i + 1})"
                options["полка колонны" + tag] = tstub(g1, g2, c.t, c.fy, c.m, n, sum_g)[0] - used
                options["стенка колонны" + tag] = web_tension(g1, column["tw"], column["fy"], column["avc"]) - used
            n = min(plate.e, column["part"].e if column else plate.e, 1.25 * plate.m)
            g1, g2 = leff_group(plate.m, plate.e, rows)
            tag = f" (группа {start + 1}–{i + 1})"
            options["торцевой лист" + tag] = tstub(g1, g2, plate.t, plate.fy, plate.m, n, sum_g)[0] - used
            options["стенка балки" + tag] = web_tension(g1, beam_web[0], beam_web[1]) - used
        gov = min(options, key=options.get)
        forces.append(max(options[gov], 0.0))
        log.append(gov)
    return forces, log


def plastic_limit(forces, h, ft):
    """EN 1993-1-8 6.2.7.2(9): triangular limit below a row stronger than 1.9 Ft,Rd."""
    out = list(forces)
    for x in range(len(out)):
        if out[x] > 1.9 * ft:
            for r in range(x + 1, len(out)):
                out[r] = min(out[r], out[x] * h[r] / h[x])
    return out


def cap_total(forces, cap):
    """Reduce rows nearest the compression centre until the total fits the cap."""
    out, excess = list(forces), sum(forces) - cap
    for i in range(len(out) - 1, -1, -1):
        if excess <= 0:
            break
        cut = min(out[i], excess)
        out[i] -= cut
        excess -= cut
    return out


def moment(forces, h):
    return sum(f * x for f, x in zip(forces, h)) / 1000


# ---------------------------------------------------------------- design forces from the frame
def frame_forces(R):
    """Envelope of connection forces, with fixed bases and with the floor tie allowed to stretch."""
    d = R["frame"]
    col, raf = d["col"], d["raf"]
    half = math.hypot(calc.SPAN / 2, calc.RISE)
    tie_As = 4 * PI * 20**2 / 4
    tie_k = 200e6 * tie_As * 1e-6 / calc.SPAN
    runs = [(d["f"], d["parts"], d["results"])]
    f2, p2, res2, defl2 = calc.analyse(col, raf, tie_k=tie_k)
    runs.append((f2, p2, res2))
    face = col.h / 2000
    env = dict(eaves=0.0, eaves_rev=0.0, apex=0.0, apex_rev=0.0, toe=0.0, N_raf=0.0, V_apex=0.0, spread=0.0)
    for f, parts, results in runs:
        for combo, r in results.items():
            for tag in ("rl", "rr"):
                st = calc.stations(f, parts, r["forces"], tag)
                if tag == "rr":
                    st = sorted((half - s, n, v, m) for s, n, v, m in st)
                at = lambda s, k: calc.interp(st, s, k)
                M = at(face, 3) * calc.HOG_SIGN          # hogging positive
                env["eaves"] = max(env["eaves"], M)
                env["eaves_rev"] = max(env["eaves_rev"], -M)
                env["toe"] = max(env["toe"], abs(at(calc.HAUNCH, 3)))
                A = at(half, 3) * calc.HOG_SIGN
                env["apex"] = max(env["apex"], -A)       # sagging
                env["apex_rev"] = max(env["apex_rev"], A)
                env["N_raf"] = max(env["N_raf"], at(half, 1))
                env["V_apex"] = max(env["V_apex"], abs(at(half, 2)))
            right = parts["cr"][1][-1]
            env["spread"] = max(env["spread"], abs(r["u"][3 * right]) * 1000)
    base = R["react"]
    env["H"] = max(h for v in base.values() for _, h in v)
    env["N"] = R["Nmax"]
    env["uplift"] = -R["Nmin"]
    wall_self = 1.35 * (calc.WALL_G * calc.SPACING * (calc.H_EAVES + 0.65) + col.mass * 0.00981 * calc.H_EAVES)
    env["V_eaves"] = R["Nmax"] - wall_self + env["H"] * math.sin(calc.SLOPE)
    env["tie"] = dict(As=tie_As, k=tie_k, ridge=max(v[0] for v in defl2.values()))
    return env


# ---------------------------------------------------------------- eaves and apex
def eaves(R, F):
    col, raf = R["frame"]["col"], R["frame"]["raf"]
    depth = 1190.0                       # rafter + haunch measured down the end plate
    w, tp, bp = 110.0, 25.0, 260.0
    ft, fv = bolt(24, "8.8")
    fyc = col.fy / 1000                  # MPa
    plate = Plate(tp, 345.0, w, raf.tw, math.sqrt(2) * 8, bp)
    part = Plate(col.tf, fyc, w, col.tw, 16.5, col.b)
    A = col.A * 1e6
    avc = max(A - 2 * col.b * col.tf + (col.tw + 2 * 16.5) * col.tf, (col.h - 2 * col.tf) * col.tw)
    column = dict(part=part, tw=col.tw, fy=fyc, avc=avc, e1=100.0)
    z = [-50.0, 70.0, 160.0, 250.0, 340.0]
    zc = depth - raf.tf / 2
    h = [zc - x for x in z]
    ext = dict(mx=50 - 0.8 * math.sqrt(2) * 10, ex=60.0)
    basic, governs = tension_rows(z, plate, ft, 24, column=column, ext=ext, beam_web=(raf.tw, 345.0))
    forces = plastic_limit(basic, h, ft)

    # compression side
    twc, dwc = col.tw, col.h - 2 * (col.tf + 16.5)
    beff = raf.tf + 2 * math.sqrt(2) * 8 + 5 * (col.tf + 16.5) + 2 * tp
    omega = 1 / math.sqrt(1 + 1.3 * (beff * twc / avc)**2)
    lam = 0.932 * math.sqrt(beff * dwc * fyc / (210000 * twc**2))
    rho = 1.0 if lam <= 0.72 else (lam - 0.2) / lam**2
    web_plain = omega * rho * beff * twc * fyc / 1000
    bs, ts = 120.0, 15.0
    eps = math.sqrt(235 / fyc)
    A_st = 2 * bs * ts + (30 * eps * twc + ts) * twc
    stiffened = A_st * fyc / 1000
    haunch_flange = raf.b * raf.tf * 345 / 0.8 / 1000 * math.cos(math.atan(585 / 3000))
    V_wp = 0.9 * fyc * avc / (math.sqrt(3) * GM0) / 1000
    N = F["H"]
    cap = min(V_wp, stiffened - N, haunch_flange - N)
    forces = cap_total(forces, cap)
    M_Rd = moment(forces, h)
    total = sum(forces)
    z_eq = M_Rd * 1000 / total
    demand = F["eaves"] * 1000 / z_eq

    # reversal: two rows above the haunch flange in tension, compression at the top flange
    z_rev = [1090.0, 1000.0]
    h_rev = [x - raf.tf / 2 for x in z_rev]
    low = dict(column, e1=None)
    low_forces, _ = tension_rows(z_rev, plate, ft, 24, column=low, beam_web=(raf.tw, 345.0))
    M_rev = moment(plastic_limit(low_forces, h_rev, ft), h_rev)

    shear = 4 * fv
    flange_weld = weld(10, 2 * raf.b - raf.tw - 2 * 24)
    flange_force = forces[0] + forces[1]
    web_weld = 2 * 8 * FVW * 1.22 / 1000     # transverse load, directional method, kN/mm
    web_need = raf.tw * 345 / 1000

    # haunch toe: component of the inclined flange force that loads the rafter web
    sigma = F["toe"] * 1e6 / (raf.Wel * 1e9)
    toe = min(sigma, 345) * raf.b * raf.tf / 1000 * math.sin(math.atan(585 / 3000))
    toe_web = raf.tw * (raf.tf + 5 * (raf.tf + 24)) * 345 / 1000
    return dict(depth=depth, z=z, h=h, w=w, tp=tp, bp=bp, ft=ft, fv=fv, basic=basic, governs=governs,
                forces=forces, total=total, M_Rd=M_Rd, M_Ed=F["eaves"], use=F["eaves"] / M_Rd,
                V_wp=V_wp, V_wp_use=demand / V_wp, web_plain=web_plain, comp=demand + N,
                stiffened=stiffened, haunch_flange=haunch_flange,
                stiff_use=(demand + N) / stiffened, flange_use=(demand + N) / haunch_flange,
                z_rev=z_rev, M_rev_Rd=M_rev, M_rev=F["eaves_rev"], rev_use=F["eaves_rev"] / M_rev,
                shear=shear, V=F["V_eaves"], shear_use=F["V_eaves"] / shear,
                flange_weld=flange_weld, flange_force=flange_force, weld_use=flange_force / flange_weld,
                web_weld=web_weld, web_need=web_need, stiffener=(bs, ts),
                toe=toe, toe_web=toe_web, toe_use=toe / toe_web)


def apex(R, F):
    raf = R["frame"]["raf"]
    depth = 900.0                        # rafter + 300 mm apex haunch, measured up the end plate
    w, tp, bp = 100.0, 25.0, 240.0
    ft, fv = bolt(24, "8.8")
    plate = Plate(tp, 345.0, w, raf.tw, math.sqrt(2) * 8, bp)
    z = [-50.0, 70.0, 160.0, 250.0]      # from the bottom of the haunch flange
    zc = depth - raf.tf / 2
    h = [zc - x for x in z]
    ext = dict(mx=50 - 0.8 * math.sqrt(2) * 10, ex=60.0)
    basic, governs = tension_rows(z, plate, ft, 24, ext=ext, beam_web=(raf.tw, 345.0))
    forces = plastic_limit(basic, h, ft)
    comp_cap = raf.b * raf.tf * 345 / 0.8 / 1000
    forces = cap_total(forces, comp_cap - F["N_raf"])
    M_Rd = moment(forces, h)
    total = sum(forces)
    demand = F["apex"] * total / M_Rd + F["N_raf"]
    z_top = [depth - 80.0, depth - 170.0]   # reversal rows below the top flange
    h_top = [x - raf.tf / 2 for x in z_top]
    top, _ = tension_rows(z_top, plate, ft, 24, beam_web=(raf.tw, 345.0))
    M_rev = moment(plastic_limit(top, h_top, ft), h_top)
    flange_weld = weld(10, 2 * raf.b - raf.tw - 2 * 24)
    flange_force = forces[0] + forces[1]
    return dict(depth=depth, haunch=1200.0, z=z, h=h, z_top=z_top, w=w, tp=tp, bp=bp, basic=basic,
                governs=governs, forces=forces, total=total, M_Rd=M_Rd, M_Ed=F["apex"], use=F["apex"] / M_Rd,
                comp=demand, comp_cap=comp_cap, comp_use=demand / comp_cap,
                M_rev=F["apex_rev"], M_rev_Rd=M_rev, rev_use=F["apex_rev"] / M_rev,
                V=F["V_apex"], shear_use=F["V_apex"] / (2 * fv),
                flange_force=flange_force, flange_weld=flange_weld, weld_use=flange_force / flange_weld)


# ---------------------------------------------------------------- column bases
FCK, FCTD, FCD_ANCH = 25.0, 1.8 / 1.5, 0.85 * 25 / 1.5
FYD = 500 / 1.15


def cone(hef, s=(150.0, 300.0), ped=(700.0, 1200.0)):
    """Concrete cone resistance of a four-anchor group in a narrow pedestal, cracked concrete, kN."""
    cx, cy = (ped[0] - s[0]) / 2, (ped[1] - s[1]) / 2
    if cx < 1.5 * hef and cy < 1.5 * hef:
        hef = max(max(cx, cy) / 1.5, max(s) / 3)
    ccr = 1.5 * hef
    N0 = 8.9 * math.sqrt(FCK) * hef**1.5 / 1000
    area = (min(cx, ccr) * 2 + s[0]) * (min(cy, ccr) * 2 + s[1])
    psi = min(1.0, 0.7 + 0.3 * min(cx, cy) / ccr)
    return N0 * area / (9 * hef**2) * psi / GMC


def bases(R, F):
    col = R["frame"]["col"]
    ft, _ = bolt(24, "4.6")
    plate = dict(L=850.0, B=320.0, t=25.0)
    gauge, spacing = 150.0, 300.0
    m = (gauge - col.tw) / 2 - 0.8 * math.sqrt(2) * 6
    leff = min(spacing, 2 * PI * m, 4 * m + 1.25 * (plate["B"] - gauge) / 2)
    row = 2 * 0.25 * leff * plate["t"]**2 * 345 / m / 1000    # base plate yielding, no prying
    T1 = F["uplift"] + 0.1 * R["uplift"]["G_base"]
    T2 = R["uplift"]["braced"]
    # shear key HE 140 B under the base plate
    key = dict(name="HE 140 B", b=140.0, length=200.0, grout=50.0, Wpl=245.4e3, Av=1310.0)
    eff = key["length"] - key["grout"]
    key["bear_Rd"] = key["b"] * eff * FCD_ANCH / 1000
    key["V"] = max(F["H"], math.hypot(R["brace"]["H"], max(h for _, h in R["react"]["1,0G+1,5Wu"])))
    key["M"] = key["V"] * (key["grout"] + eff / 2) / 1000
    key["bear_use"] = key["V"] / key["bear_Rd"]
    key["bend_use"] = key["M"] / (key["Wpl"] * 355 / 1e6)
    key["shear_use"] = key["V"] / (key["Av"] * 355 / math.sqrt(3) / 1000)
    key["weld_use"] = (key["M"] * 1000 / (140 - 12)) / weld(8, 2 * 140 - 7)
    anchor_As = 8 * PI * 16**2 / 4       # four U-bars, eight legs
    tie_stress = key["V"] * 1000 / F["tie"]["As"]
    fjd = 2 / 3 * FCD_ANCH
    out = dict(plate=plate, gauge=gauge, spacing=spacing, ft=ft, row=row, key=key,
               area_need=F["N"] * 1000 / fjd, fjd=fjd,
               tie_stress=tie_stress, tie_lb=max(20 / 4 * tie_stress / 2.7, 200),
               reinf_Rd=anchor_As * FYD / 1000)
    # effective bearing area under the I-section (EN 1993-1-8 6.2.5)
    c = plate["t"] * math.sqrt(345 / (3 * fjd))
    end = (plate["L"] - col.h) / 2
    flange_w = min(plate["B"], col.b + 2 * c)
    out["area_have"] = (2 * flange_w * (col.tf + c + min(c, end))
                        + (col.h - 2 * (col.tf + c)) * (col.tw + 2 * c))
    types = {}
    for name, T, hef in (("БП-1", T1, 450.0), ("БП-2", T2, 600.0)):
        steel = T / (4 * ft)
        c = cone(hef)
        plate_use = T / 2 / min(row, 2 * ft)
        types[name] = dict(T=T, hef=hef, steel=steel, cone=c, cone_use=T / c, plate_use=plate_use,
                           need_reinf=T > c, reinf_use=T / out["reinf_Rd"])
    # anchorage of the U-bars inside the break-out body (hooked, 400 mm each leg)
    out["reinf_bond"] = 8 * 400 * PI * 16 * 2.7 / 0.7 / 1000
    out["types"] = types
    return out


# ---------------------------------------------------------------- secondary connections
def secondary_joints(R, F):
    out = {}
    br = R["brace"]
    _, fv = bolt(20, "8.8")
    t, d0, e1, p1, e2 = 12.0, 22.0, 40.0, 70.0, 45.0
    shear = 3 * fv
    bear = bearing(20, d0, t, e1, e2) + 2 * bearing(20, d0, t, 1e9, e2, p1)
    net = 0.9 * (2 * e2 - d0) * t * FU / GM2 / 1000
    block = (FU * (e2 - d0 / 2) * t / GM2 + 355 * (e1 + 2 * p1 - 2.5 * d0) * t / math.sqrt(3)) / 1000
    slot = weld(5, 4 * 150)
    tube_net = 0.9 * (905 - 2 * (t + 1) * 4) * FU / GM2 / 1000
    gusset = weld(6, 2 * 200)
    horiz = br["H"]
    roof_T = 0.8 * br["H"] * math.hypot(6.0, 6.03) / 6.0    # end panel, eaves node load goes to the strut
    out["brace"] = dict(roof_T=roof_T, T=br["T"], H=horiz, shear=shear, bear=bear, net=net, block=block, slot=slot,
                        tube=tube_net, gusset=gusset,
                        use=br["T"] / min(shear, bear, net, block, slot, tube_net), gusset_use=horiz / gusset)
    st = br["strut"]
    out["strut"] = dict(N=st["N"], shear=shear, use=st["N"] / min(shear, bear))
    # purlin cleat
    ft12, fv12 = bolt(12, "4.6")
    q_u = (1.35 * 0.55 + 1.5 * calc.SNOW) * 1.8
    down = q_u * 6 / 2
    up = (1.5 * 0.9 * calc.QP - 0.55) * 1.8 * 3
    out["purlin"] = dict(down=down, up=up, shear=2 * fv12, tension=2 * ft12,
                         use=down / (2 * fv12), up_use=2 * up / (2 * ft12))
    # flange stays: 2.5 % of the flange force (EN 1993-1-1 6.3.5.2)
    col, raf = R["frame"]["col"], R["frame"]["raf"]
    force = 0.025 * max(raf.b * raf.tf * 345, col.b * col.tf * col.fy / 1000) / 1000
    _, fv16 = bolt(16, "8.8")
    lam = 800 / 11.7 / (PI * math.sqrt(210000 / 355))
    chi = calc.buckling_chi(0.35 + 0.7 * lam, 0.34)
    NRd = chi * 691 * 355 / 1000
    out["stay"] = dict(N=force, bolt=fv16, angle=NRd, use=force / min(fv16, NRd))
    # gable post
    w = (0.8 + 0.3) * calc.QP * 6
    V = 1.5 * w * R["post"]["L"] / 2
    base_shear = 4 * anchor_shear(20)
    _, fv20 = bolt(20, "8.8")
    slot_bear = 0.6 * 2 * bearing(20, 22, 10, 40, 40)
    out["post"] = dict(V=V, base=base_shear, base_use=V / base_shear, head=min(2 * fv20, slot_bear),
                       head_use=V / min(2 * fv20, slot_bear), slot=60)
    return out


# ---------------------------------------------------------------- reinforcement
def anchorage(dia, stress, good=True):
    fbd = 2.25 * (1.0 if good else 0.7) * FCTD
    lb = dia / 4 * stress / fbd
    return max(lb, 10 * dia, 100), lb, fbd


def rc_joints(R):
    out = {}
    out["table"] = []
    for dia in (16, 20, 25):
        good = anchorage(dia, FYD)[1]
        poor = anchorage(dia, FYD, False)[1]
        out["table"].append((dia, good, poor))
    d = R["floor"]["d"]
    al = 0.9 * d * 2.5 / 2
    for key in ("floor", "roof"):
        beam = R[key]
        env = beam["env"]
        left, right = 4.8, 4.8
        for curve in env["curves"]:
            ys = [y for y, _ in curve]
            ms = [m for _, m in curve]
            i = min(range(len(ys)), key=lambda k: abs(ys[k] - 4.8))
            a = i
            while a > 0 and ms[a - 1] < 0:
                a -= 1
            b = i
            while b < len(ys) - 1 and ms[b + 1] < 0:
                b += 1
            left, right = min(left, ys[a]), max(right, ys[b])
        lbd_top = anchorage(25, FYD, False)[0]
        ext_left = (4.8 - left) * 1000 + al + lbd_top
        ext_right = (right - 4.8) * 1000 + al + lbd_top
        ends = []
        for axis, V, n in (("А", env["R"][0], 2), ("В", env["R"][2], beam["span"]["n"])):
            force = 1.25 * V
            stress = force * 1000 / (n * PI * 25**2 / 4)
            ends.append(dict(axis=axis, V=V, F=force, n=n, stress=stress, lbd=anchorage(25, stress)[0]))
        top_end = max(0.15 * beam["span"]["As"], 2 * PI * 25**2 / 4)
        out[key] = dict(left=left, right=right, al=al, lbd_top=lbd_top, ext_left=ext_left,
                        ext_right=ext_right, ends=ends, top_end=top_end)
    lb16 = anchorage(16, FYD)[1]
    out["lap"] = 1.5 * lb16
    out["starter"] = anchorage(16, 200)[0]
    return out


# ---------------------------------------------------------------- checks of the checker
def self_test():
    ft, fv = bolt(24, "8.8")
    assert abs(ft - 203) < 1 and abs(fv - 136) < 1, (ft, fv)       # published bolt tables
    ft, fv = bolt(20, "8.8")
    assert abs(ft - 141) < 1 and abs(fv - 94) < 1, (ft, fv)
    # T-stub: thin plate fails by flange yielding, very thick plate by bolt rupture
    assert tstub(200, 200, 8, 355, 40, 50, 400)[1] == 1
    assert tstub(200, 200, 60, 355, 40, 50, 400)[1] == 3
    r = [tstub(200, 200, t, 355, 40, 50, 400)[0] for t in range(8, 61, 2)]
    assert all(b >= a - 1e-9 for a, b in zip(r, r[1:]))
    # hand value: l = 200, t = 20, fy = 355 -> Mpl = 7.1 kNm; mode 1 = 4 * 7.1 / 0.040 = 710 kN
    assert abs(tstub(200, 200, 20, 355, 40, 50, 1e6)[2][0] - 710) < 0.1
    assert abs(sum(cap_total([300, 300, 300], 700)) - 700) < 1e-9
    assert abs(anchorage(25, 500 / 1.15)[1] - 1007) < 1


def run(R=None):
    self_test()
    R = R or calc.run()
    F = frame_forces(R)
    return dict(R=R, F=F, eaves=eaves(R, F), apex=apex(R, F), base=bases(R, F),
                sec=secondary_joints(R, F), rc=rc_joints(R))


if __name__ == "__main__":
    import pprint
    N = run()
    for k in ("F", "eaves", "apex", "base", "sec", "rc"):
        print("=====", k)
        pprint.pprint(N[k], width=150, sort_dicts=False)
