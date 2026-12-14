# 2026-12-14 HUAWEI FreeBuds Neo support

- Work item: none (owner request)
- Severity: S3
- Repo / branch: librebuds/librebuds-windows / feat/freebuds-neo

## What

- Merged upstream OpenFreebuds main into the fork first (FreeBuds 7, pinch handler, in-ear fix).
- Added `OfbDriverHuaweiNeo` (`per_model/buds_neo.py`), mapped by Bluetooth name "HUAWEI FreeBuds Neo" and by model code `BTFT0029`.
- Two Neo-local subclasses, shared handlers untouched:
  - `NeoTripleTapHandler`: offers next, previous and off only (the Neo also reports codes 4, 5, 6 with unknown meaning); writes still wait for the ACK.
  - `NeoEqualizerHandler`: built-in presets from the device's own list (5, 2, 3, 9) with names; id 5 and id 1 show as the default preset.
- Debug tools: `scripts/debug/huawei_probe.py` (read-only RFCOMM probe, Android-shaped and Windows-handler-shaped reads) and `scripts/debug/live_check.py` (dump, set with read-back from a fresh connection, watch).
- Windows portable build installed for the owner.

## Why

The owner's FreeBuds Neo showed "Unsupported device" in OpenFreebuds. Windows first (this fork), Android later.

## Probe findings (handler-shaped reads, all answered)

| Question | Answer | Decision |
| --- | --- | --- |
| Equalizer 2B/4A TLV 1..8 | yes: TLV2 active, TLV3 `05 02 03 09`, TLV4 `05`, TLV8 empty | no read override |
| Double tap 01/20 sends TLV 4 unasked | yes: `00` (answer), TLV6 `00 FF` | in-call on |
| Long press 2B/17 TLV 4 | yes, plus TLV 9/10 | in-call stays off (shared handler decodes the wrong TLV) |
| ANC 2B/2A TLV1 two bytes | yes, plus TLV2 `05` | ANC on |
| Language 0C/02 TLV3 list | yes: `zh-CN,en-GB`, TLV4 `01` | see below |
| Multipoint hosts 2B/31 | yes, host rows | full dual connect |

## Live write session (set, fresh read-back, restore)

- Stick: ANC 3 modes, cancellation comfort/normal/ultra/dynamic, awareness voice boost/normal; double tap L/R x5 and in-call; triple tap; long press off/switch ANC; noise cycle x4; swipe; auto pause; EQ x4; multipoint on/off, preferred device, connect, disconnect; low latency; sound quality.
- Voice language: write accepted (normal ACK) but nothing reports the current language, so read-back cannot confirm it.
- Owner-observed: swipe changes volume; in-ear state flips on 2B/25 pushes (one byte per bud).
- Final probe equals the pre-write snapshot except: EQ active id 1 -> 5, and the owner's chosen preferred device. Both ids show as default; that 1 means default is inferred from the Android profiles of other models, not observed on the Neo.

## Decisions

- Sync with upstream before adding the Neo, so the driver builds on the current handlers.
- No shared-handler edits on this branch; Neo-local subclasses only narrow.
- Unconfirmed means off. Off on this branch: low latency and sound quality (suspects for the media-control drop below), voice language (no read-back), long-press in-call.
- Kept the auto pause switch and the multipoint toggle on: both writes stick and read back. Pausing on removal was not seen in the session (media controls were down at the time), and the README says so.
- Rejected: copying the FreeBuds 5/6 or Pro 3 driver. The Neo's replies differ (triple-tap codes, EQ ids, gesture lists), so the driver follows its own probe.

## Gotchas

- Only one RFCOMM client can hold channel 1. With OpenFreebuds running, the probe timed out (WinError 10060). The earbuds must also be connected to the PC, not just paired.
- The Windows handlers ask with different TLV shapes than the Android app (EQ reads TLV 1..8, gestures TLV 1..2). Probe in the handler's shape before trusting an Android capture.
- TLV 127 `00 01 86 A0` (100000) on a write reply is the normal success ACK, not an error.
- The device-info hardware string varies between reads on the same earbuds: `HL1SAKM2_Ver.A` and `HL1SAKM_Ver.A`.
- The equalizer can report active id 1, which is not in its own list; treat it as default (the Android profiles map 0, 1 and 5 to default).
- With one bud out, the earbuds push ANC off (2B/2A `00 00`) and restore it when the bud goes back.
- During the write session, media controls stopped reaching the PC: double tap gave a double tone instead of pausing, swipe changed the earbuds' own volume instead of the Windows volume, and removing a bud did not pause. Audio kept playing. Saved settings were unchanged. Suspects, all toggled before it was noticed: multipoint off/on, low latency, sound quality (2B/5E pushes follow that write). A Windows Bluetooth disconnect/connect restored double tap and swipe volume (owner-confirmed).
- `OfbHuaweiStateInEarHandler` publishes `false` at start until the first push, even while worn.
- `live_check set` waits 2 s before stopping the driver; stopping right after a multipoint write leaves the handler's refresh task failing with "Can't send package before SPP start".
- Tests need `pdm run pyuic6 ./openfreebuds_qt/designer/` first (`just test` does it).
- Windows git refuses to clone from `\\wsl.localhost` (dubious ownership); clone from the WSL side into `/mnt/c/...`.
- Commits use the repo-local librebuds noreply identity. Raw captures (serials, addresses, host names) stay outside the repos.
- Unhandled pushes seen: 2B/AC on connect, 2B/5E after sound-quality writes. 01/27 and 2B/36 also arrive; in the driver the battery and multipoint handlers take them, only the raw probe ignores them.
- The portable exe keeps its settings in `data\` next to the exe. Installed builds share `%APPDATA%\openfreebuds` with upstream OpenFreebuds, and auto select only switches on a different address, so a supported name saved there under a substitute profile (for example "FreeBuds Studio" for the Neo's address) is never re-detected.

## Follow-ups

- Bisect the media-control drop (multipoint toggle, low latency, sound quality) with the owner; enable low latency and sound quality if they are cleared. Recheck that removing a bud pauses, now that media controls are back.
- Auto select: also switch when the saved name differs from a supported paired name at the same address.
- The portable build's first start did not pick up the connected Neo on its own; the owner selected it by hand. `bt_list_devices` sees it as connected and supported, and nothing imports the old settings file, so the cause is open (possibly the earbuds were still reconnecting).
- Extras branch `feat/freebuds-neo-extras`: single-bud ANC, drop detection, head gestures, HD call, pickup mode, the long-press in-call fix, triple-tap codes 4/5/6, the wider long-press list.
- Android: fill `profiles/freebuds-neo.json` from these findings.
- Upstream PR to OpenFreebuds once the branch is reviewed.
- Push `feat/freebuds-neo` once the owner's account has push access to librebuds/librebuds-windows.
