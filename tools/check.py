#!/usr/bin/env python3
"""Consistency checks over the generated files of Statistics: Budget History.

  python tools/check.py [DIR] [--prod | --dev]     DIR defaults to the repo root; exit code 1 when a check fails
  --dev: the target was generated with --dev (TEST ONLY buttons drawn); without it a main target must not draw them
Checks: brace balance; every loc key used exists; every scripted effect / trigger / scripted GUI referenced is defined;
no debug_log and no dev (TEST ONLY) names in a --prod target; 104 columns per view (widgets and tooltip keys) present;
reserved spare names present; BOM on game files.
Stdlib only.
"""
import os
import re
import sys

NSLOT = 104
args = [a for a in sys.argv[1:]]
PROD = "--prod" in args
DEV = "--dev" in args
args = [a for a in args if a not in ("--prod", "--dev")]
ROOT = args[0] if args else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def err(msg):
    errors.append(msg)


def read(rel):
    p = os.path.join(ROOT, rel.replace("/", os.sep))
    with open(p, "rb") as f:
        raw = f.read()
    if not raw.startswith(b"\xef\xbb\xbf") and not rel.endswith(".json"):
        err("%s: missing UTF-8 BOM" % rel)
    return raw.decode("utf-8-sig")


def strip_comments(t):
    return re.sub(r"(?m)#.*$", "", t)


game_files = []
for dp, dn, fn in os.walk(ROOT):
    if ".git" in dp.split(os.sep) or "tools" in os.path.relpath(dp, ROOT).split(os.sep):
        continue
    for f in fn:
        if f.endswith((".txt", ".gui", ".yml")):
            game_files.append(os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, "/"))
texts = {r: read(r) for r in game_files}

# brace balance (strings with braces inside quotes are not used in script; GUI strings use [] only)
for rel, t in texts.items():
    if rel.endswith(".yml"):
        continue
    body = re.sub(r'"[^"\n]*"', '""', strip_comments(t))
    if body.count("{") != body.count("}"):
        err("%s: brace imbalance %d vs %d" % (rel, body.count("{"), body.count("}")))
    depth = 0
    for ch in body:
        depth += (ch == "{") - (ch == "}")
        if depth < 0:
            err("%s: closing brace before opening" % rel)
            break

# definitions
fx_text = texts["common/scripted_effects/sbh_effects.txt"]
fx_defs = set(re.findall(r"(?m)^(sbh_[a-z0-9_]+) = \{", fx_text))
tr_defs = set(re.findall(r"(?m)^(sbh_[a-z0-9_]+) = \{", texts["common/scripted_triggers/sbh_triggers.txt"]))
sg_defs = set(re.findall(r"(?m)^(sbh_[a-z0-9_]+) = \{", texts["common/scripted_guis/sbh_sguis.txt"]))
loc_text = texts["localization/english/sbh_l_english.yml"]
loc_keys = re.findall(r"(?m)^ ([A-Za-z0-9_]+):0 \"", loc_text)
loc_defs = set(loc_keys)
if len(loc_keys) != len(loc_defs):
    err("duplicate localization keys")
if not loc_text.startswith("l_english:"):
    err("localization must start with l_english:")

# effect calls: `name = yes` inside scripted effects / journal entry / scripted GUIs
call_re = re.compile(r"\b(sbh_[a-z0-9_]+) = yes\b")
for rel in ("common/scripted_effects/sbh_effects.txt", "common/journal_entries/sbh_journal.txt", "common/scripted_guis/sbh_sguis.txt"):
    for name in set(call_re.findall(strip_comments(texts[rel]))):
        if name not in fx_defs:
            err("%s: effect %s is called but not defined" % (rel, name))

# scripted GUIs executed from GUI files
for rel in texts:
    if rel.endswith(".gui"):
        for name in set(re.findall(r"GetScriptedGui\('([a-z0-9_]+)'\)", texts[rel])):
            if name not in sg_defs:
                err("%s: scripted GUI %s is not defined" % (rel, name))

# journal entry key and scripted widgets
je = texts["common/journal_entries/sbh_journal.txt"]
if "je_sbh_history" not in je:
    err("journal entry je_sbh_history missing")
