"""
Weather Station Monitoring System - main window (PyQt5).

Academic project of the "Sensors and Laboratory" course
(Universidad Militar Nueva Granada).

Run:  python weather_station_gui.py
"""

import os
import sys
import time
import numpy as np

# Force the PyQt5 binding in pyqtgraph, even when PyQt6 or PySide6 are installed.
os.environ.setdefault("PYQTGRAPH_QT_LIB", "PyQt5")

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLabel, QFrame, QGridLayout,
                             QMessageBox, QDialog, QTextEdit, QGroupBox, QScrollArea,
                             QFileDialog, QTabWidget)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QPixmap
import pyqtgraph as pg

try:
    import pygame
    PYGAME_AVAILABLE = True
except Exception as e:
    PYGAME_AVAILABLE = False
    print(f"pygame not available - audible alarms disabled: {e}")

from sensor_data import (SensorDataManager, ESP32Communicator, STATUS_OK, STATUS_LOW,
                         STATUS_HIGH)
from config import (SENSORS, GRAPH_UPDATE_RATE, PROJECT_INFO, COLORS, DARK_THEME,
                    LIGHT_THEME, ESP32_IP, ESP32_PORT, ZOOM_LEVELS, ALARM_CHECK_INTERVAL,
                    ALARM_SOUND_FILE, STATS_UPDATE_INTERVAL, DEFAULT_EXPORT_PATH,
                    SIDEBAR_WIDTH, CARD_HEIGHT)


class InfoDialog(QDialog):
    """Project information dialog."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Project Information")
        self.setModal(True)
        self.setMinimumSize(700, 550)
        self.setup_ui()
        
    def setup_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)
        
        # Title
        title = QLabel("⛅ WEATHER STATION")
        title.setFont(QFont("Arial", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(f"color: {COLORS['accent_cyan']}; padding: 15px;")
        layout.addWidget(title)
        
        # Project information
        info_html = f"""
<div style='color: {COLORS["text_primary"]}; font-size: 13px; line-height: 1.6;'>
    <p style='font-size: 14px;'><b>🎓 University:</b> {PROJECT_INFO['university']}</p>
    <p style='font-size: 14px;'><b>📚 Course:</b> {PROJECT_INFO['course']}</p>
    <br>
    <p style='color: {COLORS["accent_green"]}; font-size: 16px; font-weight: bold;'>👥 TEAM:</p>
"""

        for member in PROJECT_INFO['members']:
            info_html += f"""
    <div style='background-color: {COLORS["panel"]}; padding: 12px; margin: 8px 0; border-radius: 8px; border-left: 4px solid {COLORS["accent_cyan"]};'>
        <p style='margin: 4px 0; font-size: 14px;'><b>{member['name']}</b></p>
        <p style='margin: 4px 0; font-size: 12px; color: {COLORS["text_secondary"]};'>{member['program']}</p>
    </div>
"""

        info_html += f"""
    <br>
    <p style='color: {COLORS["accent_blue"]}; font-size: 16px; font-weight: bold;'>🔬 MEASURING INSTRUMENTS:</p>
    <ul style='font-size: 13px; line-height: 1.8;'>
        <li><b>🌡️ RTD thermometer:</b> (10 - 50) °C, resolution 0.1 °C</li>
        <li><b>📊 Barometer:</b> (0 - 3000) m of altitude, resolution 1 m</li>
        <li><b>💨 Anemometer:</b> (0 - 100) km/h</li>
        <li><b>☀️ Heliograph:</b> (0 - 100) % light intensity</li>
    </ul>
</div>
"""
        
        info_text = QTextEdit()
        info_text.setHtml(info_html)
        info_text.setReadOnly(True)
        info_text.setStyleSheet(f"""
            QTextEdit {{
                background-color: {COLORS['background']};
                border: 2px solid {COLORS['border']};
                border-radius: 12px;
                padding: 15px;
            }}
        """)
        layout.addWidget(info_text)
        
        # Close button
        close_btn = QPushButton("✓ Close")
        close_btn.clicked.connect(self.accept)
        close_btn.setMinimumHeight(45)
        close_btn.setFont(QFont("Arial", 11, QFont.Bold))
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['accent_cyan']};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px 35px;
            }}
            QPushButton:hover {{
                background-color: {COLORS['accent_green']};
            }}
        """)
        layout.addWidget(close_btn, alignment=Qt.AlignCenter)
        
        self.setLayout(layout)
        self.setStyleSheet(f"background-color: {COLORS['background']};")


