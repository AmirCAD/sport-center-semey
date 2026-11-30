"""Предварительный расчёт: стальная рама зала (EN 1993), балка и колонна блока (EN 1992),
прогон, фахверк, связи, фундаменты. Единицы: кН, м (сечения в мм).
Нагрузки для Семея ПРИНЯТЫ, их нужно подтвердить по Национальным приложениям РК.
"""
import math

import numpy as np

E, G_STEEL, FY = 210e6, 81e6, 355e3  # kPa
# ---------------------------------------------------------------- assumed climate and loads
SK = 1.8          # ground snow, kPa
VB = 30.0         # basic wind velocity, m/s
Z0 = 0.05         # terrain category II
ROOF_G = 0.85     # hall roof: panels, purlins, bracing, services, equipment, kPa
WALL_G = 0.40     # wall panels with girts, kPa
SPAN, SPACING, H_EAVES = 30.0, 6.0, 8.2
SLOPE = math.radians(6)
RISE = SPAN / 2 * math.tan(SLOPE)
HAUNCH = 3.0
R_SOIL = 200.0    # assumed design soil resistance, kPa

# IPE: h, b, tw, tf, r (mm), A cm2, Iy cm4, Wel cm3, Wpl cm3, Iz cm4, It cm4, Iw cm6, kg/m
IPE = {
    "IPE 400": (400, 180, 8.6, 13.5, 21, 84.46, 23130, 1156, 1307, 1318, 51.08, 490000, 66.3),
    "IPE 450": (450, 190, 9.4, 14.6, 21, 98.82, 33740, 1500, 1702, 1676, 66.87, 791000, 77.6),
    "IPE 500": (500, 200, 10.2, 16.0, 21, 115.5, 48200, 1928, 2194, 2142, 89.29, 1249000, 90.7),
    "IPE 550": (550, 210, 11.1, 17.2, 24, 134.4, 67120, 2441, 2787, 2668, 123.2, 1884000, 106),
    "IPE 600": (600, 220, 12.0, 19.0, 24, 156.0, 92080, 3069, 3512, 3387, 165.4, 2846000, 122),
    "UKB 762×267×147": (754.0, 265.2, 12.8, 17.5, 16.5, 187.0, 168500, 4470, 5160, 5460, 159.0, 7400000, 147),
    "UKB 762×267×173": (762.2, 266.7, 14.3, 21.6, 16.5, 220.0, 205300, 5387, 6198, 6850, 267.0, 9390000, 173),
}
RAFTERS = ("IPE 500", "IPE 550", "IPE 600")
COLUMNS = ("IPE 550", "IPE 600", "UKB 762×267×147", "UKB 762×267×173")


class Section:
    def __init__(self, name):
        h, b, tw, tf, r, A, Iy, Wel, Wpl, Iz, It, Iw, m = IPE[name]
        self.name, self.h, self.b, self.tw, self.tf, self.mass = name, h, b, tw, tf, m
        self.A, self.Iy, self.Iz, self.It = A * 1e-4, Iy * 1e-8, Iz * 1e-8, It * 1e-8
        self.Wel, self.Wpl, self.Iw = Wel * 1e-6, Wpl * 1e-6, Iw * 1e-12
        self.fy = 355e3 if tf <= 16 else 345e3  # EN 10025 S355 by flange thickness
        self.Av = max(A * 100 - 2 * b * tf + (tw + 2 * r) * tf, h * tw) * 1e-6


