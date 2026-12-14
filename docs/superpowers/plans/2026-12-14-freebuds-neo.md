# FreeBuds Neo for LibreBuds for Windows: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Windows portable build of this fork that recognises HUAWEI FreeBuds Neo and drives every control the existing handlers can, each confirmed on the owner's earbuds.

**Architecture:** Merge upstream OpenFreebuds into the fork, then add one driver file (`buds_neo.py`) composed of existing handlers plus Neo-local narrowing subclasses, mapped by Bluetooth name and model code. Handler choices are settled by read-only probes and a live write session on the owner's PC; tests pin Neo's replies, built from decoded values with placeholders.

**Tech Stack:** Python 3.14, pdm, pytest (+ pytest-asyncio), PyInstaller, just, uv (Windows toolchain), Windows Python 3.11 for the probe script.

**Spec:** `docs/superpowers/specs/2026-12-14-freebuds-neo-design.md`

**Scope:** branch `feat/freebuds-neo` only. The extras track (`feat/freebuds-neo-extras`: feature switches, HD calls, pickup mode, the shared long-press in-call fix) gets its own plan once Task 6 lands.

## Global Constraints

- Python `>=3.14,<3.15`.
- Commits: author and committer `librebuds <335394556+librebuds@users.noreply.github.com>` (repo-local config, already set; check with `git config --local user.email` before the first commit). Conventional-commit subjects. Trailer lines `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and `Claude-Session: https://claude.ai/code/session_01DFProuTtm1mSYxpRu2WD1w`.
- No em dashes in code, comments, docs or commit messages.
- No serial number or Bluetooth address from the owner's earbuds in any committed file. Test frames are built with `HuaweiSppPackage(...)` from decoded values; serials use `TESTSERIAL000001` / `TESTBUDSERIAL001`, addresses use `11 22 33 44 55 66`. Raw captures stay in `~/<workspace>/neo-captures/`.
- No edits to shared handler files (`openfreebuds/driver/huawei/handler/**`) except conflict resolution in Task 1. Mismatches are solved by Neo-local subclasses in `buds_neo.py` that only narrow, or by leaving the feature off.
- A handler or option is offered only if confirmed: each offered option written once, read back, seen to stick.
- Every live write is followed by restoring the snapshot value. The earbuds end the session exactly as the snapshot shows.
- Never stop, kill or uninstall the owner's OpenFreebuds. Ask the owner to quit it before live work.
- No push until `<owner-account>` has collaborator access on `librebuds/librebuds-windows`; never merge into `main` without the owner asking.
- Neo facts: Bluetooth name `HUAWEI FreeBuds Neo`, model code `BTFT0029`, RFCOMM channel 1, MAC passed on the command line only (`<MAC>`, never committed).

## Review Focus

1. **Owner renamed the earbuds in Windows.** Name lookup fails; the model-code probe must still pick the Neo driver from `BTFT0029`. Test in Task 3.
2. **Earbuds already set (from a phone) to a triple-tap code Neo reports but the app does not offer (4, 5, 6).** The handler must show the raw value without raising and keep offering only next/previous/off. Test in Task 4.
3. **Equalizer active preset outside the name table** (a stored custom preset or an id the device adds later). Show `preset_<id>`, no crash, other names intact. Test in Task 4.
4. **Neo's noise-control reply carries an extra TLV 2 (`05`) the Windows handler never asked about.** Mode and level must still decode as awareness / normal. Test in Task 4.
5. **Neo name table must not leak into other models.** The shared `KNOWN_BUILT_IN_PRESETS` stays without id 5 after the Neo handler runs, so FreeBuds 5/6 naming is unchanged. Test in Task 4.

---

### Task 1: Baseline, upstream merge, green tests

**Files:**
- Modify (conflicts only): `README.md`, `openfreebuds/driver/huawei/handler/__init__.py`
- Test: whole suite

**Interfaces:**
- Produces: branch `feat/freebuds-neo` containing `upstream/main`; a WSL dev env where `pdm run pytest` works; upstream's `OfbHuaweiAbstractTapActionHandler(w_in_call, options_map, w_known_only, w_linked)`.

- [ ] **Step 1: Init submodules and a Python 3.14 env in WSL**

Run: `cd ~/<workspace>/librebuds-windows && git submodule update --init && uv python install 3.14 && pdm use -f "$(uv python find 3.14)" && pdm install`
Expected: `vendor/librebuds/test-vectors` populated; pdm install ends without error.

- [ ] **Step 2: Baseline test run before the merge**