for m in re.finditer(r"(gui/[a-z_]+\.gui) = ([a-z_]+)", texts["gui/scripted_widgets/sbh_gui.txt"]):
    rel, name = m.groups()
    if rel not in texts:
        err("scripted widget file %s missing" % rel)
    elif not re.search(r'name = "%s"' % name, texts[rel]):
        err("%s has no widget named %s" % (rel, name))
if 'gui = "gui/sbh_widgets.gui"' not in je or 'name = "sbh_panel"' not in texts["gui/sbh_widgets.gui"]:
    err("journal widget gui/name mismatch")

# loc keys used in GUI files / loc itself
used = set()
for rel, t in texts.items():
    if rel.endswith(".gui"):
        for m in re.finditer(r'\b(?:text|tooltip)\s*=\s*"([A-Za-z0-9_]+)"', t):
            used.add((rel, m.group(1)))
        for ln in t.splitlines():
            if "SelectLocalization(" in ln:
                ln = re.sub(r"(Var|HasValue|Exists|Set|Clear)\('[^']*'", "", ln)
                for k in re.findall(r"'(sbh_[A-Za-z0-9_]+)'", ln):
                    used.add((rel, k))
for m in re.finditer(r"'(sbh_[A-Za-z0-9_]+)'", re.sub(r"(Var|HasValue)\('[^']*'", "", loc_text)):
    k = m.group(1)
    if k.startswith(("sbh_y", "sbh_x_", "sbh_sub_")):
        used.add(("loc", k))
for m in re.finditer(r'raw_text', ''):
    pass
for rel, k in used:
    if k not in loc_defs and not re.match(r"^(sbh_.*)$", k) is None:
        err("%s: loc key %s not defined" % (rel, k))
    elif k not in loc_defs:
        err("%s: loc key %s not defined" % (rel, k))
for k in ("je_sbh_history", "je_sbh_history_reason"):
    if k not in loc_defs:
        err("loc key %s missing" % k)

# 104 columns per view
win = texts["gui/sbh_window.gui"]
cols = re.findall(r'name = "sbh_col_(\d+)"', win)
if sorted(int(c) for c in cols) != list(range(NSLOT)):
    err("window must contain exactly columns 0..103 once (found %d)" % len(cols))
for i in range(NSLOT):
    for pre in ("sbh_ta_", "sbh_tr_"):
        if pre + str(i) not in loc_defs:
            err("missing tooltip key %s%d" % (pre, i))
        if 'tooltip = "%s%d"' % (pre, i) not in win:
            err("window does not use tooltip %s%d" % (pre, i))
    for var in ("sbh_a_y_%d" % i,):
        for pre in ("sbh_y18_", "sbh_y190_", "sbh_y19_"):
            if pre + var not in loc_defs:
                err("missing year key %s%s" % (pre, var))
# every variable the GUI reads exists in the init list (520 slot variables + meta)
init_vars = set(re.findall(r"set_variable = \{ name = (sbh_[a-z0-9_]+) value", fx_text.split("sbh_recent = {")[0]))
# v0.5.0: the breakdown variables are set by the scripted GUI sbh_take: its first-run block sets every stored series
# (22 series x 2 views x 104), the scales are set every week; the GUI only draws them once sbh_b_wk exists
_sg = texts["common/scripted_guis/sbh_sguis.txt"]
if "sbh_take = {" not in _sg:
    err("scripted GUI sbh_take missing")
else:
    _take = _sg.split("sbh_take = {", 1)[1]
    _first = _take.split("set_variable = { name = sbh_b_g value", 1)[0]
    _slots = set(re.findall(r"set_variable = \{ name = (sbh_b[ar]_[a-z]+_\d+) value", _first))
    if len(_slots) != 22 * 2 * NSLOT:
        err("sbh_take first run sets %d breakdown slots, expected %d" % (len(_slots), 22 * 2 * NSLOT))
    init_vars |= set(re.findall(r"set_variable = \{ name = (sbh_b[a-z0-9_]+) value", _take))
    for t in ("rev", "exp", "pool", "abr"):
        for v in "ar":
            for i in range(NSLOT):
                k = "sbh_b%s_%s_%d" % (t, v, i)
                if k not in loc_defs or 'tooltip = "%s"' % k not in win:
                    err("breakdown tooltip %s missing in loc or window" % k)