# ---------------------------------------------------------------- 2D frame solver
class Frame:
    def __init__(self):
        self.nodes, self.elems, self.fix, self.springs = [], [], [], {}

    def node(self, x, z):
        self.nodes.append((x, z))
        return len(self.nodes) - 1

    def member(self, a, b, n, props, tag):
        """Split a straight member; props(s) -> (EA, EI) at distance s from end a."""
        (xa, za), (xb, zb) = self.nodes[a], self.nodes[b]
        ids = [a] + [self.node(xa + (xb - xa) * k / n, za + (zb - za) * k / n) for k in range(1, n)] + [b]
        length = math.hypot(xb - xa, zb - za)
        for k in range(n):
            EA, EI = props((k + 0.5) * length / n)
            self.elems.append(dict(i=ids[k], j=ids[k + 1], EA=EA, EI=EI, tag=tag, s=k * length / n))
        return ids

    def _geom(self, e):
        (x1, z1), (x2, z2) = self.nodes[e["i"]], self.nodes[e["j"]]
        L = math.hypot(x2 - x1, z2 - z1)
        c, s = (x2 - x1) / L, (z2 - z1) / L
        T = np.zeros((6, 6))
        for o in (0, 3):
            T[o:o + 3, o:o + 3] = [[c, s, 0], [-s, c, 0], [0, 0, 1]]
        return L, T

    @staticmethod
    def _k(EA, EI, L):
        a, b, c, d, f = EA / L, 12 * EI / L**3, 6 * EI / L**2, 4 * EI / L, 2 * EI / L
        return np.array([[a, 0, 0, -a, 0, 0], [0, b, c, 0, -b, c], [0, c, d, 0, -c, f],
                         [-a, 0, 0, a, 0, 0], [0, -b, -c, 0, b, -c], [0, c, f, 0, -c, d]])

    @staticmethod
    def _kg(N, L):  # N positive in tension
        k = np.zeros((6, 6))
        sub = N / (30 * L) * np.array([[36, 3 * L, -36, 3 * L], [3 * L, 4 * L**2, -3 * L, -L**2],
                                       [-36, -3 * L, 36, -3 * L], [3 * L, -L**2, -3 * L, 4 * L**2]])
        idx = [1, 2, 4, 5]
        k[np.ix_(idx, idx)] = sub
        return k

    def solve(self, udl=None, point=None, second_order=False):
        """udl: {element index: (qx, qz)} global load per metre of member length.
        point: {node: (Fx, Fz, M)}. Returns displacements, element end forces, alpha_cr."""
        udl, point = udl or {}, point or {}
        n = 3 * len(self.nodes)
        free = [d for d in range(n) if d not in self.fix]
        N = np.zeros(len(self.elems))
        for _ in range(8 if second_order else 1):
            K, Kg, F = np.zeros((n, n)), np.zeros((n, n)), np.zeros(n)
            data = []
            for m, e in enumerate(self.elems):
                L, T = self._geom(e)
                dofs = [3 * e["i"] + k for k in range(3)] + [3 * e["j"] + k for k in range(3)]
                k = self._k(e["EA"], e["EI"], L)
                kg = self._kg(N[m], L)
                qx, qz = udl.get(m, (0, 0))
                ql = T[:3, :3] @ np.array([qx, qz, 0])
                p, w = ql[0], ql[1]
                feq = np.array([p * L / 2, w * L / 2, w * L**2 / 12, p * L / 2, w * L / 2, -w * L**2 / 12])
                K[np.ix_(dofs, dofs)] += T.T @ k @ T
                Kg[np.ix_(dofs, dofs)] += T.T @ kg @ T
                F[dofs] += T.T @ feq
                data.append((dofs, T, k, kg, feq, L))
            for node, f in point.items():
                F[3 * node:3 * node + 3] += f
            for dof, stiffness in self.springs.items():
                K[dof, dof] += stiffness
            A = K + (Kg if second_order else 0)
            u = np.zeros(n)
            u[free] = np.linalg.solve(A[np.ix_(free, free)], F[free])
            forces = []
            for m, (dofs, T, k, kg, feq, L) in enumerate(data):
                f = (k + (kg if second_order else 0)) @ (T @ u[dofs]) - feq
                forces.append(f)
                N[m] = (f[3] - f[0]) / 2
        # elastic critical load factor from the final axial forces
        Kg = np.zeros((n, n))
        for m, (dofs, T, k, kg, feq, L) in enumerate(data):
            Kg[np.ix_(dofs, dofs)] += T.T @ self._kg(N[m], L) @ T
        K0 = np.zeros((n, n))
        for dofs, T, k, *_ in data:
            K0[np.ix_(dofs, dofs)] += T.T @ k @ T
        for dof, stiffness in self.springs.items():
            K0[dof, dof] += stiffness
        mu = np.linalg.eigvals(np.linalg.solve(K0[np.ix_(free, free)], -Kg[np.ix_(free, free)])).real
        alpha = 1 / mu.max() if mu.max() > 1e-9 else float("inf")
        return u, forces, alpha


def self_test():
    """Compare the solver with closed-form results before trusting it."""
    f = Frame()
    a, b = f.node(0, 0), f.node(6, 0)
    ids = f.member(a, b, 12, lambda s: (1e7, 2e4), "b")
    f.fix = [0, 1, 3 * b + 1]
    u, forces, _ = f.solve({m: (0, -10) for m in range(12)})
    mid = ids[6]
    assert abs(-u[3 * mid + 1] - 5 * 10 * 6**4 / (384 * 2e4)) < 1e-6
    assert abs(abs(forces[5][5]) - 10 * 36 / 8) < 1e-3
    g = Frame()  # Euler column
    a, b = g.node(0, 0), g.node(0, 5)
    g.member(a, b, 10, lambda s: (1e7, 2e4), "c")
    g.fix = [0, 1, 3 * b]
    _, _, alpha = g.solve(point={b: (0, -100, 0)})
    assert abs(alpha * 100 / (math.pi**2 * 2e4 / 25) - 1) < 1e-3
    # pinned portal, flat-topped formula for eaves moment: wL^2 / (4 (2k + 3)), k = Ib h / (Ic L)
    p = Frame()
    n0, n1, n2, n3 = p.node(0, 0), p.node(0, 8), p.node(30, 8), p.node(30, 0)
    props = lambda s: (1e9, 1e5)
    p.member(n0, n1, 8, props, "c")
    beam = range(len(p.elems), len(p.elems) + 20)
    p.member(n1, n2, 20, props, "r")
    p.member(n2, n3, 8, props, "c")
    p.fix = [3 * n0, 3 * n0 + 1, 3 * n3, 3 * n3 + 1]
    _, forces, _ = p.solve({m: (0, -10) for m in beam})
    expected = 10 * 30**2 / (4 * (2 * 8 / 30 + 3))
    assert abs(abs(forces[beam[0]][2]) / expected - 1) < 0.002, (forces[beam[0]][2], expected)


