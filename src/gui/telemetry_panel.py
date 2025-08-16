"""Telemetry Display Panel"""

import tkinter as tk
import customtkinter as ctk
import logging
from typing import Optional

from .styles import COLORS, FONTS, PADDING
from ..tello_api import TelloAPI
from ..models import DroneStatus

logger = logging.getLogger(__name__)


class TelemetryPanel:
    def __init__(self, parent, api: TelloAPI):
        self.api = api
        
        # Create main frame
        self.frame = ctk.CTkFrame(parent, fg_color=COLORS['bg_secondary'])
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup the telemetry panel UI"""
        # Title
        title = ctk.CTkLabel(
            self.frame,
            text="Telemetry",
            font=FONTS['heading'],
            text_color=COLORS['text_primary']
        )
        title.pack(pady=PADDING['medium'])
        
        # Create telemetry sections
        self._create_battery_section()
        self._create_altitude_section()
        self._create_speed_section()
        self._create_temperature_section()
        self._create_flight_time_section()
        self._create_status_section()
    
    def _create_battery_section(self):
        """Create battery status display"""
        section = self._create_section("Battery")
        
        # Battery percentage label
        self.battery_label = ctk.CTkLabel(
            section,
            text="---%",
            font=("Segoe UI", 28, "bold"),
            text_color=COLORS['text_primary']
        )
        self.battery_label.pack()
        
        # Battery bar
        self.battery_bar = ctk.CTkProgressBar(
            section,
            width=200,
            height=20,
            corner_radius=10,
            fg_color=COLORS['bg_primary'],
            progress_color=COLORS['battery_high']
        )
        self.battery_bar.pack(pady=PADDING['small'])
        self.battery_bar.set(0)
        
        # Battery status text
        self.battery_status = ctk.CTkLabel(
            section,
            text="Not Connected",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        )
        self.battery_status.pack()
    
    def _create_altitude_section(self):
        """Create altitude display"""
        section = self._create_section("Altitude")
        
        self.altitude_label = ctk.CTkLabel(
            section,
            text="--- cm",
            font=("Segoe UI", 20, "bold"),
            text_color=COLORS['text_primary']
        )
        self.altitude_label.pack()
        
        self.altitude_feet = ctk.CTkLabel(
            section,
            text="(--- ft)",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        )
        self.altitude_feet.pack()
    
    def _create_speed_section(self):
        """Create speed display"""
        section = self._create_section("Speed")
        
        self.speed_label = ctk.CTkLabel(
            section,
            text="--- cm/s",
            font=("Segoe UI", 20, "bold"),
            text_color=COLORS['text_primary']
        )
        self.speed_label.pack()
        
        self.speed_mph = ctk.CTkLabel(
            section,
            text="(--- mph)",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        )
        self.speed_mph.pack()
    
    def _create_temperature_section(self):
        """Create temperature display"""
        section = self._create_section("Temperature")
        
        self.temp_label = ctk.CTkLabel(
            section,
            text="---°C",
            font=("Segoe UI", 20, "bold"),
            text_color=COLORS['text_primary']
        )
        self.temp_label.pack()
        
        self.temp_fahrenheit = ctk.CTkLabel(
            section,
            text="(---°F)",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        )
        self.temp_fahrenheit.pack()
    
    def _create_flight_time_section(self):
        """Create flight time display"""
        section = self._create_section("Flight Time")
        
        self.flight_time_label = ctk.CTkLabel(
            section,
            text="--:--",
            font=("Segoe UI", 20, "bold"),
            text_color=COLORS['text_primary']
        )
        self.flight_time_label.pack()
        
        self.flight_time_desc = ctk.CTkLabel(
            section,
            text="minutes:seconds",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        )
        self.flight_time_desc.pack()
    
    def _create_status_section(self):
        """Create status indicators"""
        section = self._create_section("Status")
        
        # Create status grid
        status_grid = ctk.CTkFrame(section, fg_color=COLORS['bg_tertiary'])
        status_grid.pack(fill="x", padx=PADDING['small'])
        
        # Flying status
        self.flying_frame = ctk.CTkFrame(status_grid, fg_color=COLORS['bg_tertiary'])
        self.flying_frame.pack(pady=PADDING['small'])
        
        self.flying_indicator = ctk.CTkFrame(
            self.flying_frame,
            width=12,
            height=12,
            corner_radius=6,
            fg_color=COLORS['text_disabled']
        )
        self.flying_indicator.pack(side="left", padx=(0, PADDING['small']))
        
        ctk.CTkLabel(
            self.flying_frame,
            text="Flying",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        ).pack(side="left")
        
        # Streaming status
        self.streaming_frame = ctk.CTkFrame(status_grid, fg_color=COLORS['bg_tertiary'])
        self.streaming_frame.pack(pady=PADDING['small'])
        
        self.streaming_indicator = ctk.CTkFrame(
            self.streaming_frame,
            width=12,
            height=12,
            corner_radius=6,
            fg_color=COLORS['text_disabled']
        )
        self.streaming_indicator.pack(side="left", padx=(0, PADDING['small']))
        
        ctk.CTkLabel(
            self.streaming_frame,
            text="Streaming",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        ).pack(side="left")
        
        # Mission pad status
        self.mission_pad_frame = ctk.CTkFrame(status_grid, fg_color=COLORS['bg_tertiary'])
        self.mission_pad_frame.pack(pady=PADDING['small'])
        
        self.mission_pad_indicator = ctk.CTkFrame(
            self.mission_pad_frame,
            width=12,
            height=12,
            corner_radius=6,
            fg_color=COLORS['text_disabled']
        )
        self.mission_pad_indicator.pack(side="left", padx=(0, PADDING['small']))
        
        ctk.CTkLabel(
            self.mission_pad_frame,
            text="Mission Pads",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        ).pack(side="left")
    
    def _create_section(self, title: str) -> ctk.CTkFrame:
        """Create a telemetry section"""
        section = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_tertiary'])
        section.pack(fill="x", padx=PADDING['medium'], pady=PADDING['small'])
        
        # Section title
        ctk.CTkLabel(
            section,
            text=title,
            font=FONTS['subheading'],
            text_color=COLORS['text_primary']
        ).pack(pady=(PADDING['small'], 0))
        
        return section
    
    def update_telemetry(self):
        """Update all telemetry displays"""
        if not self.api.drone:
            self._update_disconnected()
            return
        
        try:
            status = self.api.get_status()
            self._update_battery(status.battery)
            self._update_altitude(status.height)
            self._update_speed(status.speed)
            self._update_temperature(status.temperature)
            self._update_flight_time(status.flight_time)
            self._update_status_indicators(status)
            
        except Exception as e:
            logger.error(f"Telemetry update error: {e}")
            self._update_disconnected()
    
    def _update_battery(self, battery: int):
        """Update battery display"""
        if battery is not None:
            self.battery_label.configure(text=f"{battery}%")
            self.battery_bar.set(battery / 100)
            
            # Update color based on battery level
            if battery >= 50:
                color = COLORS['battery_high']
                status = "Good"
            elif battery >= 20:
                color = COLORS['battery_medium']
                status = "Low"
            else:
                color = COLORS['battery_low']
                status = "Critical"
            
            self.battery_bar.configure(progress_color=color)
            self.battery_status.configure(text=status)
        else:
            self.battery_label.configure(text="---%")
            self.battery_bar.set(0)
            self.battery_bar.configure(progress_color=COLORS['text_disabled'])
            self.battery_status.configure(text="Not Connected")
    
    def _update_altitude(self, height: int):
        """Update altitude display"""
        if height is not None:
            self.altitude_label.configure(text=f"{height} cm")
            feet = height * 0.0328084
            self.altitude_feet.configure(text=f"({feet:.1f} ft)")
        else:
            self.altitude_label.configure(text="--- cm")
            self.altitude_feet.configure(text="(--- ft)")
    
    def _update_speed(self, speed: int):
        """Update speed display"""
        if speed is not None:
            self.speed_label.configure(text=f"{speed} cm/s")
            mph = speed * 0.0223694
            self.speed_mph.configure(text=f"({mph:.1f} mph)")
        else:
            self.speed_label.configure(text="--- cm/s")
            self.speed_mph.configure(text="(--- mph)")
    
    def _update_temperature(self, temp: float):
        """Update temperature display"""
        if temp is not None:
            self.temp_label.configure(text=f"{temp:.1f}°C")
            fahrenheit = (temp * 9/5) + 32
            self.temp_fahrenheit.configure(text=f"({fahrenheit:.1f}°F)")
        else:
            self.temp_label.configure(text="---°C")
            self.temp_fahrenheit.configure(text="(---°F)")
    
    def _update_flight_time(self, flight_time: int):
        """Update flight time display"""
        if flight_time is not None:
            minutes = flight_time // 60
            seconds = flight_time % 60
            self.flight_time_label.configure(text=f"{minutes:02d}:{seconds:02d}")
        else:
            self.flight_time_label.configure(text="--:--")
    
    def _update_status_indicators(self, status: DroneStatus):
        """Update status indicator LEDs"""
        # Flying indicator
        flying_color = COLORS['success'] if status.is_flying else COLORS['text_disabled']
        self.flying_indicator.configure(fg_color=flying_color)
        
        # Streaming indicator
        streaming_color = COLORS['success'] if status.is_streaming else COLORS['text_disabled']
        self.streaming_indicator.configure(fg_color=streaming_color)
        
        # Mission pad indicator (placeholder - not in current status)
        # Would need to add mission pad detection to DroneStatus
    
    def _update_disconnected(self):
        """Update displays for disconnected state"""
        self.battery_label.configure(text="---%")
        self.battery_bar.set(0)
        self.battery_bar.configure(progress_color=COLORS['text_disabled'])
        self.battery_status.configure(text="Not Connected")
        
        self.altitude_label.configure(text="--- cm")
        self.altitude_feet.configure(text="(--- ft)")
        
        self.speed_label.configure(text="--- cm/s")
        self.speed_mph.configure(text="(--- mph)")
        
        self.temp_label.configure(text="---°C")
        self.temp_fahrenheit.configure(text="(---°F)")
        
        self.flight_time_label.configure(text="--:--")
        
        # All indicators off
        self.flying_indicator.configure(fg_color=COLORS['text_disabled'])
        self.streaming_indicator.configure(fg_color=COLORS['text_disabled'])
        self.mission_pad_indicator.configure(fg_color=COLORS['text_disabled'])
    
    # Methods for GUI Controller integration
    
    def get_all_readings(self) -> dict:
        """Get all telemetry readings for external access"""
        readings = {}
        
        # Get battery reading
        battery_text = self.battery_label.cget('text')
        if battery_text != "---%":
            try:
                # Handle both int and float strings (like "100.0%")
                battery_str = battery_text.rstrip('%')
                readings['battery'] = int(float(battery_str))
            except (ValueError, TypeError):
                readings['battery'] = None
        else:
            readings['battery'] = None
        
        # Get altitude reading
        altitude_text = self.altitude_label.cget('text')
        if altitude_text != "--- cm":
            try:
                # Handle both int and float strings
                height_str = altitude_text.split()[0]
                readings['height'] = int(float(height_str))
            except (ValueError, TypeError):
                readings['height'] = None
        else:
            readings['height'] = None
        
        # Get speed reading
        speed_text = self.speed_label.cget('text')
        if speed_text != "--- cm/s":
            try:
                # Handle both int and float strings
                speed_str = speed_text.split()[0]
                readings['speed'] = int(float(speed_str))
            except (ValueError, TypeError):
                readings['speed'] = None
        else:
            readings['speed'] = None
        
        # Get temperature reading
        temp_text = self.temp_label.cget('text')
        if temp_text != "---°C":
            readings['temperature'] = float(temp_text.rstrip('°C'))
        else:
            readings['temperature'] = None
        
        # Get flight time reading
        flight_time_text = self.flight_time_label.cget('text')
        if flight_time_text != "--:--":
            minutes, seconds = map(int, flight_time_text.split(':'))
            readings['flight_time'] = minutes * 60 + seconds
        else:
            readings['flight_time'] = None
        
        # Get status indicators
        readings['is_flying'] = self.flying_indicator.cget('fg_color') == COLORS['success']
        readings['is_streaming'] = self.streaming_indicator.cget('fg_color') == COLORS['success']
        readings['mission_pads_detected'] = self.mission_pad_indicator.cget('fg_color') == COLORS['success']
        
        return readings