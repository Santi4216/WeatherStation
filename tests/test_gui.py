import os
import tempfile
import time
import unittest
from unittest import mock

import support  # noqa: F401

from PyQt5.QtWidgets import QMessageBox, QTextEdit

from fake_esp32 import FakeESP32
import weather_station_gui as gui
from config import SENSORS

_APP = support.get_app()


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        _APP.processEvents()
        time.sleep(0.01)


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.window = gui.MainWindow(start_communication=False)
        self.window.show()

    def tearDown(self):
        self.window.close()
        pump(0.05)

    def feed(self, **readings):
        packet = {key: None for key in SENSORS}
        packet.update(readings)
        self.window.on_data_received(packet)
        self.window.update_stats()
        self.window.check_alarms()

    def card(self, key):
        card = self.window.sensor_cards[key]
        return card.value_label.text(), card.status_label.text()

    def test_starts_disconnected_in_english(self):
        self.assertIn('Disconnected', self.window.connection_label.text())
        self.assertEqual(self.window.windowTitle(), '⛅ Weather Station - UMNG')

    def test_cards_show_values_and_status(self):
        self.feed(light=55.0, temperature=24.5, wind_speed=12.3, altitude=2558.0)
        self.assertEqual(self.card('light'), ('55.0', '● Normal'))
        self.assertEqual(self.card('altitude'), ('2558.0', '● Normal'))

    def test_invalid_reading_is_shown_as_no_data_not_zero(self):
        self.feed(light=55.0, temperature=24.5, wind_speed=12.3, altitude=None)
        self.assertEqual(self.card('altitude'), ('--', '● No data'))

    def test_high_and_low_status_labels(self):
        self.feed(light=55.0, temperature=50.0, wind_speed=95.0, altitude=2558.0)
        self.assertIn('HIGH', self.card('temperature')[1])
        self.assertIn('HIGH', self.card('wind_speed')[1])
        self.feed(light=5.0, temperature=10.0, wind_speed=1.0, altitude=2558.0)
        self.assertIn('LOW', self.card('light')[1])

    def test_total_darkness_activates_the_low_light_alarm(self):
        self.feed(light=0.0, temperature=24.5, wind_speed=1.0, altitude=2558.0)
        self.assertTrue(self.window.active_alarms['light']['active'])

    def test_no_data_does_not_activate_alarms(self):
        self.feed()
        self.assertFalse(any(a['active'] for a in self.window.active_alarms.values()))

    def test_alarm_clears_when_the_value_returns_to_normal(self):
        self.feed(light=0.0)
        self.assertTrue(self.window.active_alarms['light']['active'])
        self.feed(light=60.0)
        self.assertFalse(self.window.active_alarms['light']['active'])

    def test_connection_loss_marks_every_sensor_as_no_data(self):
        self.feed(light=55.0, temperature=24.5, wind_speed=12.3, altitude=2558.0)
        self.window.on_connection_status(False, 'Cannot reach 192.168.1.50')
        self.window.update_stats()
        for key in SENSORS:
            self.assertEqual(self.card(key), ('--', '● No data'))
        self.assertIn('Cannot reach', self.window.connection_label.text())

    def test_every_graph_tab_updates_with_invalid_readings_in_the_history(self):
        for i in range(30):
            self.feed(light=50.0 + i, temperature=None if i % 7 == 0 else 24.0,
                      wind_speed=float(i), altitude=None)
        for tab in range(3):
            self.window.graph_tabs.setCurrentIndex(tab)
            self.window.update_graphs()
        self.window.select_sensor('temperature')
        self.window.update_graphs()

    def test_select_sensor_updates_the_title(self):
        self.window.select_sensor('wind_speed')
        self.assertIn('Wind Speed', self.window.sensor_title.text())

    def test_theme_toggle_restyles_the_sidebar_title_and_control_panel(self):
        self.window.toggle_theme()
        self.assertEqual(self.window.theme_btn.text(), '☀️ Light')
        self.assertIn(gui.LIGHT_THEME['accent_cyan'], self.window.sidebar_title.styleSheet())
        self.assertIn(gui.DARK_THEME['panel'], self.window.controls_panel.styleSheet())
        self.window.toggle_theme()
        self.assertEqual(self.window.theme_btn.text(), '🌙 Dark')

    def test_info_dialog_has_no_teacher_codes_or_emails(self):
        dialog = gui.InfoDialog(self.window)
        text = dialog.findChild(QTextEdit).toPlainText()
        self.assertIn('Universidad Militar Nueva Granada', text)
        self.assertIn('Sensors and Laboratory', text)
        for forbidden in ('N/A', '@', 'Docente', 'Teacher', 'Código'):
            self.assertNotIn(forbidden, text)

    def test_export_adds_the_extension_and_writes_the_file(self):
        self.feed(light=55.0, temperature=24.5, wind_speed=12.3, altitude=None)
        with tempfile.TemporaryDirectory() as folder:
            chosen = os.path.join(folder, 'run1')                    # no extension typed
            with mock.patch.object(gui.QFileDialog, 'getSaveFileName',
                                   return_value=(chosen, 'CSV (*.csv)')), \
                 mock.patch.object(QMessageBox, 'information') as info:
                self.window.export_data()
            self.assertTrue(os.path.exists(chosen + '.csv'))
            self.assertTrue(info.called)
            chosen = os.path.join(folder, 'run2.json')
            with mock.patch.object(gui.QFileDialog, 'getSaveFileName',
                                   return_value=(chosen, 'JSON (*.json)')), \
                 mock.patch.object(QMessageBox, 'information'):
                self.window.export_data()
            self.assertTrue(os.path.exists(chosen))

    def test_export_cancelled_or_empty_does_not_create_files_and_warns(self):
        with mock.patch.object(gui.QFileDialog, 'getSaveFileName', return_value=('', '')), \
             mock.patch.object(QMessageBox, 'warning') as warn:
            self.window.export_data()
            self.assertFalse(warn.called)
        with tempfile.TemporaryDirectory() as folder:
            chosen = os.path.join(folder, 'empty.csv')
            with mock.patch.object(gui.QFileDialog, 'getSaveFileName',
                                   return_value=(chosen, 'CSV (*.csv)')), \
                 mock.patch.object(QMessageBox, 'warning') as warn:
                self.window.export_data()
            self.assertTrue(warn.called)
            self.assertFalse(os.path.exists(chosen))

    def test_clear_data_asks_for_confirmation(self):
        self.feed(light=55.0)
        with mock.patch.object(QMessageBox, 'question', return_value=QMessageBox.No):
            self.window.clear_data()
        self.assertEqual(len(self.window.data_manager.data['light']), 1)
        with mock.patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
            self.window.clear_data()
        self.assertEqual(len(self.window.data_manager.data['light']), 0)


class GuiWithFakeEsp32Tests(unittest.TestCase):
    def test_end_to_end_against_a_fake_esp32(self):
        with FakeESP32() as esp:
            esp.readings['altitude'] = None
            window = gui.MainWindow(esp32_ip='127.0.0.1', esp32_port=esp.port)
            window.show()
            pump(1.5)
            window.update_stats()
            self.assertIn('Connected', window.connection_label.text())
            self.assertEqual(window.sensor_cards['light'].value_label.text(), '55.0')
            self.assertEqual(window.sensor_cards['altitude'].value_label.text(), '--')
            esp.status = 503
            pump(1.2)
            window.update_stats()
            self.assertIn('HTTP error 503', window.connection_label.text())
            self.assertEqual(window.sensor_cards['light'].value_label.text(), '--')
            window.close()
            pump(0.1)


if __name__ == '__main__':
    unittest.main()