# ---------------------------------------------------------------- portal frame
def wind_qp(z):
    kr = 0.19
    ln = math.log(z / Z0)
    return (1 + 7 / ln) * (kr * ln)**2 * 0.5 * 1.25 * VB**2 / 1000


QP = wind_qp(H_EAVES + RISE + 0.65)
SNOW = 0.8 * SK
N_COL, N_RAF = 16, 24


def haunch_factor(d):
    return 1 + (1 - d / HAUNCH) if d < HAUNCH else 1.0  # relative depth 2 -> 1


def build_frame(col, raf, base_spring=False, tie_k=None):
    f = Frame()
    a, b = f.node(0, 0), f.node(0, H_EAVES)
    c = f.node(SPAN / 2, H_EAVES + RISE)
    d, e = f.node(SPAN, H_EAVES), f.node(SPAN, 0)
    col_p = lambda s: (E * col.A, E * col.Iy)
    half = math.hypot(SPAN / 2, RISE)

    def raf_p(from_apex):
        def props(s):
            dist = half - s if from_apex else s
            k = haunch_factor(dist)
            return E * raf.A * (1 + 0.4 * (k - 1)), E * raf.Iy * k**2.3
        return props

    parts = {}
    for tag, i, j, n, p in (("cl", a, b, N_COL, col_p), ("rl", b, c, N_RAF, raf_p(False)),
                            ("rr", c, d, N_RAF, raf_p(True)), ("cr", d, e, N_COL, col_p)):
        start = len(f.elems)
        ids = f.member(i, j, n, p, tag)
        parts[tag] = (range(start, len(f.elems)), ids)
    f.fix = [3 * a, 3 * a + 1, 3 * e, 3 * e + 1]
    if base_spring:  # nominal base stiffness, 20 % of the column (SLS only)
        f.springs = {3 * a + 2: 0.8 * E * col.Iy / H_EAVES, 3 * e + 2: 0.8 * E * col.Iy / H_EAVES}
    if tie_k:  # right base slides, restrained by the floor tie between the two bases (kN/m)
        f.fix.remove(3 * e)
        f.springs[3 * e] = tie_k
    return f, parts


def load_case(f, parts, col, raf, name):
    """Characteristic loads. Returns (udl, point). Wind blows from left to right."""
    udl, pt = {}, {}

    def add(tag, qx, qz):
        for m in parts[tag][0]:
            ox, oz = udl.get(m, (0, 0))
            udl[m] = (ox + qx, oz + qz)

    c, s = math.cos(SLOPE), math.sin(SLOPE)
    if name == "G":
        for tag in ("rl", "rr"):
            add(tag, 0, -(ROOF_G * SPACING + raf.mass * 0.00981 * 1.1))
        for tag in ("cl", "cr"):
            add(tag, 0, -col.mass * 0.00981)
        wall = WALL_G * SPACING * (H_EAVES + 0.65)
        for tag in ("cl", "cr"):
            top = parts[tag][1][-1 if tag == "cl" else 0]
            pt[top] = (0, -wall, 0)
    elif name in ("S", "Sd"):  # snow per metre on plan -> per metre of slope
        for tag, k in (("rl", 1.0 if name == "S" else 0.5), ("rr", 1.0)):
            add(tag, 0, -SNOW * k * SPACING * c)
    else:  # wind: net pressure positive towards the surface
        cpi = 0.2 if name in ("W+", "Wu") else -0.3
        if name == "Wu":   # wind along the building: maximum roof suction
            cpe = dict(cl=-0.8, cr=-0.8, rl=-0.7, rr=-0.7)
        else:              # wind across the frame (simplified zone averages)
            cpe = dict(cl=0.8, cr=-0.4, rl=-0.7, rr=-0.5)
        normals = dict(cl=(1, 0), cr=(-1, 0), rl=(s, -c), rr=(-s, -c))  # inward normal
        for tag, (nx, nz) in normals.items():
            q = (cpe[tag] - cpi) * QP * SPACING
            add(tag, q * nx, q * nz)
    return udl, pt


def combine(cases, factors):
    udl, pt = {}, {}
    for name, k in factors.items():
        u, p = cases[name]
        for m, (x, z) in u.items():
            ox, oz = udl.get(m, (0, 0))
            udl[m] = (ox + k * x, oz + k * z)
        for n, v in p.items():
            o = pt.get(n, (0, 0, 0))
            pt[n] = tuple(o[i] + k * v[i] for i in range(3))
    return udl, pt


ULS = {
    "1,35G+1,5S": dict(G=1.35, S=1.5),
    "1,35G+1,5S+0,9W+": {"G": 1.35, "S": 1.5, "W+": 0.9},
    "1,35G+1,5S+0,9W−": {"G": 1.35, "S": 1.5, "W-": 0.9},
    "1,35G+1,5Sd+0,9W−": {"G": 1.35, "Sd": 1.5, "W-": 0.9},
    "1,35G+1,5W−+0,75S": {"G": 1.35, "W-": 1.5, "S": 0.75},
    "1,0G+1,5W+": {"G": 1.0, "W+": 1.5},
    "1,0G+1,5Wu": {"G": 1.0, "Wu": 1.5},
}
SLS = {
    "S": dict(S=1.0), "S+0,6W−": {"S": 1.0, "W-": 0.6}, "W+": {"W+": 1.0}, "W−": {"W-": 1.0},
    "W−+0,5S": {"W-": 1.0, "S": 0.5},
}


