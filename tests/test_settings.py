"""Offline settings persistence, editor actions and runtime integration."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock
from types import SimpleNamespace
from tank_settings import DEFAULT_DIM, SettingsEditor, load_dim, save_dim
from runtime import scheduled_dim


class SettingsTests(unittest.TestCase):
    def test_defaults_corrupt_files_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'dim')
            self.assertEqual(load_dim(path), DEFAULT_DIM)
            for invalid in (b'', b'FTD1\x02\x14\x1e\x07\x00',
                            b'FTD1\x01\x18\x00\x07\x00',
                            b'FTD1\x01\x14\x3c\x07\x00',
                            b'FTD1\x01\x07\x00\x07\x00', b'x' * 100):
                Path(path).write_bytes(invalid)
                self.assertEqual(load_dim(path), DEFAULT_DIM)
            for chosen in ((False, 1320, 390), (True, 600, 900), DEFAULT_DIM):
                save_dim(chosen, path)
                self.assertEqual(load_dim(path), chosen)
                self.assertEqual(Path(path).stat().st_size, 9)

    def test_interrupted_save_preserves_old_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'dim')
            save_dim(DEFAULT_DIM, path)
            with patch('os.rename', side_effect=OSError('power interruption')):
                with self.assertRaises(OSError):
                    save_dim((False, 1320, 390), path)
            self.assertEqual(load_dim(path), DEFAULT_DIM)

    def test_editor_wraps_toggles_and_validates(self):
        edit = SettingsEditor(23, 59, (True, 1439, 420))
        edit.handle(0, 'tap'); edit.handle(1, 'tap')
        self.assertEqual((edit.hour, edit.minute), (0,0))
        self.assertTrue(edit.clock_changed)
        edit.handle(0, 'hold')
        edit.handle(1, 'tap')
        self.assertFalse(edit.enabled)
        edit.handle(0, 'hold')
        edit.handle(0, 'tap'); edit.handle(1, 'tap')
        self.assertEqual(edit.start, 0)
        edit.handle(0, 'hold')
        edit.end = edit.start
        self.assertIsNone(edit.handle(0, 'hold'))
        self.assertTrue(edit.error)
        edit.handle(1, 'tap')
        self.assertEqual(edit.handle(0, 'hold'), 'save')
        self.assertEqual(edit.handle(1, 'hold'), 'cancel')

    def test_custom_intervals_disabled_override_and_unset_clock(self):
        for hour, minute, expected in ((21,59,False),(22,0,True),(6,29,True),(6,30,False)):
            wall = (2026,12,12,hour,minute,0)
            self.assertEqual(scheduled_dim(wall, settings=(True,1320,390)), expected)
            self.assertFalse(scheduled_dim(wall, settings=(False,1320,390)))
            self.assertFalse(scheduled_dim(wall, True, (True,1320,390)))
        for hour, expected in ((9,False),(10,True),(14,True),(15,False)):
            self.assertEqual(scheduled_dim((2026,1,1,hour,0,0), settings=(True,600,900)), expected)
        self.assertFalse(scheduled_dim((2021,1,1,23,0,0), settings=(True,1320,390)))

    def test_runtime_saves_dim_only_without_resetting_rtc(self):
        import runtime
        from test_offline import RTC
        rtc = RTC(); rtc.parts = (2026,12,12,5,12,34,56,0)
        original_clock = rtc.parts
        graphics = MagicMock(); graphics.get_bounds.return_value = (128,64)
        board = MagicMock(); board.display = graphics
        actions = iter([(0,'hold'), (0,'hold'), (0,'tap'), (0,'hold'),
                        (1,'tap'), (0,'hold'), (1,'tap'), (0,'hold')])
        def poll(*args):
            try: return [next(actions)]
            except StopIteration: raise KeyboardInterrupt
        counter = iter(range(0,1000000,10))
        timer = SimpleNamespace(ticks_ms=lambda:next(counter),ticks_us=lambda:next(counter),
                                ticks_diff=lambda a,b:a-b,sleep_ms=lambda _:None)
        with patch.dict('sys.modules', {'machine':SimpleNamespace(RTC=lambda:rtc),
             'interstate75':SimpleNamespace(Interstate75=lambda **_:board,
              DISPLAY_INTERSTATE75_128X64=0, SWITCH_A=0, SWITCH_B=1)}), \
             patch('tank_controls.Buttons.poll',side_effect=poll), \
             patch('tank_settings.load_dim',return_value=DEFAULT_DIM), \
             patch('tank_settings.save_dim') as save, \
             patch.object(runtime,'time',timer), \
             patch.object(runtime.IndexedDisplay,'draw'), \
             patch('aquarium.load_backgrounds',return_value=True), \
             patch('aquarium.background_frame',return_value=bytes(8192)), \
             patch('aquarium.coral_commands',return_value=b''), \
             patch('aquarium.chest_commands',return_value=b''), \
             patch('aquarium.render'):
            with self.assertRaises(KeyboardInterrupt):
                runtime.main()
        save.assert_called_once_with((False,1231,421))
        self.assertEqual(rtc.parts, original_clock)

    def test_settings_page_shows_values_and_navigation(self):
        from runtime import draw_settings
        editor = SettingsEditor(12,34,DEFAULT_DIM)
        graphics, board = MagicMock(), MagicMock()
        for page, title, value in ((0,'SET LOCAL TIME','12:34'),(1,'EXTRA DIMMING','ON'),
                                   (2,'DIM START','20:30'),(3,'DIM END','07:00')):
            editor.page = page
            graphics.reset_mock()
            draw_settings(graphics,board,editor)
            labels = [call.args[0] for call in graphics.text.call_args_list]
            self.assertIn(title,labels)
            self.assertIn(value,labels)
            self.assertIn('Hold A save' if page == 3 else 'Hold A next', labels)
            self.assertIn('Hold B cancel', labels)
