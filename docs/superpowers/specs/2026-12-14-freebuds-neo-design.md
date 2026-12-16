# FreeBuds Neo support for LibreBuds for Windows

Date: 2026-12-14. Severity: S3 (new user-visible feature across several files).

## Intent

The owner has a pair of HUAWEI FreeBuds Neo and wants to use them from Windows with LibreBuds for
Windows (this fork of OpenFreebuds). Today neither this fork nor upstream OpenFreebuds 0.18.1
knows the model: upstream shows "Unsupported device" and asks the user to force a profile.

The outcome is a Windows build of this fork, installed on the owner's PC, that recognises the Neo
and offers every control it can drive with the handlers that already exist. Neo-only extras are
built in parallel on a side branch. Android support for Neo (main LibreBuds repo) is a separate,
later piece of work with its own design.

## Goals

1. Merge upstream `melianmiko/OpenFreebuds` `main` (5 commits ahead: FreeBuds 7, pinch handler,
   in-ear fix, Pillow 13, macOS packaging) into the fork before adding Neo.
2. Add a Neo driver built only from existing handlers, mapped by Bluetooth name and by model code.
3. Every handler enabled for Neo is confirmed live against the owner's earbuds, read and write.
4. Tests that pin Neo's real replies and the handler choices.
5. A Windows portable build of the fork running on the owner's PC.
6. Side branch: new handlers and settings UI for the Neo extras (see Extras track).

## Non-goals

- Android support for Neo (next design, main repo `librebuds/librebuds`).
- Publishing a fork release, or a PR to upstream OpenFreebuds. Both are follow-ups once Neo works.
- Popup or case art: the Windows app has none.
- Other models.

## Anti-goals (failure even if it "works")

- A handler enabled for Neo that was not confirmed on the real earbuds. Unconfirmed means off.
- Menus that offer gesture actions Neo did not report as supported.
- Any serial number or Bluetooth address from the owner's earbuds in a commit. Both repos are public.
- The owner's work email in any commit. Commits use the project identity (see Constraints).
- The owner's earbuds left in a different state than before testing.
- Uninstalling or breaking the owner's upstream OpenFreebuds install.

## What we know about the Neo (read-only probe, 2026-12-14)

Read requests only, sent from the owner's Windows PC with Python over RFCOMM channel 1 to the
paired earbuds. No writes were sent.

- Probe script: `scripts/debug/huawei_probe.py` (next to `huawei_pkg_parse.py`). Standalone, no
  dependencies, MAC and channel passed as arguments. It already reads everything this design writes,
  extras included (2B/B4 keys, 2B/46, 2B/42). Run with Windows Python:
  `py -3.11 huawei_probe.py <MAC> 1`.
- Raw log: `~/<workspace>/neo-captures/2026-12-14-probe-readonly.json` (WSL home, outside every repo,
  because it holds serials and addresses). Full raw frames, hex with length and CRC, per request.
  The Neo tests can be written from it before the live session.