class SensorCard(QFrame):
    """Sensor card showing the current value and status."""
    
    def __init__(self, sensor_key, sensor_config, parent=None):
        super().__init__(parent)
        self.sensor_key = sensor_key
        self.sensor_config = sensor_config
        self.is_selected = False
        self.setup_ui()
        
    def setup_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(3)
        layout.setContentsMargins(6, 6, 6, 6)
        
        # Icon and name on a single compact line
        header_layout = QHBoxLayout()
        header_layout.setSpacing(5)
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        icon_label = QLabel(self.sensor_config['icon'])
        icon_label.setFont(QFont("Arial", 16))
        icon_label.setFixedSize(30, 30)
        icon_label.setAlignment(Qt.AlignCenter | Qt.AlignVCenter)
        icon_label.setStyleSheet("padding: 0; margin: 0;")
        
        name_label = QLabel(self.sensor_config['name'])
        name_label.setFont(QFont("Arial", 8, QFont.Bold))
        name_label.setWordWrap(True)
        name_label.setMaximumHeight(32)
        name_label.setStyleSheet(f"color: #F1F5F9; line-height: 1.1; background: transparent;")
        
        header_layout.addWidget(icon_label)
        header_layout.addWidget(name_label, stretch=1)
        layout.addLayout(header_layout)
        
        # Thin separator line
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"background-color: {self.sensor_config['color']}; max-height: 1px; margin: 1px 0; border: none;")
        layout.addWidget(line)
        
        # Container for value and unit
        value_container = QWidget()
        value_container.setStyleSheet("background: transparent;")
        value_layout = QVBoxLayout()
        value_layout.setSpacing(0)
        value_layout.setContentsMargins(0, 2, 0, 2)
        
        # Current value (large)
        self.value_label = QLabel("--")
        self.value_label.setFont(QFont("Arial", 20, QFont.Bold))
        self.value_label.setAlignment(Qt.AlignCenter)
        self.value_label.setStyleSheet(f"color: {self.sensor_config['color']}; padding: 0; margin: 0; background: transparent;")
        value_layout.addWidget(self.value_label)
        
        # Unit
        unit_label = QLabel(self.sensor_config['unit'])
        unit_label.setFont(QFont("Arial", 7))
        unit_label.setAlignment(Qt.AlignCenter)
        unit_label.setStyleSheet(f"color: #94A3B8; margin: 0; padding: 0; background: transparent;")
        value_layout.addWidget(unit_label)
        
        value_container.setLayout(value_layout)
        layout.addWidget(value_container)
        
        # Status
        self.status_label = QLabel("● No data")
        self.status_label.setFont(QFont("Arial", 6))
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(f"color: #94A3B8; padding: 0; margin: 0; background: transparent;")
        layout.addWidget(self.status_label)
        
        self.setLayout(layout)
        self.setFixedHeight(CARD_HEIGHT)
        self.update_style(False)
        
    def update_value(self, value, stats, status):
        """Update the displayed value and status. ``value`` is None when there is no valid reading."""
        self.value_label.setText("--" if value is None else f"{value:.1f}")

        if status == STATUS_OK:
            self.status_label.setText("● Normal")
            self.status_label.setStyleSheet("color: #10B981; background: transparent;")
        elif status == STATUS_HIGH:
            self.status_label.setText("⚠️ HIGH")
            self.status_label.setStyleSheet("color: #EF4444; background: transparent;")
        elif status == STATUS_LOW:
            self.status_label.setText("⚠️ LOW")
            self.status_label.setStyleSheet("color: #F59E0B; background: transparent;")
        else:
            self.status_label.setText("● No data")
            self.status_label.setStyleSheet("color: #94A3B8; background: transparent;")

    def update_style(self, selected):
        """Update the visual style (cards are always dark)."""
        self.is_selected = selected
        
        # Cards always use dark colors
        card_bg = '#0D1117'
        card_hover = '#161B22'
        card_border = '#30363D'
        
        if selected:
            # When selected: only the border takes the sensor color
            color = self.sensor_config['color']
            self.setStyleSheet(f"""
                SensorCard {{
                    background-color: {card_bg};
                    border: 2px solid {color};
                    border-radius: 10px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                SensorCard {{
                    background-color: {card_bg};
                    border: 2px solid {card_border};
                    border-radius: 10px;
                }}
                SensorCard:hover {{
                    background-color: {card_hover};
                    border: 2px solid {self.sensor_config['color']};
                }}
            """)
            
    def mousePressEvent(self, event):
        """Handle a click on the card."""
        # Find the MainWindow
        parent = self.parent()
        while parent and not isinstance(parent, MainWindow):
            parent = parent.parent()
        if parent:
            parent.select_sensor(self.sensor_key)


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self, esp32_ip=ESP32_IP, esp32_port=ESP32_PORT, start_communication=True):
        super().__init__()
        self.esp32_ip = esp32_ip
        self.esp32_port = esp32_port
        self.setWindowTitle("⛅ Weather Station - UMNG")
        self.setGeometry(50, 50, 1600, 950)
        self.setMinimumSize(1400, 900)
        
        # Initialize components
        self.data_manager = SensorDataManager()
        self.current_sensor = 'light'  # The first sensor is the light intensity
        self.is_dark_theme = True  # Current theme
        self.current_zoom_level = 'zoom_1m'
        self.current_zoom_seconds = 60
        
        # Start time of the interface
        self.start_time = time.time()
        
        # Alarm state
        self.active_alarms = {}
        for sensor_key in SENSORS.keys():
            self.active_alarms[sensor_key] = {
                'active': False,
                'silenced': False
            }
        
        # Initialize pygame for audible alarms (optional)
        self.alarm_sound = None
        if PYGAME_AVAILABLE:
            try:
                pygame.mixer.init()
                if os.path.exists(ALARM_SOUND_FILE):
                    self.alarm_sound = pygame.mixer.Sound(ALARM_SOUND_FILE)
                else:
                    print(f"No alarm sound file at {ALARM_SOUND_FILE} - audible alarms disabled")
            except Exception as e:
                print(f"Could not initialize the audio system: {e}")
                self.alarm_sound = None
        
        # Build the interface
        self.setup_ui()
        
        # Start communication with the ESP32
        if start_communication:
            self.setup_communication()
        
        # Timers
        self.setup_timers()
        
    def setup_ui(self):
        """Build the interface with a side panel."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main horizontal layout
        main_layout = QHBoxLayout()
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # === LEFT SIDE PANEL ===
        self.sidebar = self.create_sidebar()
        main_layout.addWidget(self.sidebar)
        
        # === RIGHT MAIN AREA ===
        self.right_panel = right_panel = QWidget()
        right_panel.setStyleSheet(f"background-color: {COLORS['background']};")
        right_layout = QVBoxLayout()
        right_layout.setSpacing(15)
        right_layout.setContentsMargins(20, 20, 20, 20)
        
        # Top header
        header = self.create_header()
        right_layout.addWidget(header)
        
        # Graph area with tabs
        self.graph_tabs = self.create_graph_tabs()
        right_layout.addWidget(self.graph_tabs, stretch=1)
        
        # Bottom control panel
        controls = self.create_controls()
        right_layout.addWidget(controls)
        
        right_panel.setLayout(right_layout)
        main_layout.addWidget(right_panel, stretch=1)
        
        central_widget.setLayout(main_layout)
        
        # General style
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {COLORS['background']};
            }}
        """)
        
    def create_sidebar(self):
        """Create the side panel with the sensors (always black)."""
        sidebar = QFrame()
        sidebar.setMaximumWidth(SIDEBAR_WIDTH)
        sidebar.setMinimumWidth(SIDEBAR_WIDTH)
        sidebar.setStyleSheet(f"""
            QFrame {{
                background-color: #000000;
                border-right: 2px solid #1C2128;
            }}
        """)

        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(15, 20, 15, 20)
        
        # Logo and title
        # Logo of the Universidad Militar Nueva Granada
        logo_label = QLabel()
        # Absolute path of the script directory
        script_dir = os.path.dirname(os.path.abspath(__file__))
        logo_path = os.path.join(script_dir, "assets", "logo_umng.png")
        
        if os.path.exists(logo_path):
            pixmap = QPixmap(logo_path)
            # Scale the logo keeping its aspect ratio
            scaled_pixmap = pixmap.scaled(90, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_label.setPixmap(scaled_pixmap)
            logo_label.setAlignment(Qt.AlignCenter)
            logo_label.setStyleSheet("padding: 10px; background-color: #000000;")
        else:
            # If the logo is missing, fall back to an emoji
            logo_label.setText("⛅")
            logo_label.setFont(QFont("Arial", 48))
            logo_label.setAlignment(Qt.AlignCenter)
            logo_label.setStyleSheet("background-color: #000000;")
        
        layout.addWidget(logo_label)
        
        title_label = QLabel("WEATHER\nSTATION")
        self.sidebar_title = title_label
        title_label.setFont(QFont("Arial", 13, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setWordWrap(True)
        # Title in vibrant cyan
        title_label.setStyleSheet(f"""
            color: qlineargradient(x1:0, y1:0, x2:1, y2:1, 
                stop:0 #06B6D4, stop:1 #0EA5E9);
            padding: 8px;
            font-weight: bold;
        """)
        layout.addWidget(title_label)
        
        # Cyan separator
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"background-color: #06B6D4; max-height: 2px;")
        layout.addWidget(line)
        
        # Scroll area for the sensors
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: #000000;
            }
            QScrollBar:vertical {
                background-color: #0A0A0A;
                width: 10px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background-color: #06B6D4;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #0EA5E9;
            }
        """)
        
        sensors_widget = QWidget()
        sensors_widget.setStyleSheet("background-color: #000000;")
        sensors_layout = QVBoxLayout()
        sensors_layout.setSpacing(10)
        sensors_layout.setContentsMargins(0, 0, 5, 0)
        
        # Create the sensor cards
        self.sensor_cards = {}
        for sensor_key, sensor_config in SENSORS.items():
            card = SensorCard(sensor_key, sensor_config)
            card.setCursor(Qt.PointingHandCursor)
            self.sensor_cards[sensor_key] = card
            sensors_layout.addWidget(card)
        
        sensors_widget.setLayout(sensors_layout)
        scroll.setWidget(sensors_widget)
        layout.addWidget(scroll, stretch=1)
        
        # Action buttons
        action_layout = QVBoxLayout()
        action_layout.setSpacing(10)
        
        # Export button
        export_btn = QPushButton("📊 Export Data")
        export_btn.clicked.connect(self.export_data)
        export_btn.setMinimumHeight(45)
        export_btn.setStyleSheet(self.get_action_button_style('#06B6D4'))
        action_layout.addWidget(export_btn)
        
        # Info button
        info_btn = QPushButton("ℹ️ Information")
        info_btn.clicked.connect(self.show_info_dialog)
        info_btn.setMinimumHeight(45)
        info_btn.setStyleSheet(self.get_action_button_style('#EF4444'))  # Vibrant red
        action_layout.addWidget(info_btn)
        
        layout.addLayout(action_layout)
        
        # Connection status
        self.connection_label = QLabel("⚠️ Disconnected")
        self.connection_label.setFont(QFont("Arial", 9, QFont.Bold))
        self.connection_label.setAlignment(Qt.AlignCenter)
        self.connection_label.setStyleSheet(f"""
            QLabel {{
                color: #F59E0B;
                padding: 10px;
                background-color: #161B22;
                border-radius: 8px;
                border: 2px solid #F59E0B;
            }}
        """)
        layout.addWidget(self.connection_label)
        
        sidebar.setLayout(layout)
        return sidebar
        
    def get_action_button_style(self, color):
        """Return the style sheet for the action buttons."""
        return f"""
            QPushButton {{
                background-color: {color};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #10B981;
            }}
            QPushButton:pressed {{
                background-color: #161B22;
            }}
        """
        
    def create_header(self):
        """Create the header with the title and controls."""
        header = QFrame()
        header.setMaximumHeight(80)
        header.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['panel']};
                border-radius: 10px;
                border: 2px solid {COLORS['border']};
            }}
        """)
        
        layout = QHBoxLayout()
        layout.setContentsMargins(20, 12, 20, 12)
        
        # Title of the current sensor
        self.sensor_title = QLabel(f"{SENSORS['light']['icon']} {SENSORS['light']['name']}")
        self.sensor_title.setFont(QFont("Arial", 18, QFont.Bold))
        self.sensor_title.setStyleSheet(f"color: {COLORS['accent_cyan']};")
        layout.addWidget(self.sensor_title, stretch=1)
        
        # Clock and run time (center)
        time_container = QWidget()
        time_layout = QVBoxLayout()
        time_layout.setSpacing(2)
        time_layout.setContentsMargins(0, 0, 0, 0)
        
        self.clock_label = QLabel("00:00:00")
        self.clock_label.setFont(QFont("Arial", 10))
        self.clock_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
        self.clock_label.setAlignment(Qt.AlignCenter)
        time_layout.addWidget(self.clock_label)
        
        self.uptime_label = QLabel("⏱️ 00:00:00")
        self.uptime_label.setFont(QFont("Arial", 9))
        self.uptime_label.setStyleSheet(f"color: {COLORS['text_secondary']};")
        self.uptime_label.setAlignment(Qt.AlignCenter)
        time_layout.addWidget(self.uptime_label)
        
        time_container.setLayout(time_layout)
        layout.addWidget(time_container)
        
        # Theme button
        self.theme_btn = QPushButton("🌙 Dark")
        self.theme_btn.setMinimumSize(100, 40)
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.theme_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['accent_orange']};
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {COLORS['accent_cyan']};
            }}
        """)
        layout.addWidget(self.theme_btn)
        
        header.setLayout(layout)
        return header
        
    def create_graph_tabs(self):
        """Create the graph tabs."""
        tabs = QTabWidget()
        tabs.setStyleSheet(f"""
            QTabWidget::pane {{
                border: 2px solid {COLORS['border']};
                border-radius: 8px;
                background-color: {COLORS['panel']};
                top: -1px;
            }}
            QTabBar::tab {{
                background-color: {COLORS['background']};
                color: {COLORS['text_primary']};
                padding: 12px 24px;
                margin-right: 4px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-weight: bold;
                font-size: 12px;
            }}
            QTabBar::tab:selected {{
                background-color: {COLORS['accent_cyan']};
                color: white;
            }}
            QTabBar::tab:hover {{
                background-color: {COLORS['panel_hover']};
            }}
        """)
        
        # Tab 1: individual view
        self.single_view_tab = self.create_single_graph_view()
        tabs.addTab(self.single_view_tab, "📈 Individual View")
        
        # Tab 2: comparison view
        self.multi_view_tab = self.create_multi_graph_view()
        tabs.addTab(self.multi_view_tab, "📊 Comparison View")
        
        # Tab 3: full dashboard
        self.dashboard_tab = self.create_dashboard_view()
        tabs.addTab(self.dashboard_tab, "🎛️ Dashboard")
        
        return tabs
        
    def create_single_graph_view(self):
        """Single-sensor graph view."""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Configure the graph
        pg.setConfigOptions(antialias=True)
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground(COLORS['graph_bg'])
        self.plot_widget.setMinimumHeight(400)
        self.plot_widget.showGrid(x=True, y=True, alpha=COLORS['grid_alpha'])
        self.plot_widget.setLabel('left', 'Value')
        self.plot_widget.setLabel('bottom', 'Time', units='s')
        
        # Plain numeric axes
        axis_left = self.plot_widget.getAxis('left')
        axis_bottom = self.plot_widget.getAxis('bottom')
        axis_left.setPen(pg.mkPen(color=COLORS['text_primary'], width=2))
        axis_bottom.setPen(pg.mkPen(color=COLORS['text_primary'], width=2))
        axis_left.setTextPen(COLORS['text_primary'])
        axis_bottom.setTextPen(COLORS['text_primary'])
        axis_left.enableAutoSIPrefix(False)  # Disable SI prefixes
        axis_bottom.enableAutoSIPrefix(False)  # Disable SI prefixes
        
        # Data curve with performance optimizations
        self.plot_curve = self.plot_widget.plot(
            pen=pg.mkPen(color=SENSORS['light']['color'], width=3),
            clipToView=True,  # Optimization: draw only what is visible
            autoDownsample=True  # Optimization: automatic downsampling
        )
        
        layout.addWidget(self.plot_widget)
        
        # Statistics panel below
        stats_panel = self.create_stats_panel()
        layout.addWidget(stats_panel)
        
        widget.setLayout(layout)
        return widget
        
    def create_stats_panel(self):
        """Real-time statistics panel."""
        panel = QFrame()
        panel.setMaximumHeight(85)
        panel.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['background']};
                border-radius: 8px;
                border: 2px solid {COLORS['border']};
            }}
        """)
        
        layout = QGridLayout()
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)
        
        # Create the statistics labels
        self.stats_labels = {}
        self.stats_title_labels = {}  # Keep the title labels to update the theme
        stats_items = [
            ('current', 'Current', 0, 0),
            ('min', 'Minimum', 0, 1),
            ('max', 'Maximum', 0, 2),
            ('avg', 'Average', 0, 3),
        ]
        
        for key, title, row, col in stats_items:
            container = QWidget()
            container_layout = QVBoxLayout()
            container_layout.setSpacing(2)
            container_layout.setContentsMargins(5, 0, 5, 0)
            
            title_label = QLabel(title)
            title_label.setFont(QFont("Arial", 8))
            title_label.setAlignment(Qt.AlignCenter)
            # Secondary text color of the active (dark) theme; apply_theme updates it
            title_label.setStyleSheet(f"color: {COLORS['text_secondary']}; background: transparent;")
            
            value_label = QLabel("--")
            value_label.setFont(QFont("Arial", 14, QFont.Bold))
            value_label.setAlignment(Qt.AlignCenter)
            value_label.setStyleSheet(f"color: {COLORS['accent_cyan']}; background: transparent;")
            
            container_layout.addWidget(title_label)
            container_layout.addWidget(value_label)
            container.setLayout(container_layout)
            
            layout.addWidget(container, row, col)
            self.stats_labels[key] = value_label
            self.stats_title_labels[key] = title_label  # Keep the reference
        
        panel.setLayout(layout)
        return panel
        
    def create_multi_graph_view(self):
        """Comparison view of all sensors."""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Normalized graph
        self.multi_plot_widget = pg.PlotWidget()
        self.multi_plot_widget.setBackground(COLORS['graph_bg'])
        self.multi_plot_widget.setMinimumHeight(450)
        self.multi_plot_widget.showGrid(x=True, y=True, alpha=COLORS['grid_alpha'])
        self.multi_plot_widget.setLabel('left', 'Normalized value (%)')
        self.multi_plot_widget.setLabel('bottom', 'Time', units='s')
        
        # Plain numeric axes
        axis_left = self.multi_plot_widget.getAxis('left')
        axis_bottom = self.multi_plot_widget.getAxis('bottom')
        axis_left.setPen(pg.mkPen(color=COLORS['text_primary'], width=2))
        axis_bottom.setPen(pg.mkPen(color=COLORS['text_primary'], width=2))
        axis_left.setTextPen(COLORS['text_primary'])
        axis_bottom.setTextPen(COLORS['text_primary'])
        axis_left.enableAutoSIPrefix(False)  # Disable SI prefixes
        axis_bottom.enableAutoSIPrefix(False)  # Disable SI prefixes
        self.multi_plot_widget.setYRange(0, 100)
        
        # Create one curve per sensor
        self.multi_curves = {}
        legend = self.multi_plot_widget.addLegend()
        for sensor_key, sensor_config in SENSORS.items():
            curve = self.multi_plot_widget.plot(
                pen=pg.mkPen(color=sensor_config['graph_color'], width=2),
                name=f"{sensor_config['icon']} {sensor_config['name']}",
                clipToView=True,  # Optimization: draw only what is visible
                autoDownsample=True  # Optimization: automatic downsampling
            )
            self.multi_curves[sensor_key] = curve
        
        layout.addWidget(self.multi_plot_widget)
        widget.setLayout(layout)
        return widget
        
    def create_dashboard_view(self):
        """Dashboard view with mini graphs."""
        widget = QWidget()
        layout = QGridLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # Create a mini graph for each sensor
        self.mini_plots = {}
        row, col = 0, 0
        max_cols = 2
        
        for sensor_key, sensor_config in SENSORS.items():
            mini_plot = pg.PlotWidget()
            mini_plot.setBackground(COLORS['graph_bg'])
            mini_plot.setMinimumHeight(180)
            mini_plot.setMaximumHeight(240)
            mini_plot.showGrid(x=True, y=True, alpha=0.2)
            mini_plot.setTitle(
                f"{sensor_config['icon']} {sensor_config['name']}",
                color=sensor_config['color'],
                size='10pt'
            )
            mini_plot.setLabel('left', sensor_config['unit'])
            mini_plot.getAxis('left').setTextPen(COLORS['text_primary'])
            mini_plot.getAxis('bottom').setTextPen(COLORS['text_primary'])
            
            curve = mini_plot.plot(pen=pg.mkPen(color=sensor_config['graph_color'], width=2))
            
            self.mini_plots[sensor_key] = {
                'widget': mini_plot,
                'curve': curve
            }
            
            layout.addWidget(mini_plot, row, col)
            
            col += 1
            if col >= max_cols:
                col = 0
                row += 1
        
        widget.setLayout(layout)
        return widget
        
    def create_controls(self):
        """Bottom control panel."""
        panel = QFrame()
        self.controls_panel = panel
        panel.setMaximumHeight(85)
        panel.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['panel']};
                border-radius: 10px;
                border: 2px solid {COLORS['border']};
            }}
        """)
        
        layout = QHBoxLayout()
        layout.setContentsMargins(20, 12, 20, 12)
        layout.setSpacing(12)
        
        # Zoom label
        zoom_label = QLabel("🔍 Time window:")
        self.zoom_label = zoom_label
        zoom_label.setFont(QFont("Arial", 10, QFont.Bold))
        zoom_label.setStyleSheet(f"color: {COLORS['text_primary']};")
        layout.addWidget(zoom_label)
        
        # Zoom buttons
        self.zoom_buttons = {}
        for zoom_key, zoom_info in ZOOM_LEVELS.items():
            btn = QPushButton(zoom_info['label'])
            btn.setMinimumSize(75, 45)
            btn.setFont(QFont("Arial", 9, QFont.Bold))
            btn.clicked.connect(lambda checked, key=zoom_key: self.set_zoom_level(key))
            btn.setProperty('zoom_key', zoom_key)
            
            if zoom_key == self.current_zoom_level:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {COLORS['accent_green']};
                        color: white;
                        border: none;
                        border-radius: 8px;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {COLORS['background']};
                        color: {COLORS['text_primary']};
                        border: 2px solid {COLORS['border']};
                        border-radius: 8px;
                    }}
                    QPushButton:hover {{
                        background-color: {COLORS['panel_hover']};
                        border: 2px solid {COLORS['accent_cyan']};
                    }}
                """)
            
            self.zoom_buttons[zoom_key] = btn
            layout.addWidget(btn)
        
        layout.addStretch()
        
        # Clear data button
        clear_btn = QPushButton("🗑️ Clear")
        clear_btn.setMinimumSize(110, 45)
        clear_btn.setFont(QFont("Arial", 9, QFont.Bold))
        clear_btn.clicked.connect(self.clear_data)
        clear_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['accent_red']};
                color: white;
                border: none;
                border-radius: 8px;
            }}
            QPushButton:hover {{
                background-color: {COLORS['accent_orange']};
            }}
        """)
        layout.addWidget(clear_btn)
        
        panel.setLayout(layout)
        return panel
        
    def setup_communication(self):
        """Start the thread that polls the ESP32."""
        print(f"Connecting to the ESP32 at {self.esp32_ip}:{self.esp32_port} ...")
        
        self.communicator = ESP32Communicator(self.esp32_ip, self.esp32_port)
        self.communicator.data_received.connect(self.on_data_received)
        self.communicator.connection_status.connect(self.on_connection_status)
        self.communicator.start()
        
    def setup_timers(self):
        """Configure the timers."""
        # Graph timer
        self.graph_timer = QTimer()
        self.graph_timer.timeout.connect(self.update_graphs)
        self.graph_timer.start(GRAPH_UPDATE_RATE)
        
        # Statistics timer
        self.stats_timer = QTimer()
        self.stats_timer.timeout.connect(self.update_stats)
        self.stats_timer.start(STATS_UPDATE_INTERVAL)
        
        # Alarm timer
        self.alarm_timer = QTimer()
        self.alarm_timer.timeout.connect(self.check_alarms)
        self.alarm_timer.start(ALARM_CHECK_INTERVAL)
        
        # Clock and run-time timer
        self.clock_timer = QTimer()
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)  # Update every second
        
    def on_data_received(self, data):
        """Store the readings received from the ESP32 (None = invalid or missing)."""
        # The relative time base is used instead of the ESP32 uptime.
        for sensor_key in SENSORS:
            self.data_manager.add_data(sensor_key, data.get(sensor_key))
        
    def on_connection_status(self, connected, message):
        """Update the connection status label."""
        if not connected:
            # Mark every sensor as "no data" so stale values are not shown as current.
            for sensor_key in SENSORS:
                self.data_manager.add_data(sensor_key, None)
        if connected:
            self.connection_label.setText(f"✓ {message}")
            self.connection_label.setStyleSheet(f"""
                QLabel {{
                    color: #10B981;
                    padding: 10px;
                    background-color: #161B22;
                    border-radius: 8px;
                    border: 2px solid #10B981;
                    font-weight: bold;
                }}
            """)
        else:
            self.connection_label.setText(f"✗ {message}")
            self.connection_label.setStyleSheet(f"""
                QLabel {{
                    color: #EF4444;
                    padding: 10px;
                    background-color: #161B22;
                    border-radius: 8px;
                    border: 2px solid #EF4444;
                    font-weight: bold;
                }}
            """)
            
    def update_graphs(self):
        """Update the graphs of the active tab."""
        current_tab_index = self.graph_tabs.currentIndex()
        
        # Individual view
        if current_tab_index == 0:
            self.update_single_graph()
        
        # Comparison view
        elif current_tab_index == 1:
            self.update_multi_graph()
        
        # Dashboard
        elif current_tab_index == 2:
            self.update_dashboard_graphs()
            
    def update_single_graph(self):
        """Update the single-sensor graph."""
        timestamps, values = self.data_manager.get_plot_data(self.current_sensor)
        
        if len(timestamps) > 1:
            # Apply zoom
            max_time = timestamps[-1]
            min_time = max_time - self.current_zoom_seconds
            mask = timestamps >= min_time
            timestamps = timestamps[mask]
            values = values[mask]
            
            if len(timestamps) > 0:
                self.plot_curve.setData(timestamps, values, connect='finite')
                self.plot_widget.setXRange(timestamps[0], timestamps[-1], padding=0.02)
                
                # Adjust the grid to the zoom level
                time_range = timestamps[-1] - timestamps[0]
                if time_range > 0:
                    # Pick a suitable grid spacing
                    if time_range <= 30:  # 30 seconds or less
                        x_grid_spacing = 5  # every 5 seconds
                    elif time_range <= 60:  # 1 minute
                        x_grid_spacing = 10  # every 10 seconds
                    elif time_range <= 120:  # 2 minutes
                        x_grid_spacing = 20  # every 20 seconds
                    else:  # more than 2 minutes
                        x_grid_spacing = 30  # every 30 seconds
                    
                    # Apply the dynamic grid spacing
                    axis_bottom = self.plot_widget.getAxis('bottom')
                    axis_bottom.setTickSpacing(major=x_grid_spacing, minor=x_grid_spacing/5)
                
                # Auto-range Y from the valid (finite) readings only
                finite = values[np.isfinite(values)]
                if len(finite) > 0:
                    data_min = float(np.min(finite))
                    data_max = float(np.max(finite))
                    padding = max((data_max - data_min) * 0.05, 0.5)
                    self.plot_widget.setYRange(max(0, data_min - padding),
                                               data_max + padding, padding=0)
                        
    def update_multi_graph(self):
        """Update the comparison graph."""
        max_time_found = None
        
        for sensor_key, curve in self.multi_curves.items():
            timestamps, values = self.data_manager.get_plot_data(sensor_key)
            
            if len(timestamps) > 1:
                # Apply zoom
                max_time = timestamps[-1]
                if max_time_found is None or max_time > max_time_found:
                    max_time_found = max_time
                
                min_time = max_time - self.current_zoom_seconds
                mask = timestamps >= min_time
                timestamps = timestamps[mask]
                values = values[mask]
                
                if len(timestamps) > 0 and len(values) > 0:
                    # Normalize to 0-100 %
                    sensor_config = SENSORS[sensor_key]
                    min_val = sensor_config.get('min', 0)
                    max_val = sensor_config.get('max', 100)
                    
                    if max_val - min_val != 0:
                        normalized = ((values - min_val) / (max_val - min_val)) * 100.0
                        normalized = np.clip(normalized, 0, 100)
                        curve.setData(timestamps, normalized, connect='finite')
                    else:
                        curve.setData(timestamps, values, connect='finite')
        
        # Adjust the grid to the zoom level (once)
        if max_time_found is not None:
            time_range = self.current_zoom_seconds
            if time_range <= 30:
                x_grid_spacing = 5
            elif time_range <= 60:
                x_grid_spacing = 10
            elif time_range <= 120:
                x_grid_spacing = 20
            else:
                x_grid_spacing = 30
            
            axis_bottom = self.multi_plot_widget.getAxis('bottom')
            axis_bottom.setTickSpacing(major=x_grid_spacing, minor=x_grid_spacing/5)
                        
    def update_dashboard_graphs(self):
        """Update the dashboard mini graphs."""
        for sensor_key, plot_data in self.mini_plots.items():
            timestamps, values = self.data_manager.get_plot_data(sensor_key)
            
            if len(timestamps) > 1:
                # Apply zoom
                max_time = timestamps[-1]
                min_time = max_time - self.current_zoom_seconds
                mask = timestamps >= min_time
                timestamps = timestamps[mask]
                values = values[mask]
                
                if len(timestamps) > 0:
                    plot_data['curve'].setData(timestamps, values, connect='finite')
                    plot_data['widget'].setXRange(timestamps[0], timestamps[-1], padding=0.02)
                    
    def update_stats(self):
        """Update the statistics and the sensor cards."""
        for sensor_key, card in self.sensor_cards.items():
            value = self.data_manager.get_current_value(sensor_key)
            stats = self.data_manager.get_stats(sensor_key)
            status = self.data_manager.get_sensor_status(sensor_key)
            
            card.update_value(value, stats, status)
        
        # Update the statistics panel of the current sensor
        if self.current_sensor:
            stats = self.data_manager.get_stats(self.current_sensor)
            sensor_config = SENSORS[self.current_sensor]
            
            if stats.get('count', 0) > 0:
                for key in ('current', 'min', 'max', 'avg'):
                    self.stats_labels[key].setText(f"{stats[key]:.1f} {sensor_config['unit']}")
            else:
                for key in ('current', 'min', 'max', 'avg'):
                    self.stats_labels[key].setText("--")
    
    def update_clock(self):
        """Update the clock and the run time."""
        from datetime import datetime
        
        # Current time
        current_time = datetime.now().strftime("%H:%M:%S")
        self.clock_label.setText(f"🕐 {current_time}")
        
        # Run time
        elapsed = time.time() - self.start_time
        hours = int(elapsed // 3600)
        minutes = int((elapsed % 3600) // 60)
        seconds = int(elapsed % 60)
        self.uptime_label.setText(f"⏱️ {hours:02d}:{minutes:02d}:{seconds:02d}")
                
    def check_alarms(self):
        """Evaluate and manage the alarms. A missing reading raises no threshold alarm."""
        any_alarm_active = False
        
        for sensor_key in SENSORS:
            alarm_triggered = self.data_manager.is_alarm(sensor_key)
            alarm_state = self.active_alarms[sensor_key]
            
            if alarm_triggered and not alarm_state['silenced']:
                if not alarm_state['active']:
                    self.activate_alarm(sensor_key, self.data_manager.get_current_value(sensor_key))
                any_alarm_active = True
            else:
                if alarm_state['active']:
                    self.deactivate_alarm(sensor_key)
                if not alarm_triggered:
                    alarm_state['silenced'] = False
        
        # Control the sound
        if any_alarm_active and self.alarm_sound:
            try:
                if not pygame.mixer.get_busy():
                    self.alarm_sound.play(-1)
            except Exception as e:
                print(f"Error playing the alarm: {e}")
        else:
            if self.alarm_sound:
                try:
                    self.alarm_sound.stop()
                except Exception as e:
                    print(f"Error stopping the alarm: {e}")
                    
    def activate_alarm(self, sensor_key, value):
        """Activate an alarm."""
        self.active_alarms[sensor_key]['active'] = True
        
    def deactivate_alarm(self, sensor_key):
        """Deactivate an alarm."""
        self.active_alarms[sensor_key]['active'] = False
        
    def select_sensor(self, sensor_key):
        """Select a sensor."""
        self.current_sensor = sensor_key
        sensor_config = SENSORS[sensor_key]
        
        # Update the title
        self.sensor_title.setText(f"{sensor_config['icon']} {sensor_config['name']}")
        
        # Update the card styles
        for key, card in self.sensor_cards.items():
            card.update_style(key == sensor_key)
        
        # Update the curve color
        self.plot_curve.setPen(pg.mkPen(color=sensor_config['graph_color'], width=3))
        self.plot_widget.setLabel('left', sensor_config['unit'])
        
    def set_zoom_level(self, zoom_key):
        """Change the zoom level."""
        self.current_zoom_level = zoom_key
        self.current_zoom_seconds = ZOOM_LEVELS[zoom_key]['seconds']
        
        # Update the button styles
        self.update_zoom_buttons_style()
    
    def update_zoom_buttons_style(self):
        """Update the zoom button styles."""
        # In the light theme, buttons still use dark colors
        button_bg = DARK_THEME['background'] if not self.is_dark_theme else COLORS['background']
        button_text = DARK_THEME['text_primary'] if not self.is_dark_theme else COLORS['text_primary']
        button_border = DARK_THEME['border'] if not self.is_dark_theme else COLORS['border']
        button_hover_bg = DARK_THEME['panel_hover'] if not self.is_dark_theme else COLORS['panel_hover']
        
        for key, btn in self.zoom_buttons.items():
            if key == self.current_zoom_level:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {COLORS['accent_green']};
                        color: white;
                        border: none;
                        border-radius: 8px;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {button_bg};
                        color: {button_text};
                        border: 2px solid {button_border};
                        border-radius: 8px;
                    }}
                    QPushButton:hover {{
                        background-color: {button_hover_bg};
                        border: 2px solid {COLORS['accent_cyan']};
                    }}
                """)
                
    def toggle_theme(self):
        """Switch between the light and dark themes."""
        global COLORS
        
        self.is_dark_theme = not self.is_dark_theme
        
        if self.is_dark_theme:
            COLORS.update(DARK_THEME)
            self.theme_btn.setText("🌙 Dark")
        else:
            COLORS.update(LIGHT_THEME)
            self.theme_btn.setText("☀️ Light")
        
        # Update all the styles
        self.apply_theme()
        
    def apply_theme(self):
        """Apply the theme to the whole interface."""
        # Update the main window
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {COLORS['background']};
            }}
        """)
        
        # Update the sidebar (always pure black in both themes)
        sidebar_bg = '#000000'  # Always pure black
        sidebar_border = '#1C2128'  # Dark blue-gray border
        
        self.sidebar.setStyleSheet(f"""
            QFrame {{
                background-color: {sidebar_bg};
                border-right: 2px solid {sidebar_border};
            }}
        """)
        
        # Update the sidebar title
        self.sidebar_title.setStyleSheet(f"color: {COLORS['accent_cyan']}; padding: 8px;")
        
        # Update the main area
        self.right_panel.setStyleSheet(f"background-color: {COLORS['background']};")
        
        # Update the header
        self.sensor_title.setStyleSheet(f"color: {COLORS['accent_cyan']};")
        self.theme_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['accent_orange']};
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {COLORS['accent_cyan']};
            }}
        """)
        
        # Update the graphs
        self.plot_widget.setBackground(COLORS['graph_bg'])
        self.plot_widget.showGrid(x=True, y=True, alpha=COLORS['grid_alpha'])
        self.plot_widget.getAxis('left').setPen(pg.mkPen(color=COLORS['text_primary'], width=2))
        self.plot_widget.getAxis('bottom').setPen(pg.mkPen(color=COLORS['text_primary'], width=2))
        self.plot_widget.getAxis('left').setTextPen(COLORS['text_primary'])
        self.plot_widget.getAxis('bottom').setTextPen(COLORS['text_primary'])
        
        self.multi_plot_widget.setBackground(COLORS['graph_bg'])
        self.multi_plot_widget.showGrid(x=True, y=True, alpha=COLORS['grid_alpha'])
        self.multi_plot_widget.getAxis('left').setPen(pg.mkPen(color=COLORS['text_primary'], width=2))
        self.multi_plot_widget.getAxis('bottom').setPen(pg.mkPen(color=COLORS['text_primary'], width=2))
        self.multi_plot_widget.getAxis('left').setTextPen(COLORS['text_primary'])
        self.multi_plot_widget.getAxis('bottom').setTextPen(COLORS['text_primary'])
        
        # Update the dashboard mini plots
        for sensor_key, plot_data in self.mini_plots.items():
            plot_data['widget'].setBackground(COLORS['graph_bg'])
            plot_data['widget'].getAxis('left').setTextPen(COLORS['text_primary'])
            plot_data['widget'].getAxis('bottom').setTextPen(COLORS['text_primary'])
        
        # Update the sensor cards
        for card in self.sensor_cards.values():
            card.update_style(card.is_selected)
        
        # Update the statistics value labels
        for label in self.stats_labels.values():
            label.setStyleSheet(f"color: {COLORS['accent_cyan']}; background: transparent;")
        
        # Update the statistics title labels (Current, Minimum, Maximum, Average)
        # Light theme: pure black; dark theme: secondary gray
        title_color = '#000000' if not self.is_dark_theme else COLORS['text_secondary']
        if hasattr(self, 'stats_title_labels'):
            for label in self.stats_title_labels.values():
                label.setStyleSheet(f"color: {title_color}; background: transparent; font-weight: bold;")
        
        # Update the control panel (always dark)
        control_bg = DARK_THEME['panel'] if not self.is_dark_theme else COLORS['panel']
        control_border = DARK_THEME['border'] if not self.is_dark_theme else COLORS['border']
        control_text = DARK_THEME['text_primary'] if not self.is_dark_theme else COLORS['text_primary']
        
        self.controls_panel.setStyleSheet(f"""
            QFrame {{
                background-color: {control_bg};
                border-radius: 10px;
                border: 2px solid {control_border};
            }}
        """)
        self.zoom_label.setStyleSheet(f"color: {control_text};")
        
        # Update the zoom buttons (always dark)
        self.update_zoom_buttons_style()
        
    def clear_data(self):
        """Clear all the data."""
        reply = QMessageBox.question(
            self,
            'Confirm',
            'Are you sure you want to clear all the data?',
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.data_manager.clear_data()
            
    def export_data(self):
        """Export the stored data to a CSV or JSON file."""
        # Create the export directory if needed
        export_dir = DEFAULT_EXPORT_PATH
        try:
            os.makedirs(export_dir, exist_ok=True)
        except OSError as e:
            print(f"Could not create the export directory: {e}")
            export_dir = "."  # Fall back to the current directory
        
        default_filename = os.path.join(export_dir, f"weather_station_{time.strftime('%Y%m%d_%H%M%S')}")
        
        filename, filter_type = QFileDialog.getSaveFileName(
            self,
            "Export Data",
            default_filename,
            "CSV (*.csv);;JSON (*.json)"
        )
        
        if not filename:
            return
        
        as_csv = 'csv' in filter_type.lower()
        extension = '.csv' if as_csv else '.json'
        if not filename.lower().endswith(extension):
            filename += extension
        
        if as_csv:
            success = self.data_manager.export_data_csv(filename)
        else:
            success = self.data_manager.export_data_json(filename)
        
        if success:
            QMessageBox.information(self, "Success", f"Data exported to:\n{filename}")
        else:
            QMessageBox.warning(self, "Error", "The data could not be exported")
                
    def show_info_dialog(self):
        """Show the information dialog."""
        dialog = InfoDialog(self)
        dialog.exec_()
        
    def closeEvent(self, event):
        """Handle closing the window."""
        if hasattr(self, 'communicator'):
            self.communicator.stop()
        
        if self.alarm_sound:
            try:
                self.alarm_sound.stop()
            except Exception as e:
                print(f"Error stopping the alarm on close: {e}")
        
        event.accept()


def main():
    """Application entry point."""
    app = QApplication(sys.argv)
    app.setFont(QFont("Arial", 10))
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
