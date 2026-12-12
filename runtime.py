"""Fish Tank Mk I on Interstate 75 W RP2350 (v0.0.5).

RTC stores local wall time; the buttons set hours and minutes.
Brightness is RGB scaling, not a current limiter. No Wi-Fi credentials required.
"""
import gc
import time
gc.collect()
import aquarium
from tank_clock import FeedingSchedule

TARGET_FPS = 15
BRIGHTNESS = 0.8
REPORT_MS = 10000

try:
    import micropython
except ImportError:
    class micropython:
        @staticmethod
        def native(function):
            return function
        viper = native

    def ptr8(buffer):
        return buffer

NIGHT_START = 20 * 60
NIGHT_END = 7 * 60


def scheduled_night(wall_time):
    # MicroPython's unset RTC commonly starts in 2021 (or 2000).
    if wall_time[0] < 2025:
        return True
    minutes = wall_time[3] * 60 + wall_time[4]
    return minutes >= NIGHT_START or minutes < NIGHT_END


def scheduled_dim(wall_time, override=None, settings=(True, 1230, 420)):
    """Half brightness in the saved interval, only with a valid auto clock."""
    if override is not None or wall_time[0] < 2025:
        return False
    enabled, start, end = settings
    if not enabled or start == end:
        return False
    minutes = wall_time[3] * 60 + wall_time[4]
    return (start <= minutes < end) if start < end else (minutes >= start or minutes < end)


def make_pens(graphics, brightness=BRIGHTNESS):
    """Cache both palettes and all four lantern phases; no per-frame pens."""
    if not 0 < brightness <= 1.0:
        raise ValueError("Hardware brightness must be in (0, 1.0]")
    return tuple(tuple(tuple(graphics.create_pen(
        int(r * brightness), int(g * brightness), int(b * brightness))
        for r, g, b in aquarium.palette_at(phase / 1.8 + 0.01, night))
        for phase in range(4)) for night in (False, True))


@micropython.viper
def changed_runs(current, previous, palette_dirty, commands, offset: int, full: int) -> int:
    """Scan one 128-pixel row; output compact (x, width, index) commands.

    Buffers are owned by IndexedDisplay: two 8192-byte frames, a 256-byte
    palette mask, and 384 bytes of commands (128 worst-case runs).
    """
    pixels = ptr8(current)
    old = ptr8(previous)
    dirty = ptr8(palette_dirty)
    out = ptr8(commands)
    x = 0
    count = 0
    while x < 128:
        index = int(pixels[offset + x])
        if full == 0 and index == int(old[offset + x]) and int(dirty[index]) == 0:
            x += 1
            continue
        end = x + 1
        while end < 128 and int(pixels[offset + end]) == index:
            end += 1
        out[count] = x
        out[count + 1] = end - x
        out[count + 2] = index
        count += 3
        x = end
    return count


@micropython.viper
def overlay_foliage(frame, foliage):
    target = ptr8(frame)
    source = ptr8(foliage)
    for offset in range(8192):
        index = int(source[offset])
        if index != 255:
            target[offset] = index


@micropython.viper
def overlay_sprite(frame, commands, length: int):
    target = ptr8(frame)
    source = ptr8(commands)
    for at in range(0, length, 3):
        offset = int(source[at + 1]) * 128 + int(source[at])
        target[offset] = source[at + 2]


class IndexedDisplay:
    def __init__(self, graphics):
        self.graphics = graphics
        gc.collect()
        self.buffer = bytearray(aquarium.WIDTH * aquarium.HEIGHT)
        gc.collect()
        self.previous = bytearray(len(self.buffer))
        self.previous_pens = None
        self.palette_dirty = bytearray(256)
        self.commands = bytearray(128 * 3)

    @micropython.native
    def pixel(self, x, y, index):
        self.buffer[y * aquarium.WIDTH + x] = index

    @micropython.native
    def draw(self, pens):
        # Most of a cached backdrop is unchanged. Repaint only changed
        # indices or pixels whose palette colour changed (lantern/night).
        previous = self.previous
        previous_pens = self.previous_pens
        dirty = self.palette_dirty
        full = previous_pens is None
        for index in range(len(pens)):
            dirty[index] = full or pens[index] != previous_pens[index]
        buffer = self.buffer
        set_pen = self.graphics.set_pen
        rectangle = self.graphics.rectangle
        width = aquarium.WIDTH
        last_pen = None
        for y in range(aquarium.HEIGHT):
            offset = y * width
            commands = self.commands
            count = changed_runs(buffer, previous, dirty, commands, offset, int(full))
            for at in range(0, count, 3):
                pen = pens[commands[at + 2]]
                if pen != last_pen:
                    set_pen(pen)
                    last_pen = pen
                rectangle(commands[at], y, commands[at + 1], 1)
        previous[:] = buffer
        self.previous_pens = pens