Run: `pdm run pytest -q`
Expected: all pass. Record the count in the journal. If anything fails before the merge, stop and report it; do not fix unrelated failures.

- [ ] **Step 3: Merge upstream**

Run: `git fetch upstream && git merge upstream/main`
Expected: conflicts in exactly `README.md` and `openfreebuds/driver/huawei/handler/__init__.py`. Resolve: README keeps the fork's text; `__init__.py` keeps every import from both sides, no duplicates (`OfbHuaweiActionLongTapHandler` is imported twice upstream; keep one). Then check that the fork-only handlers still sit on upstream's changed bases: `config_equalizer_built_in_only.py` (on upstream's new `config_equalizer.py`) and `dual_connect/no_unpair.py`.

- [ ] **Step 4: Tests after the merge**

Run: `pdm run pytest -q`
Expected: all pass, count = baseline + upstream's new tests (`test_buds7.py`, `test_state_in_ear.py`, macOS tests). A failure in a fork-only handler means the merge broke it semantically: fix inside that fork-only file, not in shared upstream code.

- [ ] **Step 5: Commit the merge**

`git commit` (merge commit, subject `merge: upstream OpenFreebuds main (FreeBuds 7, pinch, in-ear fix)`).

---

### Task 2: Handler-shaped read probe (live, read-only)

The Windows handlers ask differently from the Android app: equalizer reads TLV 1..8, gestures and ANC read TLV 1..2 only. This task settles, before any driver code, which reads Neo answers in the Windows shape.

**Files:**
- Commit: `scripts/debug/huawei_probe.py` (already written; `--handler-reads` mode sends the Windows handlers' exact requests)
- Output (not committed): `~/<workspace>/neo-captures/2026-12-14-probe-handler-reads.json`

**Interfaces:**
- Produces: the decision table below, filled, copied into the journal. Tasks 3 and 4 read it.

- [ ] **Step 1: Owner prep**

Ask the owner to quit OpenFreebuds (tray icon, Quit) and wear the earbuds connected to the PC. Do not stop the process yourself.

- [ ] **Step 2: Run the probe**

Run: `S='\\wsl.localhost\Ubuntu\home\<user>\<workspace>\librebuds-windows\scripts\debug\huawei_probe.py'; powershell.exe -NoProfile -Command "py -3.11 -I '$S' --handler-reads <MAC> 1" > ~/<workspace>/neo-captures/2026-12-14-probe-handler-reads.json`
Expected: `"connected": true`, a 01/07 reply first.

- [ ] **Step 3: Fill the decision table**

| Question | Answered how | Decision |
| --- | --- | --- |
| `win.equalizer` (2B/4A TLV 1..8) gets a reply with TLV 2 and 3? | yes / no | no: Neo EQ subclass overrides `on_init` to read TLV 2 only |
| `win.doubleTap` reply carries TLV 4 without asking? | yes / no | no: double tap `w_in_call=False` |
| `win.longPress` reply carries TLV 4? | yes / no | (in-call stays off on this branch regardless) |
| `win.anc` reply TLV 1 two bytes? | yes / no | no: ANC off until understood |
| `win.language` reply carries TLV 3 list? | yes / no | no: language off |
| `win.multipointHosts` answers with host rows? | yes / no | no: dual connect without host list |

- [ ] **Step 4: Commit the probe script**

```bash
git add scripts/debug/huawei_probe.py
git commit -m "chore(debug): read-only RFCOMM probe for HUAWEI earbuds"
```

---

### Task 3: Neo driver, mappings, identity tests

**Files:**
- Create: `openfreebuds/driver/huawei/driver/per_model/buds_neo.py`
- Modify: `openfreebuds/driver/huawei/driver/per_model/__init__.py` (export), `openfreebuds/driver/constants.py`, `openfreebuds/driver/huawei/model_codes.py`
- Test: `openfreebuds/driver/huawei/test/test_buds_neo.py`

**Interfaces:**
- Consumes: Task 2 decision table.
- Produces: `class OfbDriverHuaweiNeo(OfbDriverHuaweiGeneric)` with `__init__(self, address)`, `_spp_service_port = 1`, `handlers` list. The expected handler list lives in the test (`NEO_HANDLERS`), not in the driver.

- [ ] **Step 1: Write the failing tests**

```python
NEO_HANDLERS = [  # read-confirmed baseline; Task 5 adjusts after live writes
    "device_info", "battery", "anc_global",
    "gesture_double", "gesture_triple", "gesture_long_split", "gesture_swipe",
    "tws_auto_pause", "config_eq", "dual_connect",
]

def test_neo_driver_by_name():
    assert is_device_supported("HUAWEI FreeBuds Neo")
    assert DEVICE_TO_DRIVER_MAP["HUAWEI FreeBuds Neo"] is OfbDriverHuaweiNeo
    d = OfbDriverHuaweiNeo("00:11:22:33:44:55")
    assert d._spp_service_port == 1
    assert [h.handler_id for h in d.handlers] == NEO_HANDLERS

@pytest.mark.parametrize("code", ["BTFT0029", "btft0029", " BTFT0029 "])
def test_neo_driver_by_model_code(code):   # Review Focus 1: renamed earbuds
    assert driver_for_model_code(code) is OfbDriverHuaweiNeo

def test_neo_has_no_unconfirmed_handlers():
    d = OfbDriverHuaweiNeo("00:11:22:33:44:55")
    ids = {h.handler_id for h in d.handlers}
    assert ids.isdisjoint({"low_latency", "voice_language", "tws_in_ear", "config_sound_quality"})
    long_tap = next(h for h in d.handlers if h.handler_id == "gesture_long_split")
    assert long_tap.w_in_call is False and long_tap.w_right is True
    assert 18 not in long_tap._options_lt and 19 not in long_tap._options_lt  # w_extra_options off
```

- [ ] **Step 2: Run, expect failure**

Run: `pdm run pytest openfreebuds/driver/huawei/test/test_buds_neo.py -q`
Expected: FAIL, `ImportError` on `buds_neo`.

- [ ] **Step 3: Implement**

`buds_neo.py`: driver with docstring in the style of `buds_5.py` (confirmed/enabled, excluded and why, source: probes of 2026-12-14). Handlers in the order of `NEO_HANDLERS`: `OfbHuaweiInfoHandler()`, `OfbHuaweiBatteryHandler()`, `OfbHuaweiAncHandler(w_cancel_lvl=True, w_cancel_dynamic=True, w_voice_boost=True)` (provisional, Task 5 settles levels), `OfbHuaweiActionDoubleTapHandler(w_in_call=<Task 2>)`, `NeoTripleTapHandler()` (Task 4; use `OfbHuaweiActionTripleTapHandler()` until then), `OfbHuaweiActionLongTapSplitHandler(w_right=True)`, `OfbHuaweiActionSwipeGestureHandler()`, `OfbHuaweiConfigAutoPauseHandler()`, `NeoEqualizerHandler()` (Task 4; `OfbHuaweiEqualizerBuiltInOnlyHandler()` until then), `OfbHuaweiDualConnectNoUnpairHandler(w_auto_connect=False)`. Add `"HUAWEI FreeBuds Neo": OfbDriverHuaweiNeo` to `DEVICE_TO_DRIVER_MAP` and `"BTFT0029": OfbDriverHuaweiNeo` to `MODEL_CODE_TO_DRIVER`; export from `per_model/__init__.py`.

- [ ] **Step 4: Run, expect pass; full suite green**

Run: `pdm run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

`feat(driver): add HUAWEI FreeBuds Neo driver mapped by name and model code`

---

### Task 4: Neo-local handler subclasses and reply tests

**Files:**
- Modify: `openfreebuds/driver/huawei/driver/per_model/buds_neo.py`
- Test: `openfreebuds/driver/huawei/test/test_buds_neo.py`

**Interfaces:**
- Consumes: `OfbDriverHuaweiNeo` (Task 3), `FbDriverHuaweiGenericFixture(handlers, package_response_model)` from `openfreebuds.driver.huawei.driver.debug`, `HuaweiSppPackage.read_rq(cmd, types)` / `HuaweiSppPackage(cmd, [(type, bytes)])`.
- Produces: `class NeoEqualizerHandler(OfbHuaweiEqualizerBuiltInOnlyHandler)`, `class NeoTripleTapHandler(OfbHuaweiActionTripleTapHandler)`, both in `buds_neo.py`, both used by the driver.

Neo replies used below (decoded from the 2026-12-14 capture; no serials in them):
- Triple tap 01/26: TLV 1 `02`, TLV 2 `02`, TLV 3 `02 04 05 06 07 FF`.
- Equalizer 2B/4A: TLV 1 `01`, TLV 2 `05`, TLV 3 `05 02 03 09`, TLV 4 `05`, TLV 8 empty.
- ANC 2B/2A: TLV 1 `02 02`, TLV 2 `05`.
- Device info 01/07: TLV 3 `HL1SAKM2_Ver.A`, TLV 7 `HarmonyOS 6.1.0.196(F003H003C90)`, TLV 9 `TESTSERIAL000001`, TLV 10 `BTFT0029-000175`, TLV 15 `BTFT0029`, TLV 24 `TESTBUDSERIAL001`.
- Battery 01/08: TLV 1 `64`, TLV 2 `64 64 48`, TLV 3 `00 00 00`.

- [ ] **Step 1: Write the failing tests** (each builds a fixture with the handler under test and the Neo reply keyed on the handler's own read request)

```python
async def test_neo_triple_tap_offers_known_codes_only():
    # options == "tap_action_next,tap_action_prev,tap_action_off"
    # triple_tap_left == triple_tap_right == "tap_action_next"
    # handler.w_known_only is False  (writes keep waiting for the ACK)

async def test_neo_triple_tap_unknown_current_code():          # Review Focus 2
    # reply with TLV 1 = 04: triple_tap_left == 4 (raw), no exception, options unchanged

async def test_neo_equalizer_names():
    # equalizer_preset_options == "equalizer_preset_default,equalizer_preset_hardbass,equalizer_preset_treble,equalizer_preset_voices"
    # equalizer_preset == "equalizer_preset_default"
    # set_property("sound", "equalizer_preset", "equalizer_preset_default") sends 2B/49 with parameters {1: bytes([5])}

async def test_neo_equalizer_unknown_active_preset():          # Review Focus 3
    # TLV 2 = 0x0B, TLV 3 = 05 02 03 0B: equalizer_preset == "preset_11", other names intact

def test_neo_equalizer_leaves_shared_names_alone():             # Review Focus 5
    # after running test_neo_equalizer_names' flow: 5 not in config_equalizer.KNOWN_BUILT_IN_PRESETS

async def test_neo_anc_reply_with_extra_tlv():                 # Review Focus 4
    # Neo ANC reply: anc mode == "awareness", level == "normal"

async def test_neo_device_info_and_battery():
    # get_property("info", "device_model") == "BTFT0029"
    # get_property("battery", None) has global 100, left 100, right 100, case 72, is_charging "false"
```

If Task 2 found that Neo ignores the TLV 1..8 equalizer read, key the equalizer reply on `HuaweiSppPackage.read_rq(b"\x2b\x4a", [2])` and add `assert` that the handler's first sent frame is that read.

- [ ] **Step 2: Run, expect failure**

Run: `pdm run pytest openfreebuds/driver/huawei/test/test_buds_neo.py -q`
Expected: FAIL on the Neo subclasses (not defined / wrong names / raw codes in options).

- [ ] **Step 3: Implement the two subclasses in `buds_neo.py`**

- `NeoTripleTapHandler`: `options_map={-1: "tap_action_off", 2: "tap_action_next", 7: "tap_action_prev"}`, keeps `w_known_only=False`, and drops codes outside `options_map` from the published `triple_tap_options` only. Write path untouched.
- `NeoEqualizerHandler`: keeps the device's preset list (`w_presets=None`), names id 5 `equalizer_preset_default` and leaves every other id to the shared table, without mutating `KNOWN_BUILT_IN_PRESETS`. Custom presets stay off (inherited refusal). Read override only if Task 2 says so.
Wire both into `OfbDriverHuaweiNeo.handlers`.

- [ ] **Step 4: Run, expect pass; full suite green**

Run: `pdm run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

`feat(driver): Neo equalizer names and triple-tap options from the earbuds' own lists`

---

### Task 5: Live write session on the owner's PC, then lock the driver

**Files:**
- Create: `scripts/debug/live_check.py`
- Modify: `buds_neo.py` (final handler list and arguments, docstring), `test_buds_neo.py` (final `NEO_HANDLERS` and unconfirmed set)
- Output (not committed): `~/<workspace>/neo-captures/2026-12-14-live-session.md`

**Interfaces:**
- Consumes: `OfbDriverHuaweiNeo(address)`, its `start()`, `stop()`, `get_property(group, prop)`, `set_property(group, prop, value)`.
- Produces: `live_check.py <MAC> dump` (prints every property as JSON) and `live_check.py <MAC> set <group> <prop> <value>` (sets through the driver, stops it, starts a fresh driver, prints the property read back). Run with the Windows checkout's pdm venv.

- [ ] **Step 1: Windows checkout and env**

Run (PowerShell): `git clone \\wsl.localhost\Ubuntu\home\<user>\<workspace>\librebuds-windows %USERPROFILE%\src\librebuds-windows; cd %USERPROFILE%\src\librebuds-windows; git checkout feat/freebuds-neo; git submodule update --init; uv python install 3.14; uv tool install pdm; uv tool install rust-just; pdm use -f (uv python find 3.14); pdm install`
Expected: `pdm run pytest -q` green on Windows too. No `just prepare` (it runs winget installs system-wide).

- [ ] **Step 2: Write `live_check.py` and snapshot**

Run: `pdm run python scripts/debug/live_check.py <MAC> dump` and the read-only probe; save both under `~/<workspace>/neo-captures/` as the snapshot.
Expected: properties for every handler in `NEO_HANDLERS`.

- [ ] **Step 3: Confirm each write, restore after each**

For each row: set, read back, note, restore the snapshot value. Rows marked (owner) need the owner to say what they observed.

| Area | Writes to confirm |
| --- | --- |
| ANC | modes normal, cancellation, awareness; every cancellation level the handler offers; awareness voice_boost and normal. Keep only levels Neo stores. If the stored set does not match a flag combination, add `NeoAncHandler` with exact tables (test it in `test_buds_neo.py` first) |
| Double tap | each of pause, next, prev, assistant, off on left and right; in-call answer/off if enabled |
| Triple tap | next, prev, off |
| Long press | switch_anc, off; noise-control cycle options 1..4 |
| Swipe | change_volume, off (owner: volume changes) |
| Auto pause | off, on (owner: music pauses when a bud comes out) |
| Equalizer | each of default, hardbass, treble, voices |
| Dual connect | toggle off/on; host list. With the owner's phone online: preferred device and connect/disconnect. Without it: add `NeoDualConnectHandler` narrowing those actions away (test first) |
| Candidates | low latency on/off (owner), sound quality quality/connectivity, voice language en-GB/zh-CN, in-ear state (owner takes a bud out; watch for 2B/03 pushes). Each confirmed one joins the driver |

- [ ] **Step 4: Final probe equals snapshot**

Run the read-only probe again and diff against the snapshot (ignore battery).
Expected: no differences. Restore any before continuing.

- [ ] **Step 5: Lock the driver and tests (TDD)**

Update `NEO_HANDLERS` and the unconfirmed set in the test to the session's result first, run (FAIL), then update `buds_neo.py` handlers and docstring, run `pdm run pytest -q` (PASS).

- [ ] **Step 6: Commit**

`feat(driver): FreeBuds Neo settings confirmed on real earbuds` (body: what was confirmed, what is off and why), plus `scripts/debug/live_check.py`.

---

### Task 6: Windows portable build installed for the owner

**Files:**
- None committed (build output stays in `dist/`).

**Interfaces:**
- Consumes: Windows checkout from Task 5, pulled to the latest `feat/freebuds-neo`.
- Produces: `%USERPROFILE%\Apps\LibreBuds\librebuds_portable.exe`.

- [ ] **Step 1: Build**

Run (PowerShell, Windows checkout): `git pull; just test; just build win32_portable`
Expected: tests green; `dist\librebuds_<version>_<arch>_windows_portable.exe` exists. UPX missing is fine (no compression).

- [ ] **Step 2: Place it and hand over**

Copy the exe to `%USERPROFILE%\Apps\LibreBuds\librebuds_portable.exe`. Ask the owner to keep upstream OpenFreebuds quit with its autostart off, start LibreBuds, pick the Neo.
Expected (owner confirms): Neo recognised by name without the "Unsupported device" dialog; battery, noise control, gestures, equalizer and multipoint visible and working.

---

### Task 7: Journal, independent review, publish when allowed

**Files:**
- Create: `journal/2026-12-14-freebuds-neo.md`
- Modify: `README.md` (supported-model list, if the fork lists models; add Neo with what is confirmed)

- [ ] **Step 1: Journal**

Severity S3; what was done; the Task 2 decision table; live-session results; decisions and rejected alternatives (sync first, no shared-handler edits, unconfirmed off); gotchas (one RFCOMM client at a time, Windows handler read shapes differ from Android, repo-local identity, captures outside repos); follow-ups (extras plan, Android, upstream PR).

- [ ] **Step 2: Independent review of the branch diff against `main`**

Fresh reviewer (agent code review). Fix confirmed findings, re-run `pdm run pytest -q`.

- [ ] **Step 3: Commit**

`docs: journal for FreeBuds Neo support`

- [ ] **Step 4: Push (only once access exists)**

Check: `gh api repos/librebuds/librebuds-windows --jq .permissions.push` returns `true`. Then `git push -u origin feat/freebuds-neo` and confirm CI starts. Otherwise report that the branch is local only.