| Item | Reply |
| --- | --- |
| Bluetooth name | `HUAWEI FreeBuds Neo` |
| RFCOMM channel | 1 (SPP answered on 1) |
| Model code (01/07 TLV 15) | `BTFT0029`; TLV 10 `BTFT0029-000175` |
| Hardware (TLV 3) | `HL1SAKM2_Ver.A` or `HL1SAKM_Ver.A`: the string varies between reads on the same earbuds (corrected after the live session) |
| Firmware (TLV 7) | `HarmonyOS 6.1.0.196(F003H003C90)` |
| Battery 01/08 | global 100, L/R/case 100/100/72, none charging |
| Noise control 2B/2A | TLV 1 = `02 02` (level 2, mode 2: awareness, normal), TLV 2 = `05` |
| Wear detection 2B/11 | on |
| Equalizer 2B/4A | active 5, offered `05 02 03 09` (default, bass, treble, voice), TLV 8 empty (no custom presets stored) |
| Double tap 01/20 | L/R 1, supported `1 7 2 0 -1`, in-call 0, in-call supported `0 -1` |
| Triple tap 01/26 | L/R 2, supported `2 4 5 6 7 -1` |
| Long press 2B/17 | L/R 10, supported 0..10, 14, 15, 17, 20, -1; in-call 0, in-call supported `0 -1` |
| Noise-control cycle 2B/19 | L/R 2, supported 1..10 |
| Swipe 2B/1F | L/R 0, supported `0 1 -1` |
| Multipoint 2B/2F | on |
| Low latency 2B/6C | support TLV 3 = 0 (present, not the dynamic variant), state off |
| Sound quality 2B/A3 | capability 1, value 0 (connectivity) |
| Voice language 0C/02 | `zh-CN,en-GB`, TLV 4 = 1 |
| Feature abilities 2B/B3 | 0x02, 0x07, 0x09, 0x0B, 0x11, 0x16, 0x19, 0x25, 0x29, 0x36 present |
| HD call 2B/46 / pickup 2B/42 | on / 0 |
| Single-earbud ANC, drop detection | on / on |
| Head gestures | off, nod 1, shake 2 |
| Rest reminder, adaptive volume, ear tips | no answer |
| Unsolicited on connect | 01/06 twice, one 2B/AC |

## Constraints

- Python `>=3.14,<3.15` (pyproject). The owner's Windows has 3.11 and 3.13; 3.14 comes from `uv`.
- Only one client can hold the earbuds' RFCOMM channel 1. Upstream OpenFreebuds must be quit (and its
  autostart off) while the fork runs.