class BackgroundCache:
    """Build the next complete scenery frame without a long frame stall."""
    def __init__(self):
        self.front = bytearray(aquarium.WIDTH * aquarium.HEIGHT)
        self.back = bytearray(len(self.front))
        self.steps = None

    @micropython.native
    def pixel(self, x, y, index):
        self.back[y * aquarium.WIDTH + x] = index

    def water_row(self, y, row):
        offset = y * aquarium.WIDTH
        self.back[offset:offset + aquarium.WIDTH] = row

    def initialise(self, seconds, night):
        for _ in aquarium.background_steps(seconds, self.pixel, night, self.water_row, plants=False, ornaments=False):
            pass
        self.front, self.back = self.back, self.front

    def advance(self, seconds, night):
        if self.steps is None:
            self.steps = aquarium.background_steps(seconds, self.pixel, night, self.water_row, plants=False, ornaments=False)
        # One bounded scenery unit each foreground frame. The generator
        # owns a fixed timestamp, avoiding seams in the completed backdrop.
        try:
            next(self.steps)
        except StopIteration:
            self.front, self.back = self.back, self.front
            self.steps = None


# Three-pixel-wide digits keep the clock legible without hiding much scenery.
_CLOCK_GLYPHS = (
    (7, 5, 5, 5, 7), (2, 6, 2, 2, 7), (7, 1, 7, 4, 7),
    (7, 1, 7, 1, 7), (5, 5, 7, 1, 1), (7, 4, 7, 1, 7),
    (7, 4, 7, 5, 7), (7, 1, 1, 1, 1), (7, 5, 7, 5, 7),
    (7, 5, 7, 1, 7),
)