def analyse(col, raf, tie_k=None):
    f, parts = build_frame(col, raf, tie_k=tie_k)
    cases = {n: load_case(f, parts, col, raf, n) for n in ("G", "S", "Sd", "W+", "W-", "Wu")}
    results = {}
    for combo, factors in ULS.items():
        udl, pt = combine(cases, factors)
        _, first, alpha = f.solve(udl, pt)
        # equivalent horizontal forces for the sway imperfection
        phi = 1 / 200 * max(2 / 3, min(1.0, 2 / math.sqrt(H_EAVES))) * math.sqrt(0.5 * (1 + 1 / 2))
        for tag, elem, end in (("cl", parts["cl"][0][0], 0), ("cr", parts["cr"][0][-1], 3)):
            top = parts[tag][1][-1 if tag == "cl" else 0]
            axial = abs(first[elem][end])
            o = pt.get(top, (0, 0, 0))
            pt[top] = (o[0] + phi * axial, o[1], o[2])
        u, forces, alpha = f.solve(udl, pt, second_order=True)
        results[combo] = dict(u=u, forces=forces, alpha=alpha)
    g, gparts = build_frame(col, raf, base_spring=True, tie_k=tie_k)
    gcases = {n: load_case(g, gparts, col, raf, n) for n in ("G", "S", "Sd", "W+", "W-", "Wu")}
    deflections = {}
    ridge, left, right = parts["rl"][1][-1], parts["cl"][1][-1], parts["cr"][1][0]
    for combo, factors in SLS.items():
        udl, pt = combine(gcases, factors)
        u, _, _ = g.solve(udl, pt)
        deflections[combo] = (abs(u[3 * ridge + 1]) * 1000, max(abs(u[3 * left]), abs(u[3 * right])) * 1000)
    return f, parts, results, deflections


def stations(f, parts, forces, tag):
    """[(s, N compression+, V, M)] along a member."""
    out = []
    for m in parts[tag][0]:
        e = f.elems[m]
        L, _ = f._geom(e)
        v = forces[m]
        out.append((e["s"], v[0], v[1], -v[2]))
        last = (e["s"] + L, -v[3], -v[4], v[5])
    out.append(last)
    return out


def interp(st, s, k):
    xs = [p[0] for p in st]
    return float(np.interp(s, xs, [p[k] for p in st]))


def buckling_chi(lam, alpha):
    phi = 0.5 * (1 + alpha * (lam - 0.2) + lam**2)
    return min(1.0, 1 / (phi + math.sqrt(max(phi**2 - lam**2, 0))))


def segment_check(sec, st, s0, s1, uniform=False):
    """Out-of-plane check, EN 1993-1-1 (6.62) with kzy = 1.0, between torsional restraints."""
    L = s1 - s0
    pts = [interp(st, s0 + L * k / 8, 3) for k in range(9)]
    M = max(abs(p) for p in pts)
    N = max(0.0, max(interp(st, s0 + L * k / 8, 1) for k in range(9)))
    a, b = pts[0], pts[-1]
    big, small = (a, b) if abs(a) >= abs(b) else (b, a)
    psi = small / big if abs(big) > 1e-6 else 1.0
    C1 = 1.0 if uniform or abs(big) < 0.999 * M else min(2.5, 1.77 - 0.88 * psi + 0.11 * psi**2)
    Mcr = C1 * math.pi**2 * E * sec.Iz / L**2 * math.sqrt(sec.Iw / sec.Iz + L**2 * G_STEEL * sec.It
                                                          / (math.pi**2 * E * sec.Iz))
    lam_lt = math.sqrt(sec.Wpl * sec.fy / Mcr)
    chi_lt = buckling_chi(lam_lt, 0.34)
    Ncr = math.pi**2 * E * sec.Iz / L**2
    chi_z = buckling_chi(math.sqrt(sec.A * sec.fy / Ncr), 0.34)
    use = N / (chi_z * sec.A * sec.fy) + M / (chi_lt * sec.Wpl * sec.fy)
    return dict(L=L, M=M, N=N, C1=C1, chi_z=chi_z, chi_lt=chi_lt, use=use)


def haunch_modulus(sec):
    """Elastic modulus of the haunched section at the column face (rolled root radii ignored)."""
    h, b, tw, tf = sec.h / 1000, sec.b / 1000, sec.tw / 1000, sec.tf / 1000
    H = 2 * h - tf
    plates = [(b, tf, H - tf / 2), (tw, h - 2 * tf, H - h / 2), (b, tf, H - h + tf / 2),
              (tw, H - h - tf, (H - h) / 2 + tf / 2), (b, tf, tf / 2)]
    A = sum(w * t for w, t, _ in plates)
    zc = sum(w * t * z for w, t, z in plates) / A
    I = sum(w * t**3 / 12 + w * t * (z - zc)**2 for w, t, z in plates)
    return I / max(zc, H - zc)


