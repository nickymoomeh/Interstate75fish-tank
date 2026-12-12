"""Offline dimming preferences and the four-page button editor."""

DEFAULT_DIM = (True, 20 * 60 + 30, 7 * 60)
DIM_FILE = ".tank-dim"


def validate_dim(enabled, start, end):
    if type(enabled) is not bool or type(start) is not int or type(end) is not int:
        raise ValueError("Invalid dim settings")
    if not (0 <= start < 1440 and 0 <= end < 1440) or start == end:
        raise ValueError("Use different times")
    return enabled, start, end


def load_dim(path=DIM_FILE):
    try:
        with open(path, "rb") as source:
            data = source.read(10)
        if len(data) != 9 or data[:4] != b"FTD1" or data[4] > 1:
            raise ValueError("Invalid dim settings")
        if data[5] >= 24 or data[6] >= 60 or data[7] >= 24 or data[8] >= 60:
            raise ValueError("Invalid dim times")
        return validate_dim(bool(data[4]), data[5] * 60 + data[6],
                            data[7] * 60 + data[8])
    except (OSError, ValueError):
        return DEFAULT_DIM


def save_dim(settings, path=DIM_FILE):
    import os
    enabled, start, end = validate_dim(*settings)
    # An interrupted write leaves the previous settings file intact.
    data = b"FTD1" + bytes((int(enabled), start // 60, start % 60,
                            end // 60, end % 60))
    with open(path + ".tmp", "wb") as target:
        target.write(data)
        target.flush()
    if hasattr(os, "sync"):
        os.sync()
    os.rename(path + ".tmp", path)
    if hasattr(os, "sync"):
        os.sync()


class SettingsEditor:
    def __init__(self, hour, minute, dim):
        self.hour, self.minute = hour, minute
        self.enabled, self.start, self.end = dim
        self.page = 0
        self.error = ""
        self.clock_changed = False

    def dim(self):
        return self.enabled, self.start, self.end

    def handle(self, button, action):
        self.error = ""
        if action == "hold":
            if button == 1:
                return "cancel"
            if self.page < 3:
                self.page += 1
            else:
                try:
                    validate_dim(*self.dim())
                except ValueError as error:
                    self.error = str(error)
                    return None
                return "save"
        elif action == "tap":
            if self.page == 0:
                if button == 0:
                    self.hour = (self.hour + 1) % 24
                else:
                    self.minute = (self.minute + 1) % 60
                self.clock_changed = True
            elif self.page == 1:
                self.enabled = not self.enabled
            else:
                value = self.start if self.page == 2 else self.end
                hour, minute = value // 60, value % 60
                if button == 0:
                    hour = (hour + 1) % 24
                else:
                    minute = (minute + 1) % 60
                if self.page == 2:
                    self.start = hour * 60 + minute
                else:
                    self.end = hour * 60 + minute
        return None
