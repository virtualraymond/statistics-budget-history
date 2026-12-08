#!/usr/bin/env python3
"""Python mirror of sbh_step (tools/generate.py) with CFixedPoint arithmetic (5 decimals, truncating toward zero).

  python tools/sbh_sim.py --selftest          6,000 synthetic weeks + invariants
  python tools/sbh_sim.py LOG [LOG ...]       replay `sbh WEEK` / `sbh FAKE` lines (give debug.5.log .. debug.log, oldest first;
                                              duplicates are dropped) and report mismatches in n/w/k/cols/ar/ac/amx/anx/rmx/rnx
Stdlib only. All numbers are raw integers = value * 100000.
"""
import re
import sys
import random
from fractions import Fraction
from decimal import Decimal

SC = 100000
NSLOT = 104


def tdiv(a, b):
    """truncating integer division (toward zero), like the engine's fixed-point divide of two raw values scaled by SC."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def fx_div(a, b):          # a / b, both raw fixed
    return tdiv(a * SC, b)


def fx_mul(a, b):
    return tdiv(a * b, SC)


NICE = sorted({m * 10 ** (k - 1) for k in range(2, 11) for m in (10, 12, 15, 20, 25, 30, 40, 50, 60, 80)} | {10 ** 11})
GAP = 16


def nice(raw):
    for c in NICE:
        if raw <= c * SC:
            return c * SC
    return raw


class Sim:
    def __init__(self, y0_raw=1836 * SC):
        self.y0 = y0_raw
        self.wk = 0
        self.a_r = [0] * NSLOT
        self.a_c = [0] * NSLOT
        self.a_y = [0] * NSLOT
        self.r_r = [0] * NSLOT
        self.r_c = [0] * NSLOT
        self.n = 0
        self.w = 1
        self.sr = 0
        self.sc = 0
        self.k = 0
        self.cols = 0
        self.mx = SC
        self.nx = SC
        self.ylast = 0
        self.yo = 0
        self.cnt = 0
        self.rmx = SC
        self.rnx = SC
        self.ar = 0      # open-column average written this week (sbh_t_ar)
        self.ac = 0
        self.merged = False
        self.colw = self.rcolw = 800 * SC
        self.lr = self.lc = 0
        self.ppm = self.rppm = 190 * 100000 * SC     # pixels per 100,000 for the chart (PLOT_H * 1e6 / max)
        self.npm = self.rnpm = 40 * 100000 * SC      # same for the net strip ((NET_H / 2) * 1e6 / max net)

    # mirrors sbh_step: init (done in __init__), sbh_recent, sbh_open, sbh_close, sbh_stats
    def step(self, R, C):
        self.merged = False
        # sbh_recent
        self.r_r = self.r_r[1:] + [R]
        self.r_c = self.r_c[1:] + [C]
        if self.cnt < NSLOT:
            self.cnt += 1
        # sbh_open
        self.sr += R
        self.sc += C
        self.k += 1
        if self.k == 1:
            x = tdiv(self.wk * SC * 7 * SC, 365 * SC) + self.y0 - 49999    # wk * 7 / 365 + y0 - 0.49999
            self.yo = ((x + SC // 2) // SC) * SC                              # round (half up; the half case cannot occur)
        self.ar = fx_div(self.sr, self.k * SC)
        self.ac = fx_div(self.sc, self.k * SC)
        self.a_r[self.n] = self.ar
        self.a_c[self.n] = self.ac
        self.a_y[self.n] = self.yo
        # sbh_close
        if self.k >= self.w:
            self.n += 1
            self.sr = self.sc = self.k = 0
            if self.n >= NSLOT:
                self.merge()
        # sbh_stats
        self.wk += 1
        self.cols = self.n + (1 if self.k > 0 else 0)
        self.ylast = self.a_y[self.cols - 1]
        self.mx, self.nx = self._maxes(self.a_r, self.a_c)
        self.rmx, self.rnx = self._maxes(self.r_r, self.r_c)
        self.nm, self.nn, self.rnm, self.rnn = nice(self.mx), nice(self.nx), nice(self.rmx), nice(self.rnx)
        self.ppm = fx_div(190 * 100000 * SC, self.nm)
        self.colw = fx_div(800 * SC, self.cols * SC)       # column width in px: CHART_W / columns drawn
        self.rcolw = fx_div(800 * SC, self.cnt * SC)
        self.lr = self.a_r[self.cols - 1]                  # latest drawn column (end-point labels)
        self.lc = self.a_c[self.cols - 1]
        self.npm = fx_div(40 * 100000 * SC, self.nn)
        self.rppm = fx_div(190 * 100000 * SC, self.rnm)
        self.rnpm = fx_div(40 * 100000 * SC, self.rnn)
        self.lry, self.lcy = self._labels(self.lr, self.lc, self.ppm)
        self.rlry, self.rlcy = self._labels(self.r_r[-1], self.r_c[-1], self.rppm)

    @staticmethod
    def _labels(lr, lc, ppm):
        yr = 190 * SC - fx_mul(fx_mul(lr, ppm), 1)
        yc = 190 * SC - fx_mul(fx_mul(lc, ppm), 1)
        d = yr - yc
        if d >= 0:
            if d < GAP * SC:
                h = fx_div(GAP * SC - d, 2 * SC)
                return yr + h, yc - h
        else:
            if -d < GAP * SC:
                h = fx_div(GAP * SC + d, 2 * SC)
                return yr - h, yc + h
        return yr, yc

    def merge(self):
        for j in range(NSLOT // 2):
            self.a_r[j] = fx_div(self.a_r[2 * j] + self.a_r[2 * j + 1], 2 * SC)
            self.a_c[j] = fx_div(self.a_c[2 * j] + self.a_c[2 * j + 1], 2 * SC)
            if j > 0:
                self.a_y[j] = self.a_y[2 * j]
        for j in range(NSLOT // 2, NSLOT):
            self.a_r[j] = self.a_c[j] = self.a_y[j] = 0
        self.n = NSLOT // 2
        self.w *= 2
        self.merged = True

    @staticmethod
    def _maxes(rs, cs):
        mx = SC
        nx = SC
        for r, c in zip(rs, cs):
            mx = max(mx, r, c)
            nx = max(nx, abs(r - c))
        return mx, nx


def gui_height(v, ppm, cap_px):
    """GUI: Min(Max(Multiply(Multiply(v, ppm), 0.00001), 0), cap) in raw fixed point (0.00001 = raw 1; 1e-6 would truncate to 0)."""
    h = fx_mul(fx_mul(v, ppm), 1)
    return min(max(h, 0), cap_px * SC)


def fx(v):
    return int(Decimal(str(v)) * SC)


def rawstr(raw):
    return "%.5f" % (raw / SC)


# ---------------- self test ----------------
def selftest():
    rng = random.Random(20261207)
    start_year, start_month = 1836, 1
    y0 = start_year * SC + int((start_month - 1) * SC / 12)
    s = Sim(y0)
    weeks = []          # exact raw weekly (R, C)
    for t in range(6000):
        base = 80000 + 40000 * (1 + (t % 200) / 100.0)
        R = fx("%.5f" % (base + rng.random() * 5000))
        C = fx("%.5f" % (base * rng.uniform(0.7, 1.4)))
        weeks.append((R, C))
        s.step(R, C)
        wk = s.wk
        assert wk == t + 1
        # width is a power of two
        assert s.w & (s.w - 1) == 0, s.w
        # columns cover contiguous weeks: n * w + k == wk
        assert s.n * s.w + s.k == wk, (t, s.n, s.w, s.k)
        if wk >= NSLOT:
            assert 52 <= s.cols <= NSLOT, (t, s.cols)
        assert 1 <= s.cols <= NSLOT
        # open column average is exact (sum of raw weekly values, one truncating division)
        kk = s.k if s.k > 0 else (s.w // 2 if s.merged else s.w)   # a closed column was just written with the full (pre-merge) width
        open_start = wk - kk
        sr = sum(r for r, _ in weeks[open_start:wk])
        sc = sum(c for _, c in weeks[open_start:wk])
        assert s.ar == fx_div(sr, kk * SC), (t, s.ar, fx_div(sr, kk * SC))
        assert s.ac == fx_div(sc, kk * SC)
        # recent view = last 104 weeks, exactly
        last = weeks[-NSLOT:]
        assert s.cnt == min(wk, NSLOT)
        for i, (r, c) in enumerate(last):
            idx = NSLOT - len(last) + i
            assert s.r_r[idx] == r and s.r_c[idx] == c
        # every so often: all drawn columns equal the mean of the underlying weeks (within truncation)
        if t % 37 == 0 or t > 5990 or s.merged:
            levels = s.w.bit_length()
            tol = (levels + 2) * 2          # raw units (1e-5 each)
            for i in range(s.cols):
                seg = weeks[i * s.w: min((i + 1) * s.w, wk)]
                er = Fraction(sum(r for r, _ in seg), len(seg))
                ec = Fraction(sum(c for _, c in seg), len(seg))
                assert abs(s.a_r[i] - er) <= tol, (t, i, s.a_r[i], float(er))
                assert abs(s.a_c[i] - ec) <= tol, (t, i, s.a_c[i], float(ec))
                x = Fraction(y0) / SC + Fraction(i * s.w * 7, 365)
                if abs(x - round(x)) > Fraction(1, 20000) and abs(x - int(x) - 1) > Fraction(1, 20000):
                    assert s.a_y[i] == (int(x // 1)) * SC, (t, i, s.a_y[i], float(x))
            assert s.ylast == s.a_y[s.cols - 1]
            # slots past the open column are zero
            for i in range(s.cols, NSLOT):
                assert s.a_r[i] == 0 and s.a_c[i] == 0 and s.a_y[i] == 0
            # maxima over all slots
            mx = max([SC] + s.a_r + s.a_c)
            nx = max([SC] + [abs(r - c) for r, c in zip(s.a_r, s.a_c)])
            assert (s.mx, s.nx) == (mx, nx)
            rmx = max([SC] + s.r_r + s.r_c)
            rnx = max([SC] + [abs(r - c) for r, c in zip(s.r_r, s.r_c)])
            assert (s.rmx, s.rnx) == (rmx, rnx)
    # GUI height formula: within 0..H and within 1 px of the exact float for maxima 1e3 .. 1e9
    for e in range(30, 91):
        mxv = fx(str(round(10 ** (e / 10.0), 5)))
        ppm = fx_div(190 * 100000 * SC, mxv)
        npm = fx_div(40 * 100000 * SC, mxv)
        for frac in (0, 0.0001, 0.001, 0.123456, 0.5, 0.77777, 0.99999, 1.0):
            v = fx_mul(mxv, fx("%.5f" % frac))
            h = gui_height(v, ppm, 190)
            assert 0 <= h <= 190 * SC
            assert abs(h / SC - 190 * v / mxv) <= 1.0, (mxv, frac, h / SC, 190 * v / mxv)
            nh = gui_height(v, npm, 40)
            assert abs(nh / SC - 40 * v / mxv) <= 1.0, (mxv, frac, nh / SC)
        assert gui_height(-mxv, ppm, 190) == 0 and gui_height(2 * mxv, ppm, 190) == 190 * SC
    # ppm from the simulator stays consistent with the maxima
    assert s.ppm == fx_div(190 * 100000 * SC, s.nm) and s.rppm == fx_div(190 * 100000 * SC, s.rnm) and s.npm == fx_div(40 * 100000 * SC, s.nn)
    assert s.nm >= s.mx and s.nn >= s.nx and s.rnm >= s.rmx and s.rnn >= s.rnx
    for raw in (SC, 99 * SC, 100 * SC, 100 * SC + 1, 119 * SC, 5 * 10 ** 8 * SC, 10 ** 9 * SC):
        n = nice(raw)
        assert n >= raw and (n // SC) in NICE or n == raw
    # end labels at least 16 px apart (truncation slack 4 raw units), in both views
    assert abs(s.lry - s.lcy) >= GAP * SC - 4 and abs(s.rlry - s.rlcy) >= GAP * SC - 4
    for a, b in ((100, 100), (100, 101), (150, 100), (100, 150), (100, 118), (180, 20)):
        y1, y2 = Sim._labels(a * SC, b * SC, 190 * 100000 * SC // (200 * SC) * 1)
        assert abs(y1 - y2) >= GAP * SC - 4, (a, b, y1, y2)
    # columns fill the chart: width * columns is CHART_W within truncation (< 1e-5 px per column)
    assert abs(s.colw * s.cols - 800 * SC) <= s.cols and abs(s.rcolw * s.cnt - 800 * SC) <= s.cnt
    assert s.lr == s.a_r[s.cols - 1] and s.lc == s.a_c[s.cols - 1]
    # the dev fake loop formula (R = 100000 + (i * 37 mod 5000), C = R * 0.9, every 50th week R * 1.4)
    f = Sim()
    for i in range(1, 601):
        R = (100000 + (i * 37) % 5000) * SC
        C = fx_mul(R, fx("1.4")) if i % 50 == 0 else fx_mul(R, fx("0.9"))
        f.step(R, C)
    assert f.wk == 600 and f.n * f.w + f.k == 600
    print("selftest OK: 6000 weeks (w=%d n=%d k=%d cols=%d), fake600 (w=%d n=%d k=%d cols=%d)" % (s.w, s.n, s.k, s.cols, f.w, f.n, f.k, f.cols))


# ---------------- replay ----------------
LINE = re.compile(r"sbh (WEEK|FAKE) d=(.*?) R=(\S+) C=(\S+) wk=(\d+) n=(\d+) w=(\d+) k=(\d+) cols=(\d+) ar=(\S+) ac=(\S+) amx=(\S+) anx=(\S+) rmx=(\S+) rnx=(\S+)")
START = re.compile(r"sbh START d=(.*?) y0=(\S+)")


def replay(paths):
    seen = set()
    events = []
    for p in paths:
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            for ln in f:
                m = START.search(ln)
                if m:
                    key = ("S", m.group(1), m.group(2))
                    if key not in seen:
                        seen.add(key)
                        events.append(("S", m))
                    continue
                m = LINE.search(ln)
                if m:
                    key = (m.group(1), m.group(2), m.group(5), m.group(3))
                    if key not in seen:
                        seen.add(key)
                        events.append(("L", m))
    sim = None
    checked = bad = 0
    for kind, m in events:
        if kind == "S":
            sim = Sim(fx(m.group(2)))
            continue
        tag, d, R, C, wk, n, w, k, cols, ar, ac, amx, anx, rmx, rnx = m.groups()
        wk, n, w, k, cols = int(wk), int(n), int(w), int(k), int(cols)
        if wk == 1 and (sim is None or sim.wk != 0):
            sim = Sim()
        if sim is None or sim.wk != wk - 1:
            print("skip %s %s wk=%d (log does not continue from the previous week)" % (tag, d, wk))
            sim = None
            continue
        sim.step(fx(R), fx(C))
        checked += 1
        got = dict(n=sim.n, w=sim.w, k=sim.k, cols=sim.cols)
        want = dict(n=n, w=w, k=k, cols=cols)
        problems = [x for x in got if got[x] != want[x]]
        for name, g, lg in (("ar", sim.ar, ar), ("ac", sim.ac, ac), ("amx", sim.mx, amx), ("anx", sim.nx, anx), ("rmx", sim.rmx, rmx), ("rnx", sim.rnx, rnx)):
            if abs(g - fx(lg)) > 200:       # 0.002: the log prints 4 decimals, the game computes with 5
                problems.append(name)
        if problems:
            bad += 1
            print("MISMATCH %s %s wk=%d %s: sim %s log %s" % (tag, d, wk, problems, got, want))
    print("replayed %d weeks, %d mismatches" % (checked, bad))
    pbad = pairs_check(events)
    return 1 if (bad or pbad) else 0


def pairs_check(events):
    """Week-to-week check that needs no START line (logs rotate after a few minutes at speed):
    counters advance correctly and the open-column average is the running mean of R and C."""
    prev = None
    checked = bad = 0
    for kind, m in events:
        if kind != "L":
            prev = None
            continue
        tag, d, R, C, wk, n, w, k, cols, ar, ac, amx, anx, rmx, rnx = m.groups()
        cur = dict(wk=int(wk), n=int(n), w=int(w), k=int(k), cols=int(cols), R=float(R), C=float(C), ar=float(ar), ac=float(ac),
                   rmx=float(rmx), d=d)
        if prev and cur["wk"] == prev["wk"] + 1:
            checked += 1
            probs = []
            merged = cur["w"] == prev["w"] * 2
            if cur["w"] not in (prev["w"], prev["w"] * 2):
                probs.append("w")
            pk = prev["k"]
            if cur["k"] == 0:          # the week closed the column
                if pk != cur["w"] - 1 and not merged:
                    probs.append("k")
                if not merged and cur["n"] != prev["n"] + 1:
                    probs.append("n")
            elif cur["k"] != pk + 1:
                probs.append("k")
            exp_r = (prev["ar"] * pk + cur["R"]) / (pk + 1)
            exp_c = (prev["ac"] * pk + cur["C"]) / (pk + 1)
            if abs(exp_r - cur["ar"]) > 0.01 or abs(exp_c - cur["ac"]) > 0.01:
                probs.append("ar/ac")
            if cur["cols"] != cur["n"] + (1 if cur["k"] > 0 else 0):
                probs.append("cols")
            if cur["rmx"] + 0.01 < max(cur["R"], cur["C"]):
                probs.append("rmx")
            if probs:
                bad += 1
                print("PAIR MISMATCH %s wk=%d %s" % (cur["d"], cur["wk"], probs))
        prev = cur
    print("week-to-week checks: %d pairs, %d mismatches" % (checked, bad))
    return bad


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--selftest"]:
        selftest()
    elif args:
        sys.exit(replay(args))
    else:
        print(__doc__)