def member_checks(col, raf, f, parts, results):
    """Worst utilisation per check over all ULS combinations."""
    worst = {}

    def put(key, use, combo, **info):
        if key not in worst or use > worst[key]["use"]:
            worst[key] = dict(use=use, combo=combo, **info)

    col_under = H_EAVES - 0.8            # column torsional restraint at the haunch underside
    half = math.hypot(SPAN / 2, RISE)
    for combo, r in results.items():
        for tag in ("cl", "cr"):
            st = stations(f, parts, r["forces"], tag)
            if tag == "cr":              # measure from the base for both columns
                st = sorted((H_EAVES - s, n, v, m) for s, n, v, m in st)
            for s, N, V, M in st:
                if s <= col_under + 0.05:
                    put("Колонна: прочность сечения", abs(M) / (col.Wpl * col.fy) + max(N, 0) / (col.A * col.fy),
                        combo, M=abs(M), N=N)
                    put("Колонна: сдвиг", abs(V) / (col.Av * col.fy / math.sqrt(3)), combo, V=abs(V))
            for s0, s1 in [(col_under * k / 3, col_under * (k + 1) / 3) for k in range(3)]:
                c = segment_check(col, st, s0, s1)
                put("Колонна: устойчивость из плоскости", c["use"], combo, **{k: v for k, v in c.items() if k != "use"})
            # in-plane member check (6.61), buckling length = column height
            N = max(0, max(p[1] for p in st))
            M = max(abs(interp(st, col_under * k / 20, 3)) for k in range(21))
            chi_y = buckling_chi(math.sqrt(col.A * col.fy / (math.pi**2 * E * col.Iy / H_EAVES**2)), 0.21)
            put("Колонна: устойчивость в плоскости", N / (chi_y * col.A * col.fy) + M / (col.Wpl * col.fy), combo, M=M, N=N)
        for tag in ("rl", "rr"):
            st = stations(f, parts, r["forces"], tag)
            if tag == "rr":              # measure from the eaves for both slopes
                st = sorted((half - s, n, v, m) for s, n, v, m in st)
            face = interp(st, 0.35, 3)
            put("Вут у колонны: напряжения", abs(face) / (haunch_modulus(raf) * raf.fy), combo, M=abs(face))
            for s, N, V, M in st:
                if s >= HAUNCH:
                    put("Ригель: прочность сечения", abs(M) / (raf.Wpl * raf.fy) + max(N, 0) / (raf.A * raf.fy),
                        combo, M=abs(M), N=N)
            # inner-flange stays at 3 m and 6 m, then every 4.5 m; purlins every 1.8 m
            stays = [HAUNCH, 6.0, 10.5, half]
            for s0, s1 in zip(stays, stays[1:]):
                sample = [interp(st, s0 + (s1 - s0) * k / 8, 3) for k in range(9)]
                hog = [m for m in sample if m * HOG_SIGN > 0]
                if hog:   # lower flange compressed: unrestrained between stays
                    c = segment_check(raf, st, s0, s1)
                    put("Ригель: нижняя полка между подкосами", c["use"], combo,
                        **{k: v for k, v in c.items() if k != "use"})
            s = HAUNCH
            while s < half - 0.1:               # upper flange compressed: restrained by purlins
                e = min(s + 1.8, half)
                c = segment_check(raf, st, s, e, uniform=True)
                put("Ригель: между прогонами", c["use"], combo, **{k: v for k, v in c.items() if k != "use"})
                s = e
    return worst


HOG_SIGN = -1.0  # set by detect_hog_sign()


def detect_hog_sign(col, raf):
    """Sign of the rafter moment that compresses the lower flange (eaves under gravity)."""
    global HOG_SIGN
    f, parts = build_frame(col, raf)
    udl, pt = load_case(f, parts, col, raf, "S")
    _, forces, _ = f.solve(udl, pt)
    HOG_SIGN = math.copysign(1, stations(f, parts, forces, "rl")[0][3])


def design_frame():
    """Lightest pair that passes ultimate and deflection checks."""
    limit_ridge, limit_eaves = SPAN * 1000 / 200, H_EAVES * 1000 / 150
    options = sorted(((c, r) for c in COLUMNS for r in RAFTERS),
                     key=lambda p: 2 * IPE[p[0]][12] * H_EAVES + IPE[p[1]][12] * SPAN)
    tried = []
    for cname, rname in options:
        col, raf = Section(cname), Section(rname)
        detect_hog_sign(col, raf)
        f, parts, results, defl = analyse(col, raf)
        checks = member_checks(col, raf, f, parts, results)
        ridge = max(v[0] for v in defl.values())
        eaves = max(v[1] for v in defl.values())
        uls = max(c["use"] for c in checks.values())
        ok = uls <= 0.95 and ridge <= limit_ridge and eaves <= limit_eaves
        tried.append((cname, rname, uls, ridge, eaves, ok))
        if ok:
            gf, gp = build_frame(col, raf)
            udl, pt = load_case(gf, gp, col, raf, "G")
            _, gforces, _ = gf.solve(udl, pt)
            return dict(col=col, raf=raf, f=f, parts=parts, results=results, defl=defl, checks=checks,
                        base_G=gforces[gp["cl"][0][0]][0],
                        ridge=ridge, eaves=eaves, limit_ridge=limit_ridge, limit_eaves=limit_eaves, tried=tried)
    raise RuntimeError(f"no section pair passes: {tried[-3:]}")


