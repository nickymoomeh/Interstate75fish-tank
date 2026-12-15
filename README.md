# Fish Tank Offline

An animated 128 × 64 aquarium for Pimoroni Interstate 75 W (RP2350), driving two 64 × 64 HUB75 panels side by side. Runs without internet access, accounts, credentials, or network packages.

The shared aquarium renderer is preserved: resident fish and visitors, jellyfish, night anglerfish and ghost, submarine variants, bubbles, animated foliage/coral, snail, hermit crab, oyster/pearl, treasure chest, day/night palettes and feeding animations. Cached backgrounds retain the existing repeating foliage loop. Feeding starts at local :15 and :45 for 28 seconds. Target frame rate is 15 FPS; actual board performance has not been measured for this variant.

## Installation

1. Use Pimoroni MicroPython firmware for your exact Interstate 75 W RP2350 board, including `interstate75`, PicoGraphics and HUB75 support. The source runtime targeted firmware v0.0.5; this variant still requires physical acceptance testing. See [firmware releases](https://github.com/pimoroni/interstate75/releases) and [Pimoroni's setup guide](https://learn.pimoroni.com/article/getting-started-with-interstate-75). Generic Pico firmware is insufficient.
2. Back up the board's current files over USB. Use a clean filesystem for this standalone project; an existing connected installation may leave network startup code or credentials behind. Keep Pimoroni's supplied `boot.py`, which configures the firmware heap. Inspect any custom `boot.py` for old application/network startup code.
3. With Thonny's MicroPython USB connection, stop the running application and copy these seven files to the board root: `main.py`, `runtime.py`, `aquarium.py`, `tank_clock.py`, `tank_controls.py`, `tank_settings.py`, `backgrounds.bin`. Copy `main.py` last. No other project files are needed on the board.
4. Reset the board. Hold A to set local time. Reset the clock after a complete power loss.

Use the correct panel wiring and a suitable regulated 5V supply per Pimoroni's guide. `BRIGHTNESS = 0.8` in `runtime.py` scales colours; it is not a current limiter. Size power and wiring for the panels and avoid backfeeding between supplies.

## Board controls

| Action | Aquarium | Settings editor |
| --- | --- | --- |
| Tap A | Launch submarine; alternate direction and cycle colours | Advance hour (23 → 00), or toggle extra dimming on its page |
| Tap B | Cycle automatic → day → night → automatic | Advance minute (59 → 00), or toggle extra dimming on its page |
| Hold A for 1.2 seconds | Open clock/dimming editor | Next page; on the final page, save and return |
| Hold B for 1.2 seconds | Toggle clock overlay | Cancel edits and return |

Hold B on the aquarium screen to show or hide a compact 24-hour HH:MM clock in the top-left corner, drawn in front of all aquarium objects. The overlay starts hidden after each restart. An unset clock displays `--:--`; hold A to set it.

Holds do not emit an extra tap. The buttons use 40 ms debounce. Release between actions. Animations are hidden during editing and resume at elapsed animation time. Automatic night hours are 20:00–06:59; an unset clock starts in night mode. Manual palette overrides remain until cycled back to automatic or reset.

The settings pages are **local time → extra dimming ON/OFF → dim start → dim end**. Hold A to advance, release, then hold again. On the final page hold A to save everything; hold B on any page cancels all pending edits. Times use 24-hour hours/minutes; different start and end times are required. The start is included and the end excluded; intervals may cross midnight. The default is extra dimming enabled from 20:30 to 07:00. This is separate from the fixed 20:00–07:00 night palette. Manual day/night overrides still suspend automatic dimming.

Dimming preferences are saved in a small `.tank-dim` file only when changed and explicitly saved. They survive reboot and loss of power. Corrupt or missing preferences use the defaults. Changing only dimming does not set an unset clock or reset its seconds. Clock edits still reset seconds when saved; the clock itself is not persisted to flash.

The RTC stores local wall time. There is no timezone conversion or automatic daylight-saving adjustment; use the buttons when clocks change. Setting an unset RTC supplies a nominal date solely for midnight rollover. No accurate calendar date is claimed. The clock should survive a normal soft reset while powered; no battery-backed retention is assumed. After loss of power, set it again. No flash writes are used for clock settings, and saved hours/minutes are not replayed as if time had stopped during an outage.

## Desktop preview and checks

Python 3 with Tkinter and Pillow can run `python3 emulator.py`. Install Pillow with `python3 -m pip install Pillow` if needed. Preview keys: Space pause, N day/night, A automatic, S submarine, F feed, P performance, Esc quit. The preview uses the same scene engine; it does not emulate the physical clock editor or board performance.

Run `python3 -m unittest discover -s tests -v` from this directory. Rebuild the included background asset using `python3 bake_backgrounds.py`; it is generated from the renderer, with palette and payload integrity checks. A damaged or absent asset triggers the procedural background fallback.

See [RELEASE.md](RELEASE.md) for licensing and release gates and [VALIDATION.md](VALIDATION.md) for test scope. Licensed under MIT; see LICENSE. This is a release candidate pending board checks and final provenance review.

## Marine visitors and startup memory

Octopuses and upright seahorses visit in both day and night mode, each cycling
through six colour schemes. Octopuses pulse forward with animated arms for
44 seconds every six minutes (first visit at 3:25 after startup). Seahorses drift
and bob for 56 seconds every 4:50 (first visit at 1:35). Hermit shells also cycle
through six colours, and the night anglerfish has a larger warm lure with a white
centre and soft halo. The desktop emulator uses the same artwork and schedules.

Startup collects unused import/compiler memory and loads the four baked
backgrounds before creating the display and palettes, with collections before
large allocations. This ports the startup-memory fix verified on the connected
installation; the offline build still needs its own physical acceptance checks.
The existing `backgrounds.bin` remains compatible. To update an existing offline
installation from this version, copy `aquarium.py` and `runtime.py` over USB, then
reset. No Wi-Fi, NTP, dashboard or remote updater is included.

The sea snail is drawn in front of the opening oyster and other bottom visitors.
Hermit shells retain shaded coloured fills, with emissive coloured edges that
stay bright at night. These changes require only `aquarium.py`; the existing
background asset remains compatible.

Feeding guests now approach and follow individual falling pellets, close the gap
for a bite, then depart continuously. Assigned pellets disappear at mouth contact.
The :15/:45 schedule and 28-second event duration are unchanged. The emulator
uses the same movement; press F to preview feeding without waiting for a slot.

Jellyfish now share the longer, flowing tentacle geometry in day and night modes;
daytime tendrils include pale highlights for visibility against lighter water.
The nocturnal angler lure has a dim outer glow and a gently breathing inner halo.
Hermit shells now cycle through twelve shaded/glowing colour schemes and six
resting sites, keeping each site fixed through arrival, approach and departure.
Existing palette indices and baked backgrounds are unchanged; update only
`aquarium.py`. Physical-board appearance and timing still need checking.

### Snail colours and late-evening brightness

Sea snails use eight muted shell/body combinations, one per crossing, sharing
the existing poses and keeping the glowing outline and moving pupils. The colour
data occupies 32 bytes (plus normal Python object overhead), without per-variant
sprites or full palette lookup tables.

Automatic night mode still starts at 20:00. At 20:30, scene RGB brightness halves
from the configured 80% to 40%, returning to 80% at 07:00. This includes emissive
accents and the offline clock overlay. It uses the current local clock (UK time
in the connected build, manually set local time in the offline build). An unset
clock or manual day/night override leaves brightness at its normal setting.
Clock/IP settings screens retain their own display colours for readability.

The dimming transition replaces the existing pen bank after releasing it and
collecting unused memory; no additional bank is retained for the nightly setting.
The cold-start allocation fixes remain in place. Update `aquarium.py` and
`runtime.py`; no background asset change or firmware reflash is required. Host
checks cover scheduling boundaries, overrides, palette scaling and redraws;
physical cold startup, appearance and timing still need confirmation on the board.

### Updating the offline settings screen

This update requires `tank_settings.py` and `runtime.py`. Copy the new settings
module **before** the runtime; the existing aquarium and backgrounds can stay.
From this public repository checkout with USB connected:

```sh
mpremote connect auto fs cp tank_settings.py :tank_settings.py
mpremote connect auto fs cp runtime.py :runtime.py
mpremote connect auto reset
```

Hold A to open settings. Example: to disable the extra dimming, hold A again to
reach EXTRA DIMMING, tap either button until OFF, then advance through DIM START
and DIM END and hold A on DIM END to save. To change its hours, use tap A for the
hour and tap B for the minute on either time page. Preferences apply on return to
the aquarium. The private repository is unchanged by this public settings update.
The desktop emulator previews the scene and does not emulate the board editor.

### Whole-tank feeding

At :15 and :45, all six main residents plus the green fish and goldfish now
approach individual falling pellets. Guided-colour visitors, family/school fish,
seahorses and the nocturnal angler also feed when present. Active visits are kept
through the meal rather than disappearing mid-bite; later arrivals join from
their entry. Food targets are spread across the water column (23–41 pixels down
for regular fish), and the special feeding school's food falls deeper too.
Pellets disappear at contact. Fish detour from their normal route's start point
and return towards its position at the end of the 28-second event.

The :15/:45 schedule, event duration, background assets and non-feeding artwork
are unchanged. No extra sprite caches or framebuffers are introduced. Only
`aquarium.py` needs transferring; use F in the emulator to preview the feeding
pass. Physical cold startup, timing and appearance need a board check.
