#!/usr/bin/env python3
"""Statistics: Budget History generator. The only hand-written source for mod files (besides README/CLAUDE.md).
Writes every generated file in place, only when its content changed (hot reload: never delete/recreate).

Usage: python tools\\generate.py [--target DIR] [--prod] [--dev]
  --target DIR   output root (default: repo root containing tools/)
  --prod         omit every debug_log line and the dev (TEST ONLY) scripted GUIs / effects
  --dev          (not with --prod) also draw the two TEST ONLY buttons in the journal entry (each needs two clicks).
                 Since v0.4.7 they are hidden by default, because the main build is the one played on the real save.
                 Their effects and scripted GUIs are always defined in the main build, so switching --dev on or off
                 only changes GUI and localization files (hot reloads).
"""
import os, sys, json

BUILD = "v0.4.7 10:59"   # edit by hand on every change: "v<version> HH:MM" Pacific time
STYLE = "A"   # "A" = thin lines + guide lines + filled net strip; "B" = A plus a 28%-alpha gold fill under the revenue line
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_a = sys.argv[1:]
def _opt(name, has_val=True):
    if name in _a:
        i = _a.index(name)
        if has_val:
            v = _a[i + 1]
            del _a[i:i + 2]
            return v
        del _a[i]
        return True
    return None
TARGET = _opt("--target") or REPO
PROD = bool(_opt("--prod", False))
DEV = bool(_opt("--dev", False))
if DEV and PROD:
    sys.exit("--dev cannot be combined with --prod")
if _a:
    sys.exit("unknown arguments: %s" % _a)

NSLOT = 104          # columns per view / slots per variable family
PLOT_H = 190         # main chart height (px)
NET_H = 80           # net strip height (px), zero line in the middle
CHART_W = 800        # chart width (px); column width = CHART_W / columns drawn, computed in script
BOM = "﻿"
D = "[TimeKeeper.GetCurrentDate.GetString]"
MOD_ID = "raymond.statistics_budget_history"
STATS_WORKSHOP_ID = "3429587193"

def V(name, fmt="|0"):
    """loc-style variable read usable in debug_log (same form as Trade Lab: THIS.GetCountry.MakeScope.Var)."""
    return "[THIS.GetCountry.MakeScope.Var('%s').GetValue%s]" % (name, fmt)

class Out:
    def __init__(self):
        self.s = []
        self.d = 0
    def l(self, t):
        if PROD and "debug_log" in t:
            return
        self.s.append("\t" * self.d + t)
    def o(self, t):
        self.l(t + " = {")
        self.d += 1
    def c(self):
        self.d -= 1
        self.l("}")
    def text(self):
        assert self.d == 0, self.d
        return "\n".join(self.s) + "\n"

def sv(name, value):
    return "set_variable = { name = %s value = %s }" % (name, value)

def cv(name, add):
    return "change_variable = { name = %s add = %s }" % (name, add)

files = {}
RAW = {".metadata/metadata.json"}      # written without BOM

# ---------------- names ----------------
def A(kind, i): return "sbh_a_%s_%d" % (kind, i)      # kind r c y
def R(kind, i): return "sbh_r_%s_%d" % (kind, i)      # kind r c
ALL_SLOT_VARS = ([A(k, i) for k in "rcy" for i in range(NSLOT)] + [R(k, i) for k in "rc" for i in range(NSLOT)])
assert len(ALL_SLOT_VARS) == 520
NBITS = 6
META_VARS = ["sbh_wb%d" % k for k in range(NBITS)] + ["sbh_a_n", "sbh_a_w", "sbh_a_sr", "sbh_a_sc", "sbh_a_k", "sbh_a_cols", "sbh_a_mx", "sbh_a_nx", "sbh_a_ylast",
             "sbh_a_nm", "sbh_a_nn", "sbh_r_nm", "sbh_r_nn", "sbh_a_lry", "sbh_a_lcy", "sbh_r_lry", "sbh_r_lcy", "sbh_t_yr", "sbh_t_yc", "sbh_t_s",
             "sbh_a_colw", "sbh_r_colw", "sbh_a_lr", "sbh_a_lc", "sbh_a_ppm", "sbh_r_ppm", "sbh_a_npm", "sbh_r_npm", "sbh_a_yo", "sbh_r_cnt", "sbh_r_mx", "sbh_r_nx", "sbh_wk", "sbh_y0",
             "sbh_in_r", "sbh_in_c", "sbh_t_ar", "sbh_t_ac", "sbh_t_d", "sbh_t_ix"]

# ---------------- metadata ----------------
files[".metadata/metadata.json"] = json.dumps({
    "name": "Statistics: Budget History", "id": MOD_ID, "version": BUILD.split()[0].lstrip("v"),
    "supported_game_version": "1.15.*",
    "short_description": "Adds a Budget History window (weekly revenue, cost and net, kept for the whole game) to the Statistics mod.",
    "tags": ["Utilities"],
    "relationships": [
        {"rel_type": "load_after", "id": STATS_WORKSHOP_ID, "display_name": "Statistics", "resource_type": "mod"}],
    "game_custom_data": {"multiplayer_synchronized": True}}, indent=2) + "\n"

# ---------------- journal entry ----------------
# Key set copied from Trade Lab's je_tl_lab (generated mod, runs in game) and vanilla journal entries; icon exists in the game folder.
files["common/journal_entries/sbh_journal.txt"] = """je_sbh_history = {
	icon = "gfx/interface/icons/event_icons/event_trade.dds"
	group = je_group_internal_affairs
	transferable = no
	can_revolution_inherit = no
	activation_description = {
		always = yes
	}
	possible = {
		is_player = yes
	}
	weight = 100
	should_be_pinned_by_default_uninvolved_or_context = yes
	on_weekly_pulse = {
		effect = {
			if = {
				limit = { is_player = yes }
				sbh_week = yes
			}
		}
	}
	widget = {
		gui = "gui/sbh_widgets.gui"
		name = "sbh_panel"
		container = "custom_widget_container_4"
	}
}
"""

# ---------------- scripted effects ----------------
def tree(w, var, lo, hi, leaf):
    """binary if/else tree on country variable `var`, leaf(w, index) for every index in lo..hi."""
    if lo == hi:
        leaf(w, lo)
        return
    mid = (lo + hi + 1) // 2
    w.o("if")
    w.l("limit = { var:%s < %d }" % (var, mid))
    tree(w, var, lo, mid - 1, leaf)
    w.c()
    w.o("else")
    tree(w, var, mid, hi, leaf)
    w.c()

PAIRS = [(y, m) for y in range(1836, 2000) for m in range(1, 13)]
def y0_of(p):
    y, m = PAIRS[p]
    return "%d.%05d" % (y, int((m - 1) * 100000 / 12))    # truncated to 5 decimals like CFixedPoint

# nice scale tops: {1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10} x 10^k, k = 2..10 (100 .. 1e11)
NICE = sorted({m * 10 ** (k - 1) for k in range(2, 11) for m in (10, 12, 15, 20, 25, 30, 40, 50, 60, 80)} | {10 ** 11})
NICE_GAP = 16        # minimum distance in px between the two end labels