def reactions(d):
    """Column base forces per combination: (vertical compression +, horizontal)."""
    out = {}
    for combo, r in d["results"].items():
        left = r["forces"][d["parts"]["cl"][0][0]]
        right = r["forces"][d["parts"]["cr"][0][-1]]
        out[combo] = [(left[0], abs(left[1])), (-right[3], abs(right[4]))]
    return out


# ---------------------------------------------------------------- secondary steel
def secondary():
    q_u = (1.35 * 0.55 + 1.5 * SNOW) * 1.8
    q_s = SNOW * 1.8
    purlin = dict(name="IPE 160", Wpl=123.9e-6, I=869e-8, L=6.0)
    purlin["M"] = q_u * 36 / 8
    purlin["use"] = purlin["M"] / (purlin["Wpl"] * FY)
    purlin["defl"] = 5 * q_s * 6**4 / (384 * E * purlin["I"]) * 1000
    post = dict(name="IPE 330", Wpl=804.3e-6, I=11770e-8, L=9.8)
    w = (0.8 + 0.3) * QP * 6
    post["M"] = 1.5 * w * post["L"]**2 / 8
    post["use"] = post["M"] / (0.75 * post["Wpl"] * FY)  # 0.75: allowance for lateral buckling
    post["defl"] = 5 * w * post["L"]**4 / (384 * E * post["I"]) * 1000
    area = SPAN * (H_EAVES + RISE / 2 + 0.65) / 2  # share of the gable taken at roof level
    H = 1.5 * (0.8 + 0.3) * QP * area / 2          # per side wall, one braced bay taken as active
    diag = math.hypot(6.0, 4.1)
    T = H * diag / 6.0
    brace = dict(name="труба 76×4", A=9.05e-4, H=H, T=T, use=T / (9.05e-4 * FY), V=H * H_EAVES / 6.0)
    # eaves strut: hot-finished CHS 139.7x5 in compression, 6 m, buckling curve a
    A, I, L = 21.2e-4, 481e-8, 6.0
    lam = math.sqrt(A * FY / (math.pi**2 * E * I / L**2))
    brace["strut"] = dict(name="труба 139,7×5", N=H, lam=lam, NRd=buckling_chi(lam, 0.21) * A * FY)
    brace["strut"]["use"] = H / brace["strut"]["NRd"]
    return purlin, post, brace


# ---------------------------------------------------------------- reinforced concrete
FCK, FCD, FYD = 25.0, 0.85 * 25 / 1.5, 500 / 1.15  # MPa
GAMMA_SNOW = 2.0


def drift():
    """Snow drift on the block roof against the taller hall (EN 1991-1-3, 5.3.6)."""
    eaves_out = H_EAVES - 0.9 * math.tan(SLOPE) + 0.65
    h = eaves_out - 7.5
    mu = min(4.0, max(0.8, min((15.8 + 12.6) / (2 * h), GAMMA_SNOW * h / SK)))
    return h, mu, max(5.0, min(15.0, 2 * h))


def beam(level):
    """Two-span frame beam of the block along axis Y: 4.8 m + 7.2 m, spacing 6 m."""
    if level == "floor":
        g, q = [7.5 * 6 + 3.0] * 2, [3.0 * 6, 5.0 * 6]  # cafe (C1) and gym (C4)
        extra = lambda y: 0.0
    else:
        g, q = [6.5 * 6 + 3.0] * 2, [SNOW * 6] * 2
        h, mu, ls = drift()
        extra = lambda y: max(0.0, (mu - 0.8) * SK * (1 - (12.0 - y) / ls)) * 6
    env = dict(Msup=0.0, Mspan=[0.0, 0.0], V=0.0, R=[0.0, 0.0, 0.0])
    char = [0.0, 0.0, 0.0]
    curves = []
    for pattern in ((1, 1), (1, 0), (0, 1), "char"):
        f = Frame()
        a, b, c = f.node(0, 0), f.node(4.8, 0), f.node(12.0, 0)
        props = lambda s: (1e7, 30e6 * 0.4 * 0.65**3 / 12)
        f.member(a, b, 24, props, "s0")
        f.member(b, c, 36, props, "s1")
        f.fix = [0, 1, 3 * b + 1, 3 * c + 1]
        udl = {}
        for m, e in enumerate(f.elems):
            span = 0 if e["tag"] == "s0" else 1
            y = (f.nodes[e["i"]][0] + f.nodes[e["j"]][0]) / 2
            if pattern == "char":
                w = g[span] + q[span] + extra(y)
            else:
                on = pattern[span]
                w = (1.35 * g[span] + 1.5 * q[span] * on + 1.5 * extra(y) * on)
            udl[m] = (0, -w)
        u, forces, _ = f.solve(udl)
        R = [0.0, 0.0, 0.0]
        R[0] = forces[0][1]
        R[2] = forces[-1][4]
        R[1] = forces[23][4] + forces[24][1]
        if pattern == "char":
            char = R
            continue
        curves.append([(f.nodes[e["i"]][0], -forces[m][2]) for m, e in enumerate(f.elems)]
                      + [(12.0, forces[-1][5])])
        env["R"] = [max(a, b) for a, b in zip(env["R"], R)]
        env["Msup"] = max(env["Msup"], abs(forces[23][5]))
        for m, e in enumerate(f.elems):
            span = 0 if e["tag"] == "s0" else 1
            env["Mspan"][span] = max(env["Mspan"][span], -forces[m][2], forces[m][5] if m not in (23,) else 0)
            env["V"] = max(env["V"], abs(forces[m][1]), abs(forces[m][4]))
    env["char"] = char
    env["curves"] = curves  # [(y, M sagging +)] per load pattern
    return env


