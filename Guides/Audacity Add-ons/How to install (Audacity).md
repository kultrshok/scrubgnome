# Scrubgnome — Audacity Add-ons: Install & Use

Two Audacity plug-ins find aircraft flyovers in a recording. Audacity: <https://www.audacityteam.org>.

| Plug-in | Function |
|---|---|
| Label Jet Flyovers | Marks each flyover with a label; audio unchanged |
| Jet Flyover Suppressor | Lowers the volume during each flyover |

> [!NOTE]
> The plug-ins only detect and attenuate. Removing inaudible tones and hidden tags requires the Scrubgnome application.

## Contents

- [Preparing the audio](#preparing-the-audio)
- [1. Install](#1-install)
- [2. Enable](#2-enable)
- [3. Label flyovers](#3-label-flyovers)
- [4. Suppress flyovers](#4-suppress-flyovers)
- [Settings](#settings)
- [Troubleshooting](#troubleshooting)

## Preparing the audio

Audacity cannot open a phone `.mp4` without additional setup. Existing `.wav`, `.mp3` and `.flac` files open directly.

1. Run **Launch Scrubgnome**.
2. Load the clip.
3. Select **Export WAV for Audacity**.
4. In Audacity, open the `.wav` with **File ▸ Open**.

---

## 1. Install

Copy `Label Jet Flyovers.ny` and `Jet Flyover Suppressor.ny` from this folder to the Audacity plug-ins folder.

| System | Folder |
|---|---|
| Windows | `C:\Program Files\Audacity\Plug-Ins` (approve the permission prompt) |
| macOS | `~/Library/Application Support/audacity/Plug-Ins` |
| Linux | `~/.audacity-files/plug-ins` or `/usr/share/audacity/plug-ins` |

## 2. Enable

1. Restart Audacity.
2. Open **Tools ▸ Plugin Manager** (older versions: **Tools ▸ Add / Remove Plug-ins**).
3. Select both plug-ins, select **Enable**, then **OK**.
4. Restart Audacity if the menus do not update.

## 3. Label flyovers

1. Select the whole track (`Ctrl+A`; `Cmd+A` on macOS).
2. Open **Analyze ▸ Label Jet Flyovers**, adjust the settings and select **OK**.

A label track marks each detected pass with `flyover`.

## 4. Suppress flyovers

1. Select the track or a region.
2. Open **Effect ▸ Jet Flyover Suppressor**, set the reduction and fades and select **OK**.
3. Play with **Space**; undo with `Ctrl+Z`.

> [!NOTE]
> The reduction is broadband. All sound is attenuated while the aircraft passes.

## Settings

| Setting | Effect | Initial value |
|---|---|---|
| Flyover sensitivity (dB above baseline) | Lower values detect fainter and more flyovers | 4 |
| Minimum flyover length (seconds) | Ignores short low-frequency sounds | 2 |
| Low/high split frequency (Hz) | Upper edge of the rumble band | 500 |
| Reduction (dB), suppressor only | Amount of attenuation | 12 |
| Fade in/out (seconds), suppressor only | Ramp time | 0.5 |

A flyover is detected as a rise of low-frequency sound above the clip's normal level lasting a few seconds. Steady low sounds do not trigger detection.

## Troubleshooting

| Symptom | Resolution |
|---|---|
| Plug-ins not in the menus | Check the folder, enable them in Plugin Manager and restart |
| No flyovers found | Lower the sensitivity to 2 or 3 and select the whole track |
| Voices or music flagged | Lower the split frequency to 150 to 250 Hz |
| Attenuation too strong | Lower the reduction or lengthen the fades |
| `.mp4` does not open | Use **Export WAV for Audacity** |