def fx_init():
    w = Out()
    w.o("sbh_init")
    for n in ALL_SLOT_VARS:
        w.l(sv(n, 0))
    for n in META_VARS:
        w.l(sv(n, 0))
    w.l(sv("sbh_a_w", 1))
    for n in ("sbh_a_mx", "sbh_a_nx", "sbh_r_mx", "sbh_r_nx"):
        w.l(sv(n, 1))
    for n in ("sbh_a_colw", "sbh_r_colw"):
        w.l(sv(n, CHART_W))
    for n in ("sbh_a_nm", "sbh_a_nn", "sbh_r_nm", "sbh_r_nn"):
        w.l(sv(n, NICE[0]))
    for n in ("sbh_a_ppm", "sbh_r_ppm"):
        w.l(sv(n, PLOT_H * 100000 // NICE[0]))          # pixels per 100,000 for the smallest nice scale
    for n in ("sbh_a_npm", "sbh_r_npm"):
        w.l(sv(n, NET_H // 2 * 100000 // NICE[0]))
    # y0 = year + (month - 1) / 12 by binary search over (year, month) pairs 1836.1 .. 1999.12 using game_date
    def search(lo, hi):
        if lo == hi:
            w.l(sv("sbh_y0", y0_of(lo)))
            return
        mid = (lo + hi + 1) // 2
        y, m = PAIRS[mid]
        w.o("if")
        w.l("limit = { game_date >= %d.%d.1 }" % (y, m))
        search(mid, hi)
        w.c()
        w.o("else")
        search(lo, mid - 1)
        w.c()
    search(0, len(PAIRS) - 1)
    w.l(sv("sbh_wk", 0))
    w.l('debug_log = "sbh START d=%s y0=%s"' % (D, V("sbh_y0", "|4")))
    w.c()
    return w.text()

def fx_recent():
    w = Out()
    w.o("sbh_recent")
    for i in range(NSLOT - 1):
        w.l(sv(R("r", i), "var:" + R("r", i + 1)))
        w.l(sv(R("c", i), "var:" + R("c", i + 1)))
    w.l(sv(R("r", NSLOT - 1), "var:sbh_in_r"))
    w.l(sv(R("c", NSLOT - 1), "var:sbh_in_c"))
    w.o("if")
    w.l("limit = { var:sbh_r_cnt < %d }" % NSLOT)
    w.l(cv("sbh_r_cnt", 1))
    w.c()
    w.c()
    return w.text()

def fx_open():
    """c. open column: sums, year at k == 1, average written to slot n (index tree)."""
    w = Out()
    w.o("sbh_open")
    w.l(cv("sbh_a_sr", "var:sbh_in_r"))
    w.l(cv("sbh_a_sc", "var:sbh_in_c"))
    w.l(cv("sbh_a_k", 1))
    w.o("if")
    w.l("limit = { var:sbh_a_k = 1 }")
    # floor(y0 + wk * 7 / 365) as round(x - 0.49999) (no floor operator found; V3 has no leap years)
    w.l("set_variable = { name = sbh_a_yo value = { value = var:sbh_wk multiply = 7 divide = 365 add = var:sbh_y0 subtract = 0.49999 round = yes } }")
    w.c()
    w.l("set_variable = { name = sbh_t_ar value = { value = var:sbh_a_sr divide = var:sbh_a_k } }")
    w.l("set_variable = { name = sbh_t_ac value = { value = var:sbh_a_sc divide = var:sbh_a_k } }")
    def leaf(w2, i):
        w2.l(sv(A("r", i), "var:sbh_t_ar"))
        w2.l(sv(A("c", i), "var:sbh_t_ac"))
        w2.l(sv(A("y", i), "var:sbh_a_yo"))
    tree(w, "sbh_a_n", 0, NSLOT - 1, leaf)
    w.c()
    return w.text()

def fx_merge():
    w = Out()
    w.o("sbh_merge")
    for j in range(NSLOT // 2):
        w.l("set_variable = { name = %s value = { value = var:%s add = var:%s divide = 2 } }" % (A("r", j), A("r", 2 * j), A("r", 2 * j + 1)))
        w.l("set_variable = { name = %s value = { value = var:%s add = var:%s divide = 2 } }" % (A("c", j), A("c", 2 * j), A("c", 2 * j + 1)))
        if j > 0:
            w.l(sv(A("y", j), "var:" + A("y", 2 * j)))
    for j in range(NSLOT // 2, NSLOT):
        for k in "rcy":
            w.l(sv(A(k, j), 0))
    w.l(sv("sbh_a_n", NSLOT // 2))
    w.l("set_variable = { name = sbh_a_w value = { value = var:sbh_a_w multiply = 2 } }")
    w.l('debug_log = "sbh MERGE d=%s w=%s n=%s"' % (D, V("sbh_a_w"), V("sbh_a_n")))
    w.c()
    return w.text()

def fx_close():
    w = Out()
    w.o("sbh_close")
    w.o("if")
    w.l("limit = { var:sbh_a_k >= var:sbh_a_w }")
    w.l(cv("sbh_a_n", 1))
    for n in ("sbh_a_sr", "sbh_a_sc", "sbh_a_k"):
        w.l(sv(n, 0))
    w.o("if")
    w.l("limit = { var:sbh_a_n >= %d }" % NSLOT)
    w.l("sbh_merge = yes")
    w.c()
    w.c()
    w.c()
    return w.text()

def fx_stats():
    """e. columns to draw, last year, maxima of both views (generated straight-line compares)."""
    w = Out()
    w.o("sbh_stats")
    w.l(cv("sbh_wk", 1))
    w.l(sv("sbh_a_cols", "var:sbh_a_n"))
    w.o("if")
    w.l("limit = { var:sbh_a_k > 0 }")
    w.l(cv("sbh_a_cols", 1))
    w.c()
    w.l("set_variable = { name = sbh_t_ix value = { value = var:sbh_a_cols subtract = 1 } }")
    def last_leaf(w2, i):
        w2.l(sv("sbh_a_ylast", "var:" + A("y", i)))
        w2.l(sv("sbh_a_lr", "var:" + A("r", i)))        # latest drawn column's values (the end point labels)
        w2.l(sv("sbh_a_lc", "var:" + A("c", i)))
    tree(w, "sbh_t_ix", 0, NSLOT - 1, last_leaf)
    for fn, mx, nx in ((A, "sbh_a_mx", "sbh_a_nx"), (R, "sbh_r_mx", "sbh_r_nx")):
        w.l(sv(mx, 1))
        w.l(sv(nx, 1))
        for i in range(NSLOT):
            for k in "rc":
                w.o("if")
                w.l("limit = { var:%s > var:%s }" % (fn(k, i), mx))
                w.l(sv(mx, "var:" + fn(k, i)))
                w.c()
            w.l("set_variable = { name = sbh_t_d value = { value = var:%s subtract = var:%s abs = yes } }" % (fn("r", i), fn("c", i)))
            w.o("if")
            w.l("limit = { var:sbh_t_d > var:%s }" % nx)
            w.l(sv(nx, "var:sbh_t_d"))
            w.c()
    # column widths in pixels so that the drawn columns fill CHART_W exactly (the GUI has no division)
    w.l("set_variable = { name = sbh_a_colw value = { value = %d divide = var:sbh_a_cols } }" % CHART_W)
    w.l("set_variable = { name = sbh_r_colw value = { value = %d divide = var:sbh_r_cnt } }" % CHART_W)
    # pixels per 100,000 is not representable in CFixedPoint, 1e-5 is the smallest step): ppm = PLOT_H * 1e5 / max, npm = (NET_H / 2) * 1e5 / max net
    # nice scale tops: the smallest candidate >= the maximum (generated comparison chain); the scale never clips (nice >= max)
    for src, dst in (("a_mx", "a_nm"), ("a_nx", "a_nn"), ("r_mx", "r_nm"), ("r_nx", "r_nn")):
        for j, cnd in enumerate(NICE):
            w.o("if" if j == 0 else "else_if")
            w.l("limit = { var:sbh_%s <= %d }" % (src, cnd))
            w.l(sv("sbh_" + dst, cnd))
            w.c()
        w.o("else")
        w.l(sv("sbh_" + dst, "var:sbh_" + src))
        w.c()
    for pre in ("a", "r"):
        w.l("set_variable = { name = sbh_%s_ppm value = { value = %d divide = var:sbh_%s_nm } }" % (pre, PLOT_H * 100000, pre))
        w.l("set_variable = { name = sbh_%s_npm value = { value = %d divide = var:sbh_%s_nn } }" % (pre, NET_H // 2 * 100000, pre))
    # end labels: y (px from the top of the plot) of the latest revenue / cost label, pushed apart to at least NICE_GAP px
    for pre, lr, lc in (("a", "sbh_a_lr", "sbh_a_lc"), ("r", "sbh_r_r_103", "sbh_r_c_103")):
        for nm, src, out in (("yr", lr, "lry"), ("yc", lc, "lcy")):
            w.l("set_variable = { name = sbh_t_%s value = { value = var:%s multiply = var:sbh_%s_ppm } }" % (nm, src, pre))
            w.l("set_variable = { name = sbh_t_%s value = { value = var:sbh_t_%s multiply = 0.00001 } }" % (nm, nm))
            w.l("set_variable = { name = sbh_t_%s value = { value = %d subtract = var:sbh_t_%s } }" % (nm, PLOT_H, nm))
        w.l("set_variable = { name = sbh_%s_lry value = var:sbh_t_yr }" % pre)
        w.l("set_variable = { name = sbh_%s_lcy value = var:sbh_t_yc }" % pre)
        w.l("set_variable = { name = sbh_t_s value = { value = var:sbh_t_yr subtract = var:sbh_t_yc } }")
        w.o("if")
        w.l("limit = { var:sbh_t_s >= 0 }")        # revenue label is the lower one: it moves down, cost up
        w.o("if")
        w.l("limit = { var:sbh_t_s < %d }" % NICE_GAP)
        w.l("set_variable = { name = sbh_t_s value = { value = %d subtract = var:sbh_t_s divide = 2 } }" % NICE_GAP)
        w.l("change_variable = { name = sbh_%s_lry add = var:sbh_t_s }" % pre)
        w.l("change_variable = { name = sbh_%s_lcy subtract = var:sbh_t_s }" % pre)
        w.c()
        w.c()
        w.o("else")
        w.l("set_variable = { name = sbh_t_s value = { value = 0 subtract = var:sbh_t_s } }")
        w.o("if")
        w.l("limit = { var:sbh_t_s < %d }" % NICE_GAP)
        w.l("set_variable = { name = sbh_t_s value = { value = %d subtract = var:sbh_t_s divide = 2 } }" % NICE_GAP)
        w.l("change_variable = { name = sbh_%s_lry subtract = var:sbh_t_s }" % pre)
        w.l("change_variable = { name = sbh_%s_lcy add = var:sbh_t_s }" % pre)
        w.c()
        w.c()
    w.c()
    return w.text()

def fx_step():
    w = Out()
    w.o("sbh_step")
    w.o("if")
    w.l("limit = { NOT = { has_variable = sbh_wk } }")
    w.l("sbh_init = yes")
    w.c()
    w.l("sbh_recent = yes")
    w.l("sbh_open = yes")
    w.l("sbh_close = yes")
    w.l("sbh_stats = yes")
    w.c()
    return w.text()

def log_line(tag):
    # n / k are read after the step (n may already include the merge); ar / ac = open-column average written this week
    return ('debug_log = "sbh %s d=%s R=%s C=%s wk=%s n=%s w=%s k=%s cols=%s ar=%s ac=%s amx=%s anx=%s rmx=%s rnx=%s"' % (
        tag, D, V("sbh_in_r", "|4"), V("sbh_in_c", "|4"), V("sbh_wk"), V("sbh_a_n"), V("sbh_a_w"), V("sbh_a_k"), V("sbh_a_cols"),
        V("sbh_t_ar", "|4"), V("sbh_t_ac", "|4"), V("sbh_a_mx", "|4"), V("sbh_a_nx", "|4"), V("sbh_r_mx", "|4"), V("sbh_r_nx", "|4")))

def fx_week():
    w = Out()
    w.o("sbh_week")
    # R and C go into country variables (not local variables) so nested effects certainly see them.
    # fixed_income / fixed_expenses = the budget totals minus the Investment Pool Transfer, which the game counts in
    # both income and construction cost (verified in game v0.3.3: total - fixed = panel transfer on both sides).
    w.l("set_variable = { name = sbh_in_r value = fixed_income }")
    w.l("set_variable = { name = sbh_in_c value = fixed_expenses }")
    w.l("sbh_step = yes")
    # v0.4.3: 6-bit week counter sbh_wb0..5 (binary add 1) for the GUI re-layout token
    def bump(k):
        if k == NBITS:
            return
        w.o("if")
        w.l("limit = { has_variable = sbh_wb%d var:sbh_wb%d > 0 }" % (k, k))   # unset in saves from before v0.4.3
        w.l(sv("sbh_wb%d" % k, 0))
        bump(k + 1)
        w.c()
        w.o("else")
        w.l(sv("sbh_wb%d" % k, 1))
        w.c()
    bump(0)
    w.l(log_line("WEEK"))
    w.c()
    return w.text()

def fx_fake():
    w = Out()
    w.o("sbh_fake_run")
    w.l(sv("sbh_f_i", 0))
    w.o("while")
    w.l("count = 600")
    w.l(cv("sbh_f_i", 1))
    w.l("set_variable = { name = sbh_in_r value = { value = var:sbh_f_i multiply = 37 modulo = 5000 add = 100000 } }")
    w.l("set_variable = { name = sbh_in_c value = { value = var:sbh_in_r multiply = 0.9 } }")
    w.l("set_variable = { name = sbh_f_t value = { value = var:sbh_f_i modulo = 50 } }")
    w.o("if")
    w.l("limit = { var:sbh_f_t = 0 }")
    w.l("set_variable = { name = sbh_in_c value = { value = var:sbh_in_r multiply = 1.4 } }")
    w.c()
    w.l("sbh_step = yes")
    w.l(log_line("FAKE"))
    w.c()
    w.l("remove_variable = sbh_f_i")
    w.l("remove_variable = sbh_f_t")
    w.c()
    return w.text()

def fx_reset():
    w = Out()
    w.o("sbh_reset_all")
    w.o("if")
    w.l("limit = { has_variable = sbh_wk }")
    for n in ALL_SLOT_VARS + META_VARS:
        w.l("remove_variable = %s" % n)
    w.c()
    w.c()
    return w.text()

fx = ("# Statistics: Budget History effects (generated by tools/generate.py - do not edit by hand). root = player country.\n\n"
      + fx_init() + "\n" + fx_recent() + "\n" + fx_open() + "\n" + fx_merge() + "\n" + fx_close() + "\n" + fx_stats() + "\n"
      + fx_step() + "\n" + fx_week() + "\n")
if not PROD:
    fx += "\n" + fx_fake() + "\n" + fx_reset() + "\n"
RESERVED_FX = ["sbh_fx%02d" % i for i in range(1, 11)]
fx += "\n# Reserved spare effects (new names need a game restart; fill a body later so fixes hot reload)\n"
fx += "".join("%s = {\n}\n" % n for n in RESERVED_FX)
files["common/scripted_effects/sbh_effects.txt"] = fx

RESERVED_TR = ["sbh_trx%02d" % i for i in range(1, 6)]
files["common/scripted_triggers/sbh_triggers.txt"] = (
    "# Statistics: Budget History triggers (generated). Reserved spare triggers.\n\n" +
    "".join("%s = {\n\talways = no\n}\n" % n for n in RESERVED_TR))

# ---------------- scripted GUIs ----------------
sg = """sbh_boot = {
	scope = country
	is_shown = { NOT = { has_variable = sbh_booted } }
	effect = {
		set_variable = { name = sbh_booted value = 1 }
		if = {
			limit = { NOT = { has_journal_entry = je_sbh_history } }
			add_journal_entry = { type = je_sbh_history }
		}
	}
}
"""
DEV_ASK = ("fake", "reset")
if not PROD:
    sg += """
sbh_dev_fake600 = {
	scope = country
	is_valid = { has_variable = sbh_ask_fake }
	effect = {
		remove_variable = sbh_ask_fake
		sbh_fake_run = yes
	}
}

sbh_dev_reset = {
	scope = country
	is_valid = { has_variable = sbh_ask_reset }
	effect = {
		remove_variable = sbh_ask_reset
		sbh_reset_all = yes
	}
}
"""
    # v0.4.7: the two TEST ONLY buttons need two clicks (same pattern as Subject Buyout's zwbo_bask / zwbo_barm / zwbo_bunask):
    # the first click sets sbh_ask_<x> (days = 60 is only a backstop), the button then reads "Click again ..." and runs the
    # scripted GUI above; a hidden worker in the launcher window removes sbh_ask_<x> after 4 seconds.
    for _x in DEV_ASK:
        _other = [o for o in DEV_ASK if o != _x][0]
        sg += """
sbh_dev_ask_%(x)s = {
	scope = country
	effect = {
		remove_variable = sbh_ask_%(o)s
		set_variable = { name = sbh_ask_%(x)s value = 1 days = 60 }
	}
}

sbh_dev_unask_%(x)s = {
	scope = country
	effect = {
		remove_variable = sbh_ask_%(x)s
	}
}
""" % dict(x=_x, o=_other)
# v0.4.6: one-off clean-up for saves that recorded weeks before v0.4.0. Those weeks counted the Investment Pool Transfer in
# both revenue and cost (total_income / total_expenses). Only those saves carry the main-only probe variables sbh_p_* (v0.3.2-0.3.4,
# never removed by v0.4.0), which date the switch to early 1875 (about week 2036-2046 after the 1836 start).
# The All-time columns holding weeks 0 .. POOL_WEEKS-1 are dropped and the rest move left; then the probe variables are removed,
# so it runs once. Started by a hidden worker in the launcher (same pattern as sbh_boot): no scripted_effects change.
POOL_WEEKS = 2048          # first week of the first column that holds only weeks after the switch (columns start at multiples of w)
POOL_VARS = ["sbh_p_fi", "sbh_p_fe", "sbh_p_g", "sbh_p_n", "sbh_p_o"]
def sg_poolfix():
    w = Out()
    w.o("sbh_poolfix")
    w.l("scope = country")
    w.l("is_shown = { has_variable = sbh_p_fi has_variable = sbh_wk }")
    w.o("effect")
    # a save that holds week 2047 has w = 32 (weeks 1664 .. 3327) or w = 64 (weeks 3328 .. 6655); the game ends near week 5220
    for j, wd in enumerate((32, 64)):
        drop = POOL_WEEKS // wd
        w.o("if" if j == 0 else "else_if")
        w.l("limit = { has_variable = sbh_p_fi has_variable = sbh_a_w var:sbh_a_w = %d var:sbh_a_n > %d }" % (wd, drop))
        for i in range(NSLOT - drop):
            for k in "rcy":
                w.l(sv(A(k, i), "var:" + A(k, i + drop)))
        for i in range(NSLOT - drop, NSLOT):
            for k in "rcy":
                w.l(sv(A(k, i), 0))
        for n in ("sbh_a_n", "sbh_a_cols", "sbh_t_ix"):
            w.l("change_variable = { name = %s subtract = %d }" % (n, drop))
        w.l("set_variable = { name = sbh_a_colw value = { value = %d divide = var:sbh_a_cols } }" % CHART_W)
        w.l(sv("sbh_pool_drop", drop))
        for n in POOL_VARS:
            w.l("remove_variable = %s" % n)
        w.l('debug_log = "sbh POOLFIX d=%s w=%s dropped=%s n=%s cols=%s y0col=%s"' % (
            D, V("sbh_a_w"), V("sbh_pool_drop"), V("sbh_a_n"), V("sbh_a_cols"), V(A("y", 0))))
        w.c()
    w.c()
    w.c()
    return w.text()
sg = sg_poolfix() + chr(10) + sg
files["common/scripted_guis/sbh_sguis.txt"] = sg

# ---------------- scripted widgets registration ----------------
files["gui/scripted_widgets/sbh_gui.txt"] = "gui/sbh_window.gui = sbh_window\ngui/sbh_button.gui = sbh_button\n"

# ---------------- GUI helpers ----------------
def PV(name):
    return "GetPlayer.MakeScope.Var('%s').GetValue" % name
REC = "GetVariableSystem.HasValue('sbh_view', 'rec')"
# v0.4.5: the chart is built twice, once per view (VIEW = "a" all time / "r" last 2 years), and each copy only shows in its
# own view, so switching views never asks a piece to take a new size (the game did not redo sizes on a switch).
VIEW = None
def SEL(a_name, r_name):
    if VIEW == "a":
        return PV(a_name)
    if VIEW == "r":
        return PV(r_name)
    return "Select_CFixedPoint(%s, %s, %s)" % (REC, PV(r_name), PV(a_name))
def cf(n):
    return "'(CFixedPoint)%d'" % n
def vis_all(i):
    return "And(Not(%s), GreaterThan_CFixedPoint(%s, %s))" % (REC, PV("sbh_a_cols"), cf(i))
def vis_rec(i):
    return "And(%s, GreaterThan_CFixedPoint(%s, %s))" % (REC, PV("sbh_r_cnt"), cf(NSLOT - 1 - i))
def vis_col(i):
    if VIEW == "a":
        return vis_all(i)
    if VIEW == "r":
        return vis_rec(i)
    return "Or(%s, %s)" % (vis_all(i), vis_rec(i))

GOLD = "{ 0.88 0.65 0.23 1 }"
RED = "{ 0.88 0.33 0.25 1 }"
GREEN = "{ 0.31 0.68 0.43 0.85 }"
RED_NET = "{ 0.76 0.28 0.23 0.85 }"
GOLD_FILL = "{ 0.88 0.65 0.23 0.28 }"
DOT_TEX = "gfx/interface/backgrounds/white.dds"      # circle_bg_simple.dds was not verified to be a solid tintable disc; a solid white square is proven
TEAL = "{ 0.25 0.33 0.34 0.78 }"
WHITE_TEX = "gfx/interface/backgrounds/white.dds"
TRANSP_TEX = "gfx/interface/icons/generic_icons/transparent.dds"
BAD_TEX = "gfx/interface/progressbar/progressbar_bad.dds"
WHITEBAR_TEX = "gfx/interface/progressbar/progressbar_white.dds"

CH_X, CH_Y, CH_H = 100, 150, 190       # main chart origin and height
NET_Y, NET_H = 350, 80                  # net strip (zero line in the middle)

def cfx(x):
    return "'(CFixedPoint)%s'" % x

def mn(a, b): return "Min_CFixedPoint(%s, %s)" % (a, b)
def mxf(a, b): return "Max_CFixedPoint(%s, %s)" % (a, b)
def sub(a, b): return "Subtract_CFixedPoint(%s, %s)" % (a, b)
def clamp(x, hi): return mn(mxf(x, cfx(0)), cfx(hi))
def flr(x): return mxf(x, cfx("0.01"))          # a spacer never gets height 0 (max_height = 0 is unproven)
def raw_h(v, ppm):
    # v * ppm first (<= PLOT_H * 1e5), then * 0.00001 (1e-6 would truncate to 0)
    return "Multiply_CFixedPoint(Multiply_CFixedPoint(%s, %s), %s)" % (v, ppm, cfx("0.00001"))
def abs_diff(a, b): return mxf(sub(a, b), sub(b, a))

def PPM(): return SEL("sbh_a_ppm", "sbh_r_ppm")
def NPM(): return SEL("sbh_a_npm", "sbh_r_npm")
def COLW(): return SEL("sbh_a_colw", "sbh_r_colw")
CW_MAX = 800

def lvl(v):          # chart height of a money value, 0..PLOT_H
    return clamp(raw_h(v, PPM()), PLOT_H)

# v0.4.1: the game lays an empty textbox out once, when it is first shown, and does not redo it when only its bound
# max_height / max_width change (seen in game: after the scale went from 400K to 800K the closed columns kept their old
# heights, and after a merge the old widths). A textbox is laid out again when its text changes, so every sized piece
# carries this text: it changes every week and on every view switch. The text itself is hidden with alpha 0.
NBSP = " "   # loc keys sbh_sp_* (v0.4.3) are kept but unused
# v0.4.4: back to v0.4.1's token (view letter + week number), which re-laid pieces out correctly in game.
# v0.4.3's long run of no-break spaces broke the sizes; v0.4.2's transparent text format drew black (alpha is ignored).
RELAYOUT_TOKEN = "[Select_CString(%s, 'r', 'a')][%s|0]" % ("GetVariableSystem.HasValue('sbh_view', 'rec')",
                                                       "GetPlayer.MakeScope.Var('sbh_wk').GetValue")

def _rgb(color):
    return ",".join(color.strip("{} ").split()[:3])

# Plain pieces hide the token with alpha 0. Coloured pieces cannot (alpha 0 also hides the colour), so they draw it at
# fontsize 1 in their own colour, clipped to the piece (scissor).
COLOR_FORMATS = {}
def color_format(color):
    if color not in COLOR_FORMATS:
        COLOR_FORMATS[color] = "sbh_tc%d" % len(COLOR_FORMATS)
    return COLOR_FORMATS[color]

def textformat_file():
    L = ["# Budget History: text colours matching the chart pieces (generated)", "textformatting = {"]
    L.append('\tformat = {\n\t\tname = sbh_hidden\n\t\tformat = "color:{0.0,0.0,0.0}"\n\t}')   # unused since v0.4.3, kept
    for color, name in COLOR_FORMATS.items():
        L.append('\tformat = {\n\t\tname = %s\n\t\tformat = "color:{%s}"\n\t}' % (name, _rgb(color)))
    L.append("}")
    return "\n".join(L) + "\n"

def piece(w, h, wexpr=None, hexpr=None, color=None, alpha=None, vis=None, tooltip=None):
    """empty textbox used as spacer / line segment / fill. Width = w (fixed) or bound by min/max_width = wexpr (a fixed-point
    expression), height likewise (size gives the unbound limit). Sized pieces carry RELAYOUT_TOKEN as hidden text."""
    dynamic = bool(wexpr or hexpr)
    L = ["textbox = {", "	size = { %d %d }" % (w, h)]
    if wexpr:
        L.append("	min_width = \"[FixedPointToFloat(%s)]\"" % wexpr)
        L.append("	max_width = \"[FixedPointToFloat(%s)]\"" % wexpr)
    if hexpr:
        L.append("	max_height = \"[FixedPointToFloat(%s)]\"" % hexpr)
    if dynamic and color:
        # a coloured piece keeps its own background (v0.4.1 wrapped it in a flowcontainer, which did not follow its child's new size)
        L += ["	raw_text = \"#%s %s#!\"" % (color_format(color), RELAYOUT_TOKEN), "	fontsize = 1"]
    elif dynamic:
        L += ["	raw_text = \"%s\"" % RELAYOUT_TOKEN, "	alpha = 0"]
    else:
        L.append("	raw_text = \"\"")
    if color:
        L.append("	background = { texture = \"%s\" color = %s }" % (WHITE_TEX, color))
    if alpha:
        L.append("	alpha = \"[FixedPointToFloat(%s)]\"" % alpha)
    if vis:
        L.append("	visible = \"[%s]\"" % vis)
    if tooltip:
        L += ["	alwaystransparent = no", "	tooltip = \"%s\"" % tooltip]
    else:
        L.append("	alwaystransparent = yes")
    L.append("}")
    return L

def vstack(parts, x=None, y=None, vis=None, name=None):
    L = ["flowcontainer = {"]
    if name:
        L.append("\tname = \"%s\"" % name)
    if x is not None:
        L.append("\tposition = { %d %d }" % (x, y))
    L += ["\tdirection = vertical", "\tspacing = 0", "\tignoreinvisible = yes", "\talwaystransparent = yes"]
    if vis:
        L.append("\tvisible = \"[%s]\"" % vis)
    for p in parts:
        L += ["\t" + t for t in p]
    L.append("}")
    return L

def view_vis():
    if VIEW == "a":
        return "And(%s, Not(%s))" % (HAS_WK, REC)
    if VIEW == "r":
        return "And(%s, %s)" % (HAS_WK, REC)
    return HAS_WK

def hlayer(items, y=0):
    """a horizontal row of column items at the chart origin; ignoreinvisible packs the visible columns, whose widths sum to CHART_W."""
    L = ["flowcontainer = {", "\tposition = { %d %d }" % (CH_X, CH_Y + y), "\tdirection = horizontal", "\tspacing = 0",
         "\tignoreinvisible = yes", "\talwaystransparent = yes", "\tvisible = \"[%s]\"" % view_vis()]
    for it in items:
        L += ["\t" + t for t in it]
    L.append("}")
    return L

def is_open(i):
    return "And(Not(%s), And(EqualTo_CFixedPoint(%s, %s), GreaterThan_CFixedPoint(%s, %s)))" % (
        REC, PV("sbh_a_cols"), cf(i + 1), PV("sbh_a_k"), cf(0))

def open_alpha(i):
    return "Select_CFixedPoint(%s, '(CFixedPoint)0.5', '(CFixedPoint)1')" % is_open(i)

def centre(rr, cc, which):
    v = rr if which == "r" else cc
    return sub(cfx(PLOT_H), lvl(v))

def vals(i):
    return (SEL(A("r", i), R("r", i)), SEL(A("c", i), R("c", i)))

def h_layer(which, color):
    items = []
    for i in range(NSLOT):
        r, c = vals(i)
        cy = centre(r, c, which)
        items.append(vstack([piece(CW_MAX, PLOT_H, wexpr=COLW(), hexpr=flr(sub(cy, cfx(1)))),
                             piece(CW_MAX, 2, wexpr=COLW(), color=color, alpha=open_alpha(i))], vis=vis_col(i)))
    return hlayer(items)

def v_layer(which, color):
    items = []
    for i in range(NSLOT):
        r, c = vals(i)
        cy = centre(r, c, which)
        if i == 0:
            items.append(vstack([piece(CW_MAX, 2, wexpr=COLW(), hexpr=cfx("0.01"))], vis=vis_col(i)))
            continue
        pr, pc = vals(i - 1)
        py = centre(pr, pc, which)
        prev_vis = "Or(Not(%s), GreaterThan_CFixedPoint(%s, %s))" % (REC, PV("sbh_r_cnt"), cf(NSLOT - i))
        items.append(vstack([piece(CW_MAX, PLOT_H, wexpr=COLW(), hexpr=flr(sub(mn(cy, py), cfx(1)))),
                             piece(2, PLOT_H + 4, hexpr=mxf(cfx(2), sub(abs_diff(cy, py), cfx(-2))), color=color,
                                   alpha=open_alpha(i), vis=prev_vis)], vis=vis_col(i)))
    return hlayer(items)

def fill_layer():
    items = []
    for i in range(NSLOT):
        r, c = vals(i)
        items.append(vstack([piece(CW_MAX, PLOT_H, wexpr=COLW(), hexpr=flr(centre(r, c, "r"))),
                             piece(CW_MAX, PLOT_H, wexpr=COLW(), hexpr=flr(lvl(r)), color=GOLD_FILL)], vis=vis_col(i)))
    return hlayer(items)

def net_layer():
    half = NET_H // 2
    items = []
    for i in range(NSLOT):
        r, c = vals(i)
        up = clamp(raw_h(sub(r, c), NPM()), half)
        down = clamp(raw_h(sub(c, r), NPM()), half)
        items.append(vstack([piece(CW_MAX, half, wexpr=COLW(), hexpr=flr(sub(cfx(half), up))),
                             piece(CW_MAX, half, wexpr=COLW(), hexpr=flr(up), color=GREEN,
                                   vis="GreaterThan_CFixedPoint(%s, %s)" % (sub(r, c), cfx(0))),
                             piece(CW_MAX, half, wexpr=COLW(), hexpr=flr(down), color=RED_NET,
                                   vis="GreaterThan_CFixedPoint(%s, %s)" % (sub(c, r), cfx(0)))],
                            vis=vis_col(i), name=("sbh_col_%d" if VIEW != "r" else "sbh_colr_%d") % i))
    return hlayer(items, NET_Y - CH_Y)

def hit_layer():
    items = []
    for i in range(NSLOT):
        for vis, key in [(f(i), k % i) for v, f, k in (("a", vis_all, "sbh_ta_%d"), ("r", vis_rec, "sbh_tr_%d")) if VIEW in (None, v)]:
            items.append(piece(CW_MAX, NET_Y - CH_Y + NET_H, wexpr=COLW(), vis=vis, tooltip=key))
    return hlayer(items)

def end_marks():
    """the latest column of each series: one round 8x8 dot at the right end of the line and a value label next to it."""
    lr = SEL("sbh_a_lr", "sbh_r_r_103")
    lc = SEL("sbh_a_lc", "sbh_r_c_103")
    L = []
    for v, color in ((lr, GOLD), (lc, RED)):
        cy = sub(cfx(PLOT_H), lvl(v))
        L += vstack([piece(8, PLOT_H, hexpr=flr(sub(cy, cfx(4)))),
                     ["icon = {", "\tsize = { 8 8 }", "\talpha = 1", "\ttexture = \"%s\"" % DOT_TEX, "\tcolor = %s" % color, "}"]],
                    x=CH_X + CHART_W - 4, y=CH_Y, vis=view_vis())
        ly = SEL("sbh_a_lry", "sbh_r_lry") if v == lr else SEL("sbh_a_lcy", "sbh_r_lcy")
        L += vstack([piece(64, PLOT_H, hexpr=flr(sub(ly, cfx(8)))),
                     ["textbox = {", "\tsize = { 64 16 }", "\talign = left|nobaseline", "\tfontsize = 12", "\tcolor = %s" % color,
                      "\talwaystransparent = yes", "\traw_text = \"@money![%s|K]\"" % v, "}"]],
                    x=CH_X + CHART_W + 10, y=CH_Y, vis=view_vis())
    return L

def indent(lines, n):
    return ["\t" * n + t for t in lines]

def tb(x, y, w, h, text, size=13, align="left|nobaseline", extra=None, raw=False, vis=None):
    s = ["textbox = {", "\tposition = { %d %d }" % (x, y), "\tsize = { %d %d }" % (w, h),
         "\talign = %s" % align, "\tfontsize = %d" % size]
    if vis:
        s.append("\tvisible = \"[%s]\"" % vis)
    s.append("\t%s = \"%s\"" % ("raw_text" if raw else "text", text))
    if extra:
        s += ["\t" + e for e in extra]
    s.append("}")
    return s

def swatch(x, y, color):
    return ["icon = {", "\tposition = { %d %d }" % (x, y), "\tsize = { 10 10 }", "\ttexture = \"%s\"" % WHITE_TEX, "\tcolor = %s" % color, "}"]

def line(x, y, w, h, alpha):
    return ["icon = {", "\tposition = { %d %d }" % (x, y), "\tsize = { %d %d }" % (w, h), "\talwaystransparent = yes",
            "\ttexture = \"%s\"" % WHITE_TEX, "\tcolor = { 1 1 1 %s }" % alpha, "}"]

def view_button(x, text_key, onclick, selected):
    return ["button = {", "\tposition = { %d 110 }" % x, "\tsize = { 130 26 }", "\tusing = default_button", "\tusing = select_button_sound",
            "\tonclick = \"[%s]\"" % onclick,
            "\ticon = {", "\t\tvisible = \"[%s]\"" % selected, "\t\tusing = highlighted_square_selection", "\t}",
            "\ttextbox = {", "\t\tparentanchor = center", "\t\tsize = { 120 24 }", "\t\ttext = \"%s\"" % text_key,
            "\t\talign = center|nobaseline", "\t\tfontsize = 13", "\t}", "}"]

# ---------------- window ----------------
HAS_WK = "GetPlayer.MakeScope.Var('sbh_wk').IsSet"
content = []
content += tb(40, 84, 920, 24, "[SelectLocalization(%s, 'sbh_sub_rec', 'sbh_sub_all')]" % REC, 14)
content += view_button(40, "sbh_view_all", "GetVariableSystem.Clear('sbh_view')", "Not(%s)" % REC)
content += view_button(176, "sbh_view_rec", "GetVariableSystem.Set('sbh_view', 'rec')", REC)
content += tb(330, 114, 630, 22, "sbh_thisweek", 14, vis=HAS_WK)
nx_txt = "@money![%s|K]" % SEL("sbh_a_nn", "sbh_r_nn")
MXS = SEL("sbh_a_nm", "sbh_r_nm")
for f, lab in ((1, "1"), (0.75, "0.75"), (0.5, "0.5"), (0.25, "0.25")):
    ly = CH_Y + int(PLOT_H * (1 - f))
    val = MXS if f == 1 else "Multiply_CFixedPoint(%s, %s)" % (MXS, cfx(lab))
    content += tb(24, ly - 9, 72, 18, "@money![%s|K]" % val, 12, "right|nobaseline", raw=True, vis=HAS_WK)
    content += line(CH_X, ly, CHART_W, 1, 0.25 if f != 1 else 0.25)
content += tb(24, CH_Y + CH_H - 9, 72, 18, "@money!0", 12, "right|nobaseline", raw=True, vis=HAS_WK)
content += tb(24, NET_Y - 2, 72, 18, "+" + nx_txt, 12, "right|nobaseline", raw=True, vis=HAS_WK)
content += tb(24, NET_Y + NET_H - 14, 72, 18, "-" + nx_txt, 12, "right|nobaseline", raw=True, vis=HAS_WK)
content += tb(24, NET_Y + NET_H // 2 - 9, 72, 18, "sbh_net_label", 12, "right|nobaseline", vis=HAS_WK)
content += line(CH_X, CH_Y + CH_H, CHART_W, 1, 0.6)
content += line(CH_X, NET_Y + NET_H // 2, CHART_W, 1, 0.6)
for VIEW in ("a", "r"):
    if STYLE == "B":
        content += fill_layer()
    content += net_layer()
    content += h_layer("c", RED) + v_layer("c", RED)
    content += h_layer("r", GOLD) + v_layer("r", GOLD)
    content += end_marks()
for VIEW in ("a", "r"):
    content += hit_layer()     # on top of both charts
VIEW = None
content += tb(CH_X, 150, CHART_W, 200, "sbh_empty", 20, "center|nobaseline", vis="Not(%s)" % HAS_WK)
content += tb(CH_X, NET_Y + NET_H + 6, 400, 20, "sbh_x_left", 13, vis=HAS_WK)
content += tb(CH_X + CHART_W - 400, NET_Y + NET_H + 6, 400, 20, "sbh_x_right", 13, "right|nobaseline", vis=HAS_WK)
def lineswatch(x, y, color):
    return ["icon = {", "\tposition = { %d %d }" % (x, y), "\tsize = { 18 2 }", "\ttexture = \"%s\"" % WHITE_TEX, "\tcolor = %s" % color, "}"]
content += lineswatch(CH_X, 480, GOLD) + tb(CH_X + 26, 470, 170, 20, "sbh_leg_rev", 12)
content += lineswatch(CH_X + 220, 480, RED) + tb(CH_X + 246, 470, 170, 20, "sbh_leg_cost", 12)
content += swatch(CH_X + 440, 475, GREEN) + tb(CH_X + 456, 470, 110, 20, "sbh_leg_up", 12)
content += swatch(CH_X + 590, 475, RED_NET) + tb(CH_X + 606, 470, 110, 20, "sbh_leg_down", 12)
content += tb(CH_X, 498, 690, 20, "sbh_note", 12)     # v0.4.7: 580 was too narrow for the sentence; the build stamp text starts near x = 800
content += tb(CH_X + CHART_W - 200, 498, 200, 20, "Build %s" % BUILD, 11, "right|nobaseline", raw=True)

window = ["default_popup = {",
          "\tname = \"sbh_window\"",
          "\tvisible = \"[And(GetVariableSystem.Exists('sbh_open'), GetMetaPlayer.GetPlayedOrObservedCountry.IsValid)]\"",
          "\tparentanchor = center",
          "\tmovable = yes",
          "\tlayer = popups",
          "\tallow_outside = yes",
          "\tmax_update_rate = 10",
          "\tsize = { 1000 560 }",
          "",
          "\tblockoverride \"window_header_name\" { text = \"sbh_title\" }",
          "\tblockoverride \"header_close_button_visibility\" { visible = yes }",
          "\tblockoverride \"header_close_button\" {",
          "\t\tonclick = \"[GetVariableSystem.Clear('sbh_open')]\"",
          "\t}",
          "\tblockoverride \"content\" {",
          "\t\twidget = {",
          "\t\t\tsize = { 100% 100% }"]
window += indent(content, 3)
window += ["\t\t}", "\t}", "}"]
files["gui/sbh_textformat.gui"] = textformat_file()
files["gui/sbh_window.gui"] = "\n".join(window) + "\n"

# ---------------- launcher (copy of the Statistics launcher structure, vanilla textures) ----------------
boot_sel = "[DataModelRepeatedItem(Select_int32(Not(GetPlayer.MakeScope.Var('sbh_booted').IsSet), '(int32)1', '(int32)0'))]"
boot_call = "[GetScriptedGui('sbh_boot').Execute(GuiScope.SetRoot(GetPlayer.MakeScope).End)]"
poolfix_sel = "[DataModelRepeatedItem(Select_int32(GetPlayer.MakeScope.Var('sbh_p_fi').IsSet, '(int32)1', '(int32)0'))]"
poolfix_call = "[GetScriptedGui('sbh_poolfix').Execute(GuiScope.SetRoot(GetPlayer.MakeScope).End)]"
DEV_WORKERS = ""
if DEV:
    for _x in DEV_ASK:
        DEV_WORKERS += """
	# ---- v0.4.7 TEST ONLY button "%(x)s": the first click expires 4 seconds after it was made ----
	flowcontainer = {
		datamodel = "[DataModelRepeatedItem(Select_int32(GetPlayer.MakeScope.Var('sbh_ask_%(x)s').IsSet, '(int32)1', '(int32)0'))]"
		item = {
			widget = {
				size = { 1 1 }
				alpha = 0
				state = {
					name = sbh_unask_%(x)s_a
					trigger_on_create = yes
					duration = 4
					on_finish = "[GetScriptedGui('sbh_dev_unask_%(x)s').Execute(GuiScope.SetRoot(GetPlayer.MakeScope).End)]"
				}
			}
		}
	}
""" % dict(x=_x)
files["gui/sbh_button.gui"] = """window = {
	visible = "[GetMetaPlayer.GetPlayedOrObservedCountry.IsValid]"
	layer = top
	name = "sbh_button"
	parentanchor = bottom|right
	position = { -380 -180 }
	size = { 112 58 }
	allow_outside = yes
	movable = yes
	using = Animation_ShowHide_Quick

	widget = {
		parentanchor = top
		position = { 0 0 }
		size = { 112 16 }
		tooltip = "sbh_launcher_move_tooltip"
		alpha = 0.95
		alwaystransparent = no

		background = {
			texture = "%(white)s"
			color = %(teal)s
		}

		textbox = {
			size = { 112 16 }
			text = "sbh_launcher_move_label"
			align = center|nobaseline
			fontsize = 10
			fontsize_min = 8
		}
	}

	button = {
		name = "sbh_launcher_button"
		parentanchor = bottom
		position = { 8 -2 }
		size = { 96 40 }
		tooltip = "sbh_launcher_tooltip"
		onclick = "[GetVariableSystem.Set('sbh_open', 'yes')]"
		using = default_button
		using = maplens_generic_sound

		textbox = {
			position = { 0 0 }
			size = { 96 40 }
			text = "sbh_launcher_label"
			align = center|nobaseline
			fontsize = 15
			fontsize_min = 10
			elide = right
		}
	}

	# ---- boot worker (invisible, one shot while sbh_booted is unset): adds the journal entry that drives the weekly pulse ----
	flowcontainer = {
		datamodel = "%(boot_sel)s"
		item = {
			widget = {
				size = { 1 1 }
				alpha = 0
				state = {
					name = sbh_boot_a
					trigger_on_create = yes
					on_start = "%(boot_call)s"
				}
			}
		}
	}

	# ---- v0.4.6 pool clean-up worker (invisible, one shot while the old probe variable sbh_p_fi exists): drops the All-time
	# columns recorded before v0.4.0, which still include the Investment Pool Transfer ----
	flowcontainer = {
		datamodel = "%(poolfix_sel)s"
		item = {
			widget = {
				size = { 1 1 }
				alpha = 0
				state = {
					name = sbh_poolfix_a
					trigger_on_create = yes
					on_start = "%(poolfix_call)s"
				}
			}
		}
	}
%(dev_workers)s}
""" % dict(dev_workers=DEV_WORKERS, white=WHITE_TEX, teal=TEAL, boot_sel=boot_sel, boot_call=boot_call, poolfix_sel=poolfix_sel, poolfix_call=poolfix_call)

# ---------------- journal widget ----------------
je = ["flowcontainer = {",
      "\tname = \"sbh_panel\"",
      "\tdirection = vertical",
      "\tparentanchor = hcenter",
      "\tignoreinvisible = yes",
      "\tvisible = \"[JournalEntry.GetCountry.IsValid]\"",
      "\tspacing = 4",
      "\tmargin = { 0 5 }",
      "",
      "\tdivider_clean = {}",
      "",
      "\ttextbox = {",
      "\t\tminimumsize = { 488 -1 }", "\t\tmaximumsize = { 488 -1 }", "\t\tmultiline = yes", "\t\tautoresize = yes",
      "\t\talign = left|nobaseline", "\t\tfontsize = 16", "\t\ttext = \"sbh_je_text\"", "\t}",
      "",
      "\tbutton = {",
      "\t\tsize = { 220 30 }", "\t\tusing = default_button", "\t\tusing = select_button_sound",
      "\t\tonclick = \"[GetVariableSystem.Set('sbh_open', 'yes')]\"",
      "\t\ttextbox = { parentanchor = center size = { 210 28 } text = \"sbh_je_open\" align = center|nobaseline fontsize = 14 }",
      "\t}"]
if DEV:
    # each TEST ONLY button is a pair: the plain one makes the first click (sbh_dev_ask_<x>), then the "Click again" one shows
    # in its place for 4 seconds and does the work (the panel flowcontainer has ignoreinvisible = yes)
    for x, name in (("fake", "sbh_dev_fake600"), ("reset", "sbh_dev_reset")):
        armed = "GetPlayer.MakeScope.Var('sbh_ask_%s').IsSet" % x
        for vis, sgui, key in (("Not(%s)" % armed, "sbh_dev_ask_%s" % x, "sbh_dev_%s_label" % x),
                               (armed, name, "sbh_dev_%s_confirm" % x)):
            je += ["",
                   "\tbutton = {",
                   "\t\tsize = { 320 30 }", "\t\tusing = default_button", "\t\tusing = select_button_sound",
                   "\t\tvisible = \"[%s]\"" % vis,
                   "\t\tonclick = \"[GetScriptedGui('%s').Execute(GuiScope.SetRoot(GetPlayer.MakeScope).End)]\"" % sgui,
                   "\t\ttextbox = { parentanchor = center size = { 310 28 } text = \"%s\" align = center|nobaseline fontsize = 12 }" % key,
                   "\t}"]
je += ["", "\ttextbox = {", "\t\tminimumsize = { 488 -1 }", "\t\tmaximumsize = { 488 -1 }", "\t\tautoresize = yes", "\t\talign = left|nobaseline",
       "\t\tfontsize = 11", "\t\traw_text = \"Statistics: Budget History %s\"" % BUILD, "\t}", "}"]
files["gui/sbh_widgets.gui"] = "# Budget History journal widget (generated; shape copied from Trade Lab's tl_scorecard)\n" + "\n".join(je) + "\n"

# ---------------- localization ----------------
LOC = {}
def yexpr(var):
    """year without a thousands separator: century as text, the rest a small number (Trade Lab's date_key trick), years 1800..1999."""
    y = PV(var)
    return ("[SelectLocalization(LessThan_CFixedPoint(%s, '(CFixedPoint)1899.5'), 'sbh_y18_%s', "
            "SelectLocalization(LessThan_CFixedPoint(%s, '(CFixedPoint)1909.5'), 'sbh_y190_%s', 'sbh_y19_%s'))]") % (y, var, y, var, var)
YVARS = [A("y", i) for i in range(NSLOT)] + ["sbh_a_ylast"]
for var in YVARS:
    y = PV(var)
    LOC["sbh_y18_" + var] = "18[Subtract_CFixedPoint(%s, '(CFixedPoint)1800')|0]" % y
    LOC["sbh_y190_" + var] = "190[Subtract_CFixedPoint(%s, '(CFixedPoint)1900')|0]" % y
    LOC["sbh_y19_" + var] = "19[Subtract_CFixedPoint(%s, '(CFixedPoint)1900')|0]" % y

def money(expr):
    return "@money![%s|K]" % expr

LOC["sbh_sp_none"] = ""
for k in range(NBITS + 1):
    LOC["sbh_sp_%d" % k] = NBSP * (2 ** k)
LOC.update({
    "je_sbh_history": "Budget history",
    "je_sbh_history_reason": "Keeps a weekly record of what your government earns and spends, for the whole game. Build %s." % BUILD,
    "sbh_je_text": "Every week this writes down how much money your government earned and how much it spent. Open the history to see the ups and downs over the years.",
    "sbh_je_open": "Open budget history",
    "sbh_title": "Budget history",
    "sbh_view_all": "All time",
    "sbh_view_rec": "Last 2 years",
    "sbh_sub_all": "Tracking since %s · each column covers [%s|0] week(s)" % (yexpr("sbh_a_y_0"), PV("sbh_a_w")),
    "sbh_sub_rec": "Last 104 weeks · each column is one week",
    "sbh_thisweek": "This week: revenue %s · cost %s · net %s" % (
        money(PV("sbh_r_r_103")), money(PV("sbh_r_c_103")),
        money("Subtract_CFixedPoint(%s, %s)" % (PV("sbh_r_r_103"), PV("sbh_r_c_103")))),
    "sbh_net_label": "Net",
    "sbh_ta_open": "[%s|0] of [%s|0] weeks so far (average per week)" % (PV("sbh_a_k"), PV("sbh_a_w")),
    "sbh_ta_one": "1 week",
    "sbh_ta_full": "[%s|0] weeks (average per week)" % PV("sbh_a_w"),
    "sbh_empty": "Collecting the first week…",
    "sbh_x_left": "[SelectLocalization(%s, 'sbh_x_rec_left', 'sbh_x_all_left')]" % REC,
    "sbh_x_right": "[SelectLocalization(%s, 'sbh_x_rec_right', 'sbh_x_all_right')]" % REC,
    "sbh_x_all_left": yexpr("sbh_a_y_0"),
    "sbh_x_all_right": yexpr("sbh_a_ylast"),
    "sbh_x_rec_left": "2 years ago",
    "sbh_x_rec_right": "This week",
    "sbh_leg_rev": "Money earned per week",
    "sbh_leg_cost": "Money spent per week",
    "sbh_leg_up": "Earned more",
    "sbh_leg_down": "Spent more",
    "sbh_note": "Every number is per week, without Investment Pool money. A faded end means the latest period is still filling.",
    "sbh_launcher_label": "History",
    "sbh_launcher_tooltip": "#BOLD Budget history#!\\nYour weekly revenue and cost over the whole game.",
    "sbh_launcher_move_tooltip": "Drag here to move the history button.",
    "sbh_launcher_move_label": "MOVE",
})
if DEV:
    LOC["sbh_dev_fake_label"] = "TEST ONLY: fake 600 weeks (use on a throwaway save)"
    LOC["sbh_dev_reset_label"] = "TEST ONLY: erase history (use on a throwaway save)"
    LOC["sbh_dev_fake_confirm"] = "Click again to add fake weeks"
    LOC["sbh_dev_reset_confirm"] = "Click again to erase"
for i in range(NSLOT):
    ar, ac = PV(A("r", i)), PV(A("c", i))
    rr, rc = PV(R("r", i)), PV(R("c", i))
    tail = lambda r, c: "\\nRevenue %s\\nCost %s\\nNet %s" % (money(r), money(c), money("Subtract_CFixedPoint(%s, %s)" % (r, c)))
    # v0.4.7: the still-filling column says how many weeks it holds so far; "1 week" when a column is one week
    filling = "And(EqualTo_CFixedPoint(%s, %s), GreaterThan_CFixedPoint(%s, %s))" % (PV("sbh_a_cols"), cf(i + 1), PV("sbh_a_k"), cf(0))
    span = ("[SelectLocalization(%s, 'sbh_ta_open', SelectLocalization(EqualTo_CFixedPoint(%s, %s), 'sbh_ta_one', 'sbh_ta_full'))]"
            % (filling, PV("sbh_a_w"), cf(1)))
    LOC["sbh_ta_%d" % i] = "%s · %s%s" % (yexpr(A("y", i)), span, tail(ar, ac))
    n = NSLOT - 1 - i
    head = "This week" if n == 0 else ("1 week ago" if n == 1 else "%d weeks ago" % n)
    LOC["sbh_tr_%d" % i] = head + tail(rr, rc)

def loc_text():
    out = ["l_english:"]
    for k, v in LOC.items():
        out.append(' %s:0 "%s"' % (k, v.replace('"', '\\"')))
    return "\n".join(out) + "\n"
files["localization/english/sbh_l_english.yml"] = loc_text()

# ---------------- writer ----------------
def write_file(root, rel, text):
    path = os.path.join(root, rel.replace("/", os.sep))
    data = text.encode("utf-8") if rel in RAW else (BOM + text).encode("utf-8")
    if "\r" in text:
        raise SystemExit("CR in " + rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        with open(path, "rb") as f:
            if f.read() == data:
                return False
        with open(path, "r+b") as f:       # in place: hot reload only sees modified files, never delete/recreate
            f.write(data)
            f.truncate()
    else:
        with open(path, "wb") as f:
            f.write(data)
    return True

if __name__ == "__main__":
    changed = [r for r, t in files.items() if write_file(TARGET, r, t)]
    print("%s build %s: %d files, %d written%s" % ("prod" if PROD else ("main+dev" if DEV else "main"), BUILD, len(files), len(changed), "".join("\n  " + c for c in changed)))
