# Validation

72 host tests pass using Python 3.14.8. Coverage includes scene palette bounds, deterministic and clipped visitors, fish species/colours, day/night colours, submarine directions and lights, cached sprites, background reference frames, display row changes, palette transitions, foliage composition, reproducible baked assets, corrupted-asset fallback, clock validation and schedule boundaries, feeding once per slot across midnight, soft-reset RTC reading, button debounce/hold suppression/tick wrap, prohibited connectivity imports, clock overlay composition and removal, digit updates, unset-time dashes, and runtime hold-B toggle/editor-cancel behavior.

The renderer includes six-colour octopus/seahorse visitors, varied hermit shells and the larger emissive angler lure. Tests cover their palettes, animation poses, clipping, shell geometry, emissive hermit edges and snail/oyster overlap in both travel directions. Feeding tests check trajectory continuity, food targeting and disappearance at contact. Runtime coverage also checks that backgrounds load before display construction, while retaining the offline clock overlay. The background file is rebuilt from its procedural artwork rather than downloaded. Connected updater tests were excluded because that subsystem is removed. Python syntax checks cover all shipped Python files. ARM-target MicroPython cross-compilation covers the renderer and runtime. The renderer also runs under the available Unix MicroPython build; these checks do not establish physical display performance.

## Physical acceptance (pending; no board available)

- Boot with no access point available; verify that the aquarium starts and USB remains accessible.
- Check panel order, colours, dimensions and power arrangement. Observe frame rate, free memory and a sustained run, including the procedural fallback with backgrounds.bin temporarily absent.
- Tap A and B; confirm submarine variants and automatic/day/night cycling. Confirm fish, visitors, ornaments and foliage in both palettes.
- Hold B on the aquarium screen to show/hide the top-left clock. Check readability in both palettes, foreground overlap, minute/midnight updates, complete removal without trails, and hidden state after restart. An unset RTC should show --:--.
- Hold A; verify hour and minute wrap, hold-A navigation through clock/dimming/start/end, save on the final page, cancel with hold B, and no extra submarine/palette action after a hold. Verify return from settings redraws the complete aquarium without stale text.
- Set 06:59 and 19:59; verify 07:00 day and 20:00 night in automatic mode. Set 23:59 and verify midnight rollover.
- Set just before :15 and :45; observe each feeding animation once, including across midnight.
- Soft reset while powered and verify continued time. Disconnect all power and verify clock setting is available after reboot; set time again.
- Check USB interruption/recovery and reinstall a known-good local snapshot if needed. There is no remote updater or rollback layer.

API reference checked against Pimoroni's Interstate75 documentation:
https://github.com/pimoroni/pimoroni-pico/blob/main/micropython/modules_py/interstate75.md

Additional tests compare jellyfish tentacle coordinates across day/night, verify
all hermit resting sites and fully offscreen departures, and check the angler
light outer halo. The renderer passes ARM MicroPython cross-compilation and
Unix MicroPython rendering checks; no physical board was used for this change.

Snail role remapping preserves eyes/outline; dimming tests cover 20:30/07:00,
unset time, manual overrides, half-brightness pens and complete redraw.

Offline settings tests cover nine-byte persistence, absent/corrupt files,
interrupted saves preserving the prior file, editor navigation and wraps,
schedule validation and intervals crossing midnight or within a day. Runtime
integration verifies saving dim-only edits without changing the RTC. Display
checks cover page titles, values and navigation hints. These checks do not verify
physical text fit or cold-start memory headroom on the board.

Additional physical acceptance: disable/re-enable extra dimming on the panel;
set start/end around the current time and verify half brightness and restoration.
Restart/power-cycle and confirm preferences persist. Cancel changes and verify
the prior schedule; change only dimming and confirm the clock still runs normally.

Whole-tank feeding tests check target contact and pellet disappearance, normal
route endpoints, all resident slots and active visitor types, deeper guest food,
and clipped frames throughout the event. Non-feeding frames were compared with
the previous renderer at nine timestamps in both palettes without changes.
ARM MicroPython cross-compilation and Unix MicroPython feeding renders pass.