def draw_clock(buffer, local, unset=False):
    """Composite a 21x7 HH:MM badge last, using the scene's indexed palette."""
    # An opaque dark backing keeps fish and bubbles from obscuring the digits.
    for y in range(7):
        for x in range(21):
            buffer[y * aquarium.WIDTH + x] = 28
    hour, minute = local[3:5]
    digits = (hour // 10, hour % 10, minute // 10, minute % 10)
    for x, digit in zip((1, 5, 13, 17), digits):
        rows = (0, 0, 7, 0, 0) if unset else _CLOCK_GLYPHS[digit]
        for y, bits in enumerate(rows):
            for dx in range(3):
                if bits & (4 >> dx):
                    buffer[(y + 1) * aquarium.WIDTH + x + dx] = 42
    buffer[2 * aquarium.WIDTH + 10] = 42
    buffer[4 * aquarium.WIDTH + 10] = 42


def draw_settings(graphics, board, editor):
    graphics.set_pen(graphics.create_pen(0, 0, 0))
    graphics.clear()
    graphics.set_pen(graphics.create_pen(85, 100, 110))
    title = ("SET LOCAL TIME", "EXTRA DIMMING", "DIM START", "DIM END")[editor.page]
    graphics.text(title, 2, 0, scale=1)
    if editor.page == 1:
        value = "ON" if editor.enabled else "OFF"
        hint = "Tap A/B to toggle"
    else:
        minutes = (editor.hour * 60 + editor.minute if editor.page == 0 else
                   editor.start if editor.page == 2 else editor.end)
        value = "%02d:%02d" % (minutes // 60, minutes % 60)
        hint = "A hours B minutes"
    graphics.text(value, 12, 13, scale=2)
    graphics.text(editor.error or hint, 2, 36, scale=1)
    graphics.text("Hold A save" if editor.page == 3 else "Hold A next", 2, 46, scale=1)
    graphics.text("Hold B cancel", 2, 55, scale=1)
    board.update()


def main():
    from interstate75 import Interstate75, DISPLAY_INTERSTATE75_128X64, SWITCH_A, SWITCH_B

    import machine
    from tank_clock import Clock
    from tank_controls import Buttons

    # Reclaim import/compiler temporaries before large contiguous allocations.
    gc.collect()
    baked = aquarium.load_backgrounds()
    gc.collect()
    # Reserve contiguous drawing buffers before hardware/network allocations.
    indexed = IndexedDisplay(None)
    gc.collect()

    from tank_settings import SettingsEditor, load_dim, save_dim
    dim_settings = load_dim()
    gc.collect()

    clock = Clock(machine.RTC(), print)
    feeding = FeedingSchedule(print)
    controls = Buttons()
    board = Interstate75(display=DISPLAY_INTERSTATE75_128X64)
    graphics = board.display
    if graphics.get_bounds() != (aquarium.WIDTH, aquarium.HEIGHT):
        raise ValueError("Expected 128x64 display")
    graphics.set_pen(graphics.create_pen(0, 0, 0))
    graphics.clear()
    board.update()
    gc.collect()
    dimmed = False
    pens = make_pens(graphics)
    gc.collect()
    indexed.graphics = graphics
    if baked:
        background = None
        print("Background: 4 pre-rendered frames, 32 KiB RAM")
    else:
        print("Background fallback: " + str(aquarium._BAKED_ERROR))
        gc.collect()
        background = BackgroundCache()
        gc.collect()
        background.initialise(0, clock.night())
    pixel = indexed.pixel
    render = aquarium.render
    ticks_ms, ticks_us, ticks_diff = time.ticks_ms, time.ticks_us, time.ticks_diff
    previous = report_start = ticks_ms()
    elapsed_ms = 0
    frames = render_us = draw_us = update_us = 0
    override = None
    submarine_at = None
    submarine_direction = -1
    submarine_colour = -1
    show_clock = False
    clock_edit = False
    editor = None
    screen_dirty = True
    was_screen = False
    print("Fish Tank: 128x64, RGB brightness 80%, target 15 FPS")
    print("Tap A: submarine; tap B: auto/day/night")
    print("Hold A: clock/dimming settings; hold B: toggle clock (editor: cancel)")
    print("Clock source: " + clock.source)
    gc.collect()
    try:
        while True:
            start = ticks_ms()
            elapsed_ms += ticks_diff(start, previous)
            previous = start
            seconds = elapsed_ms / 1000
            events = controls.poll((board.switch_pressed(SWITCH_A),
                                    board.switch_pressed(SWITCH_B)), start)
            for i, action in events:
                if clock_edit:
                    result = editor.handle(i, action)
                    if result == "cancel":
                        clock_edit = False
                    elif result == "save":
                        try:
                            chosen = editor.dim()
                            if chosen != dim_settings:
                                save_dim(chosen)
                                dim_settings = chosen
                            # Dimming-only edits must not reset or set the RTC.
                            if editor.clock_changed:
                                clock.set_hm(editor.hour, editor.minute)
                            clock_edit = False
                        except (ValueError, OSError) as error:
                            editor.error = "Save failed"
                            print("Settings save: " + str(error))
                    screen_dirty = True
                elif i == 0 and action == "hold":
                    local = clock.local()
                    editor = SettingsEditor(local[3], local[4], dim_settings)
                    clock_edit = True
                    screen_dirty = True
                elif i == 1 and action == "hold":
                    show_clock = not show_clock
                elif action == "tap":
                    if i == 0:
                        submarine_at = seconds
                        submarine_direction = -submarine_direction
                        submarine_colour = (submarine_colour + 1) % 8
                    else:
                        override = False if override is None else (True if override is False else None)
                        print("Palette: " + ("auto" if override is None else ("night" if override else "day")))
            if clock_edit:
                if screen_dirty:
                    draw_settings(graphics, board, editor)
                    screen_dirty = False
                was_screen = True
                time.sleep_ms(10)
                continue
            if was_screen:
                indexed.previous_pens = None  # Settings overwrote the display.
                was_screen = False
                frames = render_us = draw_us = update_us = 0
                report_start = start
            night = clock.night() if override is None else override
            next_dimmed = scheduled_dim(clock.local(), override, dim_settings)
            if next_dimmed != dimmed:
                # Replace the existing pen bank; do not retain another bank
                # through startup or add RGB work to every pixel/frame.
                pens = None
                indexed.previous_pens = None
                gc.collect()
                pens = make_pens(graphics, BRIGHTNESS * (.5 if next_dimmed else 1))
                dimmed = next_dimmed
                gc.collect()
            t0 = ticks_us()
            if background is None:
                indexed.buffer[:] = aquarium.background_frame(seconds)
            else:
                scenery_start = ticks_us()
                while True:
                    background.advance(seconds, night)
                    if ticks_diff(ticks_us(), scenery_start) >= 3000:
                        break
                indexed.buffer[:] = background.front
                overlay_foliage(indexed.buffer, aquarium.foliage_buffer(seconds))
            coral = aquarium.coral_commands(seconds, night)
            overlay_sprite(indexed.buffer, coral, len(coral))
            chest = aquarium.chest_commands(seconds)
            overlay_sprite(indexed.buffer, chest, len(chest))
            render(seconds, pixel, night=night, submarine_at=submarine_at,
                   submarine_direction=submarine_direction, submarine_colour=submarine_colour, feeding_age=feeding.poll(clock.local(), seconds),
                   background=False, plants=False, ornaments=False)
            if show_clock:
                draw_clock(indexed.buffer, clock.local(), clock.source == "unset")
            t1 = ticks_us()
            indexed.draw(pens[int(night)][int(seconds * 1.8) % 4])
            t2 = ticks_us()
            board.update()
            t3 = ticks_us()
            render_us += ticks_diff(t1, t0)
            draw_us += ticks_diff(t2, t1)
            update_us += ticks_diff(t3, t2)
            frames += 1
            now = ticks_ms()
            report_elapsed = ticks_diff(now, report_start)
            if report_elapsed >= REPORT_MS:
                print("FPS %.2f | render %.2f ms | draw %.2f ms | update %.2f ms | free %d" %
                      (frames * 1000 / report_elapsed, render_us / frames / 1000,
                       draw_us / frames / 1000, update_us / frames / 1000, gc.mem_free()))
                frames = render_us = draw_us = update_us = 0
                gc.collect()
                report_start = ticks_ms()
            remaining = 1000 // TARGET_FPS - ticks_diff(ticks_ms(), start)
            if remaining > 0:
                time.sleep_ms(remaining)
    finally:
        graphics.set_pen(graphics.create_pen(0, 0, 0))
        graphics.clear()
        board.update()


if __name__ == "__main__":
    main()