for rel, t in texts.items():
    if rel.endswith((".gui", ".yml")):
        for v in set(re.findall(r"Var\('(sbh_[a-z0-9_]+)'\)", t)):
            if v not in init_vars and v not in ("sbh_booted", "sbh_p_fi", "sbh_ask_fake", "sbh_ask_reset"):   # sbh_p_fi: old probe, only read by the v0.4.6 pool clean-up worker
                err("%s reads %s which sbh_init never sets" % (rel, v))
slot_inits = [v for v in init_vars if re.match(r"sbh_(a_[rcy]|r_[rc])_\d+$", v)]
if len(slot_inits) != 520:
    err("sbh_init sets %d slot variables, expected 520" % len(slot_inits))

# reserved names
for i in range(1, 11):
    if "sbh_fx%02d" % i not in fx_defs:
        err("reserved effect sbh_fx%02d missing" % i)
for i in range(1, 6):
    if "sbh_trx%02d" % i not in tr_defs:
        err("reserved trigger sbh_trx%02d missing" % i)
# v0.4.7: `complete` is not a journal entry key in 1.15.3 (parse error at every launch)
if re.search(r"(?m)^\s*complete = ", je):
    err("journal entry uses the removed key `complete`")
# the TEST ONLY effects may only run from their click-twice scripted GUIs (is_valid needs the first click's variable)
if not PROD:
    sgt = texts["common/scripted_guis/sbh_sguis.txt"]
    blocks = dict(re.findall(r"(?ms)^(sbh_[a-z0-9_]+) = \{\n(.*?)^\}", sgt))
    for fxn, ask in (("sbh_fake_run", "sbh_ask_fake"), ("sbh_reset_all", "sbh_ask_reset")):
        users = [n for n, body in blocks.items() if ("%s = yes" % fxn) in body]
        if len(users) != 1 or ("is_valid = { has_variable = %s }" % ask) not in blocks[users[0]] or ("remove_variable = %s" % ask) not in blocks[users[0]]:
            err("%s must be called from exactly one scripted GUI guarded by has_variable %s" % (fxn, ask))
if "sbh_step" not in fx_defs or "sbh_week" not in fx_defs:
    err("sbh_step / sbh_week missing")

# prod / main differences
joined = "\n".join(texts.values())
if PROD:
    if "debug_log" in joined:
        err("debug_log found in a --prod target")
    for bad in ("sbh_dev_", "sbh_fake_run", "sbh_reset_all", "TEST ONLY", "sbh_ask_", "sbh_unask_"):
        if bad in joined:
            err("dev name %s found in a --prod target" % bad)
else:
    for need in ("debug_log = \"sbh WEEK", "debug_log = \"sbh START", "debug_log = \"sbh MERGE", "debug_log = \"sbh FAKE", "sbh_dev_fake600", "sbh_dev_reset",
                 "sbh_dev_ask_fake", "sbh_dev_ask_reset", "sbh_dev_unask_fake", "sbh_dev_unask_reset") + (
                 ("sbh_dev_fake_confirm", "sbh_dev_reset_confirm", "sbh_unask_fake_a", "sbh_unask_reset_a", "TEST ONLY") if DEV else ()):
        if need not in joined:
            err("main build lacks %s" % need)
    if not DEV:
        # v0.4.7: the TEST ONLY buttons are drawn only by `generate.py --dev` (their scripted GUIs / effects stay defined)
        shown = "\n".join(t for r, t in texts.items() if r.endswith((".gui", ".yml")))
        for bad in ("sbh_dev_", "sbh_ask_", "TEST ONLY"):
            if bad in shown:
                err("dev name %s found in a GUI / localization file of a main target built without --dev" % bad)

for e in errors:
    print("FAIL:", e)
print("check %s (%s): %d problems" % (ROOT, "prod" if PROD else ("main+dev" if DEV else "main"), len(errors)))
sys.exit(1 if errors else 0)