- Fork tests replay shared vectors from the SHA-pinned `vendor/librebuds` submodule. Neo tests live in
  the fork itself (like upstream's `test_buds7.py`), so this work does not depend on a main-repo push.
- Commits: author and committer `librebuds <335394556+librebuds@users.noreply.github.com>` (repo-local
  git config, already set). Conventional-commit subjects as in history. No em dashes anywhere.
- Pushing: pushes go through the owner's `<owner-account>` GitHub account. `librebuds` is a separate user
  account, and `<owner-account>` is not yet a collaborator on `librebuds/*`; the owner sends the invite from
  `librebuds`, then the invite is accepted as `<owner-account>`. Until then everything stays local. Commit
  author stays the `librebuds` noreply identity either way. The owner's own build is made locally on
  Windows and does not depend on pushing.
- Base rulesets: S3 needs new tests, an independent review pass, and a journal entry. The AZDO
  work-item rule does not apply: this is a personal GitHub project with no AZDO project, and filing
  it into the employer's AZDO would be wrong. The severity and journal live in this repo instead.

## Approaches considered

1. **Sync fork with upstream, add Neo to the fork, build locally (chosen).** Owner gets a build they
   control; fork stops drifting; FreeBuds 7 and the pinch handler come along.
2. Add Neo to the fork without syncing. Faster today, but drift grows and the later merge gets harder.
3. Neo as an upstream PR only. Keeps the installed upstream app, helps everyone, but shipping depends
   on the upstream maintainer. Kept as a follow-up: the driver file ports over.

Scope chosen inside approach 1: first build uses existing handlers only ("A"); extras run in parallel
on a side branch.

## Design

### Branches

- `feat/freebuds-neo` off fork `main`: upstream merge, Neo driver, tests, this doc, journal.
- `feat/freebuds-neo-extras` off `feat/freebuds-neo` after the driver lands: new handlers and UI.
- Once `<owner-account>` has push access, both branches are pushed to `librebuds/librebuds-windows` as
  branches (CI runs on push). Nothing is merged into the fork's `main` without the owner asking.

### Step 1: upstream merge

`git merge upstream/main` into `feat/freebuds-neo`. Dry run shows two conflicts:
`README.md` (keep the fork's LibreBuds README, take nothing user-visible from upstream's that
contradicts it) and `openfreebuds/driver/huawei/handler/__init__.py` (keep both sides' imports).
Everything else auto-merges. `just test` green before the merge (baseline) and after it.
Submodules must be initialised first (`git submodule update --init`).

### Step 2: Neo driver

New `openfreebuds/driver/huawei/driver/per_model/buds_neo.py`, class `OfbDriverHuaweiNeo`, exported
like the others. Mapped in `driver/constants.py` (`"HUAWEI FreeBuds Neo"`) and in
`driver/huawei/model_codes.py` (`"BTFT0029"`). `_spp_service_port = 1` (confirmed). Docstring in the
style of `buds_5.py`: what is confirmed and enabled, what is excluded and why.

Do not copy `buds_pro_3.py`. Each handler argument follows Neo's own replies.

**What "confirmed" means.** Per write path and per offered option: every option the Neo UI offers is
written once, read back, and seen to stick (plus, where it matters, observed by the owner). A read
alone confirms only the displayed value. Options that were not confirmed are not offered.

**Shared handlers stay untouched on `feat/freebuds-neo`.** Shared handler files are used by many
drivers, so editing one widens the change, the regression risk and the upstream review. On this
branch a mismatch between a shared handler and Neo is solved in one of two ways only:
1. a Neo-local subclass, inside `buds_neo.py`, that only narrows (fewer options, a write path removed,
   a display name added); or
2. the feature stays off for Neo.
Fixes to shared handlers that Neo needs (below) go to `feat/freebuds-neo-extras` with regression
tests for the other drivers that use them.

Known mismatches, found by reading the handlers:
- Long press split reads only TLV 1 and 2 and decodes the in-call value from the wrong TLV, so in-call
  cannot pass a read check. On this branch: `w_in_call=False`. Shared fix on the extras branch.
- Dual connect also sends preferred-device (2B/32) and connect/disconnect (2B/33). Those need a
  second host paired with the Neo and online (the owner's phone). With it: confirm and keep. Without
  it: a Neo-local subclass hides those actions, keeping the toggle and the host list.
- Triple tap codes 4, 5 and 6 have no confirmed meaning. A Neo-local subclass offers only the codes
  with known names (2, 7, -1), keeping the write acknowledgement (no switch to upstream's
  fire-and-forget `w_known_only`).
- ANC level flags only express fixed level sets. If Neo stores a subset, a Neo-local subclass sets
  the exact option tables.
- Equalizer: keep the device's preset list, add Neo's display names (5 default, 2 bass, 3 treble,
  9 voice) in a Neo-local subclass, without touching the shared `KNOWN_BUILT_IN_PRESETS`.

| Handler | Starting choice | Settled by |
| --- | --- | --- |
| Info, Battery | on | already confirmed by the probe |
| ANC | modes off/cancellation/awareness; level options decided live | write each mode and level, read back, keep the ones Neo stores; awareness levels 1 (voice boost) and 2 (normal) likewise |
| Double tap | `w_in_call=True` | handler's option table must cover only `1 7 2 0 -1` and in-call `0 -1`; confirm writes |
| Triple tap | on | compare handler table to `2 4 5 6 7 -1`; offer only the intersection, name unknown codes only if their meaning is confirmed |
| Long press split | `w_right=True`, `w_in_call=False`, `w_extra_options=False` | Neo reports no 18/19; confirm switch-ANC and noise-cycle writes; in-call after the shared fix |
| Swipe | on | handler offers 0 and -1, both in Neo's list |
| Auto pause (wear) | on | write off/on, read back |
| In-ear state | decided live | needs 2B/03 pushes: take a bud out and watch for them |
| Equalizer | built-in only (`OfbHuaweiEqualizerBuiltInOnlyHandler`), list from device | custom presets stay off unless a custom write is confirmed live and restored; follows the FreeBuds 5/6 precedent (`1fd967f`) |
| Dual connect | `OfbHuaweiDualConnectNoUnpairHandler(w_auto_connect=False)` | confirm toggle and host list; preferred and connect/disconnect need the phone online (see above); auto-connect only if the host list carries it |
| Low latency | decided live | toggle on, read back, toggle off |
| Sound quality | decided live | write 1, read back, restore 0 |
| Voice language | decided live | the handler writes 0C/01; include only if a write is confirmed and restored |

### Live verification protocol

1. Owner quits upstream OpenFreebuds. Earbuds in ears, connected to the PC.
2. Snapshot: run the read-only probe again and keep the output (outside the repo).
3. For each write: send it through the fork's own handler (run from source on Windows), read back,
   note the result, restore the snapshot value. Writes that a human must observe (a gesture
   actually doing what it says, auto pause pausing music, low latency) get a short ask to the owner.
4. Final probe: compare against the snapshot. Any difference is restored before finishing.
5. Results recorded in the journal and in the driver docstring.

### Tests

New `openfreebuds/driver/huawei/test/test_buds_neo.py`, in the style of upstream's `test_buds7.py`:
- the name map and the model-code map resolve to `OfbDriverHuaweiNeo`;
- the driver's handler list matches the confirmed set;
- the captured Neo replies (device info, battery, ANC, gestures, equalizer) decode to the expected
  properties through the handlers.

Captured frames are scrubbed before they enter a test: TLV 9 and TLV 24 (serials) take the
placeholders the existing vectors use (`TESTSERIAL...`, `TESTBUDSERIAL...`); TLV 27, 0x1D, 0x1E,
0x20 and 0x22 (Bluetooth addresses) take `11 22 33 44 55 66` style placeholders; the length and
CRC-16/XMODEM are recomputed.

### Windows build

- A Windows-side checkout (`%USERPROFILE%\src\librebuds-windows`) that pulls from the WSL clone,
  because pdm and PyInstaller on a `\\wsl.localhost` path are unreliable.
- Toolchain via `uv`: Python 3.14, `pdm` and `rust-just` as uv tools. Nothing installed system-wide.
- `just prepare`, `just test`, then `just build win32_portable`, as CI does.
- The portable folder goes to `%USERPROFILE%\Apps\LibreBuds`. Upstream OpenFreebuds stays installed;
  the owner turns off its autostart so the two do not fight over the earbuds.

### Extras track (side branch, parallel)

New handlers, each with Qt settings rows following the existing module pattern (upstream's pinch
handler and `module_geatures.ui` change is the closest example):

| Extra | Protocol (from the Android app) |
| --- | --- |
| Single-earbud ANC | 2B/B4 key 0x05, ability TLV 0x07 |
| Drop detection | 2B/B4 key 0x07, ability TLV 0x09 |
| Head gestures (nod, shake) | 2B/B4 key 0x0B, TLV 3/4 actions, ability TLV 0x0B |
| HD calls | 2B/46 read, 2B/45 write |
| Pickup mode | 2B/42 read, 2B/41 write |

Also on this branch: the shared long-press fix (request and decode the in-call TLV), with regression
tests for every driver that uses `OfbHuaweiActionLongTapSplitHandler`.

The protocol for every extra is already written in the main repo's Kotlin codec
(`android/protocol/.../command/FeatureSwitch.kt`, `SimpleSwitches.kt`, `Gestures.kt`); port from there.
A feature-switch handler sends the ability query (2B/B3) once and enables only features Neo offers.
Same verification protocol and restore rule. Merged into the owner's build only after each is
confirmed.

### Journal

`journal/2026-12-14-freebuds-neo.md`: severity, what was done, decisions and rejected alternatives,
gotchas (channel, identity, scrubbing), follow-ups. Independent review pass on the diff before the
build is handed over.

## Left to the builder

- Exact test structure and fixture style, matching what upstream did for FreeBuds 7.
- Merge resolution details inside the two conflicting files, within the rules above.
- Names of the extras' handlers and UI strings, following existing naming.

## Follow-ups (not in this design)

- Android: full `profiles/freebuds-neo.json` (add SKU `BTFT0029`), Neo vectors in `test-vectors/`,
  README row, verified dates after an on-phone round.
- Publishing: merge to the fork's `main` and cut a release.
- Upstream PR with the Neo driver and tests only.