def bars_for(As, dia, minimum=2):
    n = max(minimum, math.ceil(As / (math.pi * dia**2 / 4)))
    return n, n * math.pi * dia**2 / 4


def design_beam(env, b=400, h=650):
    d = h - 30 - 10 - 12.5
    out = dict(b=b, h=h, d=d, env=env)
    for key, M in (("sup", env["Msup"]), ("span", max(env["Mspan"]))):
        K = M * 1e6 / (b * d**2 * FCK)
        assert K < 0.167, "compression reinforcement needed"
        z = min(0.95 * d, d * (0.5 + math.sqrt(0.25 - K / 1.134)))
        As = max(M * 1e6 / (FYD * z), 0.00135 * b * d)
        n, prov = bars_for(As, 25)
        out[key] = dict(M=M, K=K, z=z, As=As, n=n, prov=prov, use=As / prov)
    V = env["V"] * 1000
    z = 0.9 * d
    nu = 0.6 * (1 - FCK / 250)
    out["VRdmax"] = b * z * nu * (FCK / 1.5) / (2.5 + 0.4) / 1000
    asw = V / (z * FYD * 2.5)
    spacing = min(0.75 * d, 2 * math.pi * 10**2 / 4 / asw)
    out["stirrup"] = int(spacing // 25 * 25)
    rho, rho0 = out["span"]["As"] / (b * d), math.sqrt(FCK) * 1e-3
    basic = 11 + 1.5 * math.sqrt(FCK) * rho0 / rho if rho > rho0 else \
        11 + 1.5 * math.sqrt(FCK) * rho0 / rho + 3.2 * math.sqrt(FCK) * (rho0 / rho - 1)**1.5
    out["ld_limit"] = 1.3 * basic * min(1.0, 7.0 / 7.2) * min(1.5, out["span"]["prov"] / out["span"]["As"])
    out["ld"] = 7200 / d
    return out


def column_capacity(N, b=400, dia=16, cover=48):
    """M_Rd (kNm) at axial force N (kN) for a square column with 8 bars."""
    area = math.pi * dia**2 / 4
    layers = [(cover, 3 * area), (b / 2, 2 * area), (b - cover, 3 * area)]
    curve = []
    for x in np.linspace(20, 3 * b, 1500):
        a = min(0.8 * x, b)
        Nc = FCD * b * a
        Mc = Nc * (b / 2 - a / 2)
        for y, As in layers:
            eps = 0.0035 * (x - y) / x if x <= b else 0.002 * (x - y) / (x - 3 * b / 7)
            sig = max(-FYD, min(FYD, eps * 200000)) - (FCD if y < a else 0)
            Nc += sig * As
            Mc += sig * As * (b / 2 - y)
        curve.append((Nc / 1000, Mc / 1e6))
    ns, ms = zip(*sorted(curve))
    return float(np.interp(N, ns, ms)), max(ns)


def design_column(floor, roof, b=400):
    """Interior column on axis Б, ground storey."""
    self_w = 1.35 * (b / 1000)**2 * 25 * 7.2
    N = floor["R"][1] + roof["R"][1] + self_w
    Nk = floor["char"][1] + roof["char"][1] + self_w / 1.35
    l0, d = 3.6, b - 48
    ecc = max(b / 30, 20) / 1000 + l0 / 400
    curv = 1.2 * (FYD / 200000) / (0.45 * d / 1000)  # nominal curvature, K_phi = 1.2
    ecc += curv * l0**2 / 10
    M = N * ecc
    MRd, NRd = column_capacity(N, b)
    return dict(N=N, Nk=Nk, M=M, MRd=MRd, NRd=NRd, use=max(M / MRd, N / NRd), b=b, As=8 * math.pi * 16**2 / 4)


# ---------------------------------------------------------------- foundations (soil assumed)
def pad(N, H=0.0, depth=1.8, square=True):
    """Smallest pad (0.3 m steps) with contact pressure within the assumed resistance."""
    B = 1.2
    while B < 6:
        L = B if square else round(B * 1.35 / 0.3) * 0.3
        total = N + 20 * depth * B * L
        e = H * depth / total
        qmax = total / (B * L) * (1 + 6 * e / L)
        if e <= L / 6 and qmax <= 1.2 * R_SOIL and total / (B * L) <= R_SOIL:
            return dict(B=round(B, 1), L=round(L, 1), q=total / (B * L), qmax=qmax, e=e)
        B += 0.3
    raise RuntimeError("pad too large")


def combined_pad(N, H, depth=1.8):
    """One pad under the hall column (axis Г) and the block column (axis В), 0.9 m apart."""
    B = 1.8
    while B < 6:
        L = max(3.9, round(B * 1.35 / 0.3) * 0.3)
        total = N + 20 * depth * B * L
        e = H * depth / total
        qmax = total / (B * L) * (1 + 6 * e / L)
        if e <= L / 6 and qmax <= 1.2 * R_SOIL and total / (B * L) <= R_SOIL:
            return dict(B=round(B, 1), L=round(L, 1), q=total / (B * L), qmax=qmax, e=e)
        B += 0.3
    raise RuntimeError("pad too large")


def pad_weight(B, L):
    """Characteristic weight of pad, pedestal, backfill and floor above it, kN."""
    pedestal = 0.7 * 1.2 * 1.35
    return B * L * (0.45 * 25 + 0.15 * 24) + pedestal * 25 + (B * L * 1.2 - pedestal * 1.2 / 1.35) * 18


def run():
    self_test()
    d = design_frame()
    react = reactions(d)
    Nmax = max(v for combo in react.values() for v, _ in combo)
    Nmin = min(v for combo in react.values() for v, _ in combo)
    Hmax = max(h for combo in react.values() for _, h in combo)
    floor, roof = beam("floor"), beam("roof")
    bf, br = design_beam(floor), design_beam(roof)
    column = design_column(floor, roof)
    purlin, post, brace = secondary()
    wall_self = 3.9 * 7.2 * 6  # outer block wall carried by grade beams to edge columns
    pads = {
        "Фм1": dict(use="колонны рам зала (ось К)", **pad(Nmax / 1.4, Hmax / 1.4, square=False)),
        "Фм2": dict(use="стойки фахверка", **pad(120, 0.5 * post["M"] / post["L"] * 4 / 1.5, square=True)),
        "Фм3": dict(use="средние колонны блока (ось Б)", **pad(column["Nk"])),
        "Фм4": dict(use="крайние колонны блока (ось А)",
                    **pad(floor["char"][0] + roof["char"][0] + wall_self)),
        "Фм5": dict(use="общий: колонны осей В и Г",
                    **combined_pad(Nmax / 1.4 + floor["char"][2] + roof["char"][2] + wall_self, Hmax / 1.4)),
    }
    uplift = dict(N=Nmin, weight=0.9 * 24 * pads["Фм1"]["B"] * pads["Фм1"]["L"] * 0.6)
    # braced bays: frame uplift under longitudinal wind plus the bracing vertical component
    G_base = d["base_G"]
    Wu_min = min(v for v, _ in react["1,0G+1,5Wu"])
    T_br = brace["V"] - Wu_min + 0.1 * G_base  # 0.9 G on the restoring side
    base = pads["Фм1"]
    B, L = base["B"], base["L"]
    while 0.9 * pad_weight(B, L) < T_br / 0.95:
        B = round(B + 0.3, 1)
    total = Nmax / 1.4 + 20 * 1.8 * B * L
    e = Hmax / 1.4 * 1.8 / total
    pads["Фм1а"] = dict(use="рамы в связевых шагах (ось К)", B=B, L=L, e=e, q=total / (B * L),
                        qmax=total / (B * L) * (1 + 6 * e / L))
    uplift.update(braced=T_br, weight_a=0.9 * pad_weight(B, L), G_base=G_base)
    return dict(frame=d, react=react, Nmax=Nmax, Nmin=Nmin, Hmax=Hmax, floor=bf, roof=br, column=column,
                purlin=purlin, post=post, brace=brace, pads=pads, uplift=uplift)


if __name__ == "__main__":
    r = run()
    d = r["frame"]
    print(f"qp={QP:.3f} snow={SNOW:.2f}")
    for t in d["tried"]:
        print("  tried %s / %s  ULS %.2f ridge %.0f eaves %.0f %s" % t)
    print("chosen", d["col"].name, d["raf"].name, f"ridge {d['ridge']:.0f}/{d['limit_ridge']:.0f}",
          f"eaves {d['eaves']:.0f}/{d['limit_eaves']:.0f}")
    for k, c in d["checks"].items():
        print(f"  {k}: {c['use']:.2f} [{c['combo']}]", {i: round(v, 2) for i, v in c.items() if i in ('M', 'N', 'L', 'C1')})
    print("alpha_cr", {k: round(v["alpha"], 1) for k, v in d["results"].items()})
    print("defl", {k: (round(a), round(b)) for k, (a, b) in d["defl"].items()})
    print(f"reactions Nmax {r['Nmax']:.0f} Nmin {r['Nmin']:.0f} H {r['Hmax']:.0f}")
    for k in ("floor", "roof"):
        b = r[k]
        print(k, "Msup %.0f Mspan %s V %.0f" % (b["env"]["Msup"], [round(x) for x in b["env"]["Mspan"]], b["env"]["V"]),
              "R", [round(x) for x in b["env"]["R"]], "bars", b["sup"]["n"], b["span"]["n"], "s", b["stirrup"],
              f"VRdmax {b['VRdmax']:.0f} L/d {b['ld']:.1f}/{b['ld_limit']:.1f}")
    print("column", {k: round(v, 2) for k, v in r["column"].items()})
    print("purlin", r["purlin"]); print("post", r["post"]); print("brace", r["brace"])
    print("pads", r["pads"]); print("uplift", r["uplift"], "drift", drift())
