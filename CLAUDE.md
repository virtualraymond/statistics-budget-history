# Rules for Claude working on Statistics: Budget History (Raymond's standing instructions)

## Every change must hot reload. Never delete-and-recreate files in this folder.
The game's -debug_mode file watcher only reloads files that are modified in place. A file that
is deleted and written again (or a brand-new file) is missed until the game restarts.

- NEVER run `git checkout`, `git switch`, `git reset --hard`, `git stash`, `git restore`, `git merge`
  or `git pull` in this live folder. They replace files instead of modifying them.
- NEVER `rm` / `rm -rf` generated folders or files.
- This live folder = branch `main` WITH log lines (what Raymond tests AND plays: never deploy it with `--dev`, see below). `prod` (no log lines, no dev effects) is a git worktree
  OUTSIDE mod/: `C:\Users\virtu.RAYMONDPC\OneDrive\Documents\Paradox Interactive\Victoria 3\statistics_budget_history_prod`.
- Edit `tools/generate.py`, never generated files. Deploy: `C:\Python313\python.exe tools\generate.py` here (writes in place, only changed files),
  and `... tools\generate.py --target <prod worktree> --prod` there. Run `tools\check.py` (and `--prod` on the worktree) and `tools\sbh_sim.py --selftest`
  before every commit.
- **Hot reload does NOT register NEW scripted-effect / script-value / scripted-trigger names** (calls are silent no-ops until a restart).
  Existing names reload fine; new scripted GUIs and GUI widgets reload fine. Use the reserved spares (below) for later fixes.
- If a change truly needs a new file, a new effect name or an on_actions change (restart-only), say so plainly and prefer a design that avoids it.
- Put the build stamp (BUILD in tools/generate.py, "v<version> HH:MM" Pacific) in visible labels so Raymond sees the reload; update it on every change.
- Git dir lives outside OneDrive: `C:\Users\virtu.RAYMONDPC\git\statistics_budget_history.git` (`.git` in the mod folder and the prod worktree are one-line pointers).
- Commit messages: write a BOM-free UTF-8 file and `git commit -F` (PowerShell `Set-Content` adds a BOM).
- Never modify the Statistics mod (workshop 3429587193), other mods or the game folder. Do not reference the Statistics mod's gfx files (this mod must work alone: vanilla textures only).

## Game / engine rules learned elsewhere (Trade Lab, SCSAB)
- CFixedPoint has 5 decimals and truncates; safe to 1e13; keep the arithmetic order as in `tools/sbh_sim.py`.
- GUI loc rule: data functions in loc see the widget's datacontext only when the key is used as `tooltip = "KEY"` / `text = "KEY"`
  or nested via `SelectLocalization(cond, 'A', 'B')`; `Localize('KEY')` loses the context. A pair of `£` in loc is an icon marker.
- error.log is rewritten on every hot reload (compare timestamps, not size). Ignore "set but never used / used but never set" lint.
- Every game-script name used must be proven in game or have a grep hit in the game files / another working mod.

## Reserved names (defined now, empty; fill a body later instead of adding a new name)
- Effects `sbh_fx01` .. `sbh_fx10` (empty bodies).
- Triggers `sbh_trx01` .. `sbh_trx05` (`always = no`).
- Used effect names: sbh_init, sbh_recent, sbh_open, sbh_merge, sbh_close, sbh_stats, sbh_step, sbh_week (all builds); sbh_fake_run, sbh_reset_all (main only).
- Scripted GUIs: sbh_boot, sbh_poolfix, sbh_take (v0.5.0 weekly breakdown reader) (all builds); sbh_dev_fake600, sbh_dev_reset, sbh_dev_ask_fake, sbh_dev_ask_reset, sbh_dev_unask_fake, sbh_dev_unask_reset (main only).
- Variables outside sbh_init: sbh_booted, sbh_pool_drop (set by sbh_poolfix), old probes sbh_p_fi/fe/g/n/o (removed by sbh_poolfix), sbh_ask_fake / sbh_ask_reset (first click of a TEST ONLY button, main only); v0.5.0 breakdown: sbh_b* (all set by sbh_take: slots sbh_b[ar]_<key>_<i>, sums sbh_bs_*, sample sbh_bi_*, state sbh_b_wk/w/w2/n/k/g/g2/t/dv/mg/tg/y0/sumr/sumc, scales sbh_b[ar]_{pmx,pnm,ppm,bmx,bnm,bpm,xmx,xnm,xpm,ynx,ynn,ypm}). GUI tab state: GetVariableSystem 'sbh_tab'.

## TEST ONLY buttons (since v0.4.7)
The two dev buttons (fake 600 weeks, erase history) are NOT drawn unless the generator runs with `--dev` (then check with `check.py --dev`).
Their effects and scripted GUIs are always in the main build, so `--dev` on/off only rewrites GUI + localization files (hot reloads).
Each button needs two clicks within 4 seconds. Never leave a `--dev` build in the live folder or commit one: Raymond plays this folder on his real save.

## Agree on a design before any non-minor change
Raymond's standing rule: before any change that is not minor, propose the design and wait for his agreement, with evidence
(verified engine functions vs. guesses, clearly marked), performance impact, and a rigorous corner-case analysis
(save/load, hot reload, mode switches, empty/full ring, view switches).

## Always commit and push
After every change: commit (main in the live folder, prod in the worktree) and push BOTH branches:
`git push origin main prod` (retry up to 4 times on a network error), without asking.
Remote: `origin` = https://github.com/virtualraymond/statistics-budget-history.git
