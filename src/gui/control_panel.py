"""Drone Control Panel Widget"""

import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox
import logging
from typing import Optional, Callable

from .styles import COLORS, FONTS, PADDING, BUTTON_STYLES
from ..tello_api import TelloAPI
from ..models import Direction, FlipDirection

logger = logging.getLogger(__name__)


class ControlPanel:
    def __init__(self, parent, api: TelloAPI):
        self.api = api
        self.is_connected = False
        self.is_flying = False
        
        # Create main frame
        self.frame = ctk.CTkFrame(parent, fg_color=COLORS['bg_secondary'])
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup the control panel UI"""
        # Title
        title = ctk.CTkLabel(
            self.frame,
            text="Flight Controls",
            font=FONTS['heading'],
            text_color=COLORS['text_primary']
        )
        title.pack(pady=PADDING['medium'])
        
        # Connection controls
        self._create_connection_controls()
        
        # Flight controls
        self._create_flight_controls()
        
        # Movement controls
        self._create_movement_controls()
        
        # Advanced controls
        self._create_advanced_controls()
        
        # Speed control
        self._create_speed_control()
    
    def _create_connection_controls(self):
        """Create connection control buttons"""
        conn_frame = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_tertiary'])
        conn_frame.pack(fill="x", padx=PADDING['medium'], pady=PADDING['small'])
        
        # Connection label
        ctk.CTkLabel(
            conn_frame,
            text="Connection",
            font=FONTS['subheading'],
            text_color=COLORS['text_primary']
        ).pack(pady=(PADDING['small'], 0))
        
        # Button container
        btn_frame = ctk.CTkFrame(conn_frame, fg_color=COLORS['bg_tertiary'])
        btn_frame.pack(pady=PADDING['medium'])
        
        # Connect button
        self.connect_btn = ctk.CTkButton(
            btn_frame,
            text="Connect",
            command=self._on_connect,
            **BUTTON_STYLES['primary'],
            width=120
        )
        self.connect_btn.pack(side="left", padx=PADDING['small'])
        
        # Disconnect button
        self.disconnect_btn = ctk.CTkButton(
            btn_frame,
            text="Disconnect",
            command=self._on_disconnect,
            **BUTTON_STYLES['secondary'],
            width=120,
            state="disabled"
        )
        self.disconnect_btn.pack(side="left", padx=PADDING['small'])
    
    def _create_flight_controls(self):
        """Create basic flight control buttons"""
        flight_frame = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_tertiary'])
        flight_frame.pack(fill="x", padx=PADDING['medium'], pady=PADDING['small'])
        
        # Flight label
        ctk.CTkLabel(
            flight_frame,
            text="Flight Control",
            font=FONTS['subheading'],
            text_color=COLORS['text_primary']
        ).pack(pady=(PADDING['small'], 0))
        
        # Button container
        btn_frame = ctk.CTkFrame(flight_frame, fg_color=COLORS['bg_tertiary'])
        btn_frame.pack(pady=PADDING['medium'])
        
        # Takeoff/Land button
        self.takeoff_btn = ctk.CTkButton(
            btn_frame,
            text="Takeoff",
            command=self._on_takeoff_land,
            **BUTTON_STYLES['primary'],
            width=120,
            state="disabled"
        )
        self.takeoff_btn.pack(side="left", padx=PADDING['small'])
        
        # Emergency stop
        self.emergency_btn = ctk.CTkButton(
            btn_frame,
            text="EMERGENCY",
            command=self._on_emergency,
            **BUTTON_STYLES['danger'],
            width=120
        )
        self.emergency_btn.pack(side="left", padx=PADDING['small'])
    
    def _create_movement_controls(self):
        """Create directional movement controls"""
        move_frame = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_tertiary'])
        move_frame.pack(fill="x", padx=PADDING['medium'], pady=PADDING['small'])
        
        # Movement label
        ctk.CTkLabel(
            move_frame,
            text="Movement",
            font=FONTS['subheading'],
            text_color=COLORS['text_primary']
        ).pack(pady=(PADDING['small'], 0))
        
        # Control pad container
        pad_frame = ctk.CTkFrame(move_frame, fg_color=COLORS['bg_tertiary'])
        pad_frame.pack(pady=PADDING['medium'])
        
        # Create directional pad
        # Row 0 - Forward
        self._create_direction_button(pad_frame, "↑", Direction.FORWARD, 1, 1)
        
        # Row 1 - Left, Stop, Right
        self._create_direction_button(pad_frame, "←", Direction.LEFT, 2, 0)
        self.stop_btn = ctk.CTkButton(
            pad_frame,
            text="STOP",
            command=self._on_stop,
            **BUTTON_STYLES['danger'],
            state="disabled"
        )
        self.stop_btn.grid(row=2, column=1, padx=2, pady=2)
        self._create_direction_button(pad_frame, "→", Direction.RIGHT, 2, 2)
        
        # Row 2 - Back
        self._create_direction_button(pad_frame, "↓", Direction.BACK, 3, 1)
        
        # Vertical controls
        vert_frame = ctk.CTkFrame(move_frame, fg_color=COLORS['bg_tertiary'])
        vert_frame.pack(pady=PADDING['small'])
        
        # Up/Down buttons
        up_down_frame = ctk.CTkFrame(vert_frame, fg_color=COLORS['bg_tertiary'])
        up_down_frame.pack(side="left", padx=PADDING['medium'])
        
        self._create_direction_button(up_down_frame, "Up", Direction.UP, 0, 0)
        self._create_direction_button(up_down_frame, "Down", Direction.DOWN, 1, 0)
        
        # Rotation buttons
        rotate_frame = ctk.CTkFrame(vert_frame, fg_color=COLORS['bg_tertiary'])
        rotate_frame.pack(side="left", padx=PADDING['medium'])
        
        self.rotate_ccw_btn = ctk.CTkButton(
            rotate_frame,
            text="↶",
            command=lambda: self._on_rotate(False),
            **BUTTON_STYLES['control'],
            state="disabled"
        )
        self.rotate_ccw_btn.grid(row=0, column=0, padx=2, pady=2)
        
        self.rotate_cw_btn = ctk.CTkButton(
            rotate_frame,
            text="↷",
            command=lambda: self._on_rotate(True),
            **BUTTON_STYLES['control'],
            state="disabled"
        )
        self.rotate_cw_btn.grid(row=1, column=0, padx=2, pady=2)
    
    def _create_advanced_controls(self):
        """Create advanced control options"""
        adv_frame = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_tertiary'])
        adv_frame.pack(fill="x", padx=PADDING['medium'], pady=PADDING['small'])
        
        # Advanced label
        ctk.CTkLabel(
            adv_frame,
            text="Advanced",
            font=FONTS['subheading'],
            text_color=COLORS['text_primary']
        ).pack(pady=(PADDING['small'], 0))
        
        # Flip controls
        flip_frame = ctk.CTkFrame(adv_frame, fg_color=COLORS['bg_tertiary'])
        flip_frame.pack(pady=PADDING['medium'])
        
        ctk.CTkLabel(
            flip_frame,
            text="Flips:",
            font=FONTS['normal'],
            text_color=COLORS['text_secondary']
        ).pack()
        
        flip_btn_frame = ctk.CTkFrame(flip_frame, fg_color=COLORS['bg_tertiary'])
        flip_btn_frame.pack(pady=PADDING['small'])
        
        # Create flip buttons
        for i, (direction, symbol) in enumerate([
            (FlipDirection.LEFT, "←"),
            (FlipDirection.RIGHT, "→"),
            (FlipDirection.FORWARD, "↑"),
            (FlipDirection.BACK, "↓")
        ]):
            btn = ctk.CTkButton(
                flip_btn_frame,
                text=symbol,
                command=lambda d=direction: self._on_flip(d),
                width=40,
                height=40,
                corner_radius=4,
                fg_color=COLORS['accent_secondary'],
                hover_color=COLORS['accent_hover'],
                state="disabled"
            )
            btn.grid(row=0, column=i, padx=2)
            setattr(self, f"flip_{direction.name.lower()}_btn", btn)
    
    def _create_speed_control(self):
        """Create speed control slider"""
        speed_frame = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_tertiary'])
        speed_frame.pack(fill="x", padx=PADDING['medium'], pady=PADDING['small'])
        
        # Speed label
        self.speed_label = ctk.CTkLabel(
            speed_frame,
            text="Speed: 50 cm/s",
            font=FONTS['subheading'],
            text_color=COLORS['text_primary']
        )
        self.speed_label.pack(pady=(PADDING['small'], 0))
        
        # Speed slider
        self.speed_slider = ctk.CTkSlider(
            speed_frame,
            from_=10,
            to=100,
            number_of_steps=90,
            command=self._on_speed_change,
            fg_color=COLORS['bg_primary'],
            progress_color=COLORS['accent_primary'],
            button_color=COLORS['accent_secondary'],
            button_hover_color=COLORS['accent_hover'],
            state="disabled"
        )
        self.speed_slider.set(50)
        self.speed_slider.pack(padx=PADDING['medium'], pady=PADDING['medium'])
    
    def _create_direction_button(self, parent, text: str, direction: Direction, row: int, col: int):
        """Create a directional movement button"""
        btn = ctk.CTkButton(
            parent,
            text=text,
            command=lambda: self._on_move(direction),
            **BUTTON_STYLES['control'],
            state="disabled"
        )
        btn.grid(row=row, column=col, padx=2, pady=2)
        setattr(self, f"move_{direction.value}_btn", btn)
    
    # Event handlers
    def _on_connect(self):
        """Handle connect button click"""
        try:
            self.connect_btn.configure(text="Connecting...", state="disabled")
            self.frame.update()
            
            status = self.api.connect()
            self.is_connected = True
            
            # Update UI state
            self._update_button_states()
            self.connect_btn.configure(text="Connected", fg_color=COLORS['success'])
            self.disconnect_btn.configure(state="normal")
            
            messagebox.showinfo("Success", f"Connected! Battery: {status.battery}%")
            
        except Exception as e:
            self.connect_btn.configure(text="Connect", state="normal")
            messagebox.showerror("Connection Failed", str(e))
    
    def _on_disconnect(self):
        """Handle disconnect button click"""
        if self.is_flying:
            if not messagebox.askyesno("Confirm", "Drone is flying. Land before disconnecting?"):
                return
            self._on_takeoff_land()
        
        self.api.disconnect()
        self.is_connected = False
        self.is_flying = False
        
        # Update UI state
        self._update_button_states()
        self.connect_btn.configure(text="Connect", state="normal", fg_color=COLORS['accent_primary'])
        self.disconnect_btn.configure(state="disabled")
    
    def _on_takeoff_land(self):
        """Handle takeoff/land toggle"""
        try:
            if not self.is_flying:
                self.api.takeoff()
                self.is_flying = True
                self.takeoff_btn.configure(text="Land", fg_color=COLORS['warning'])
            else:
                self.api.land()
                self.is_flying = False
                self.takeoff_btn.configure(text="Takeoff", fg_color=COLORS['accent_primary'])
            
            self._update_button_states()
            
        except Exception as e:
            messagebox.showerror("Operation Failed", str(e))
    
    def _on_emergency(self):
        """Handle emergency stop"""
        if messagebox.askyesno("Emergency Stop", "Execute emergency stop? This will immediately stop all motors!"):
            self.api.emergency()
            self.is_flying = False
            self._update_button_states()
    
    def _on_move(self, direction: Direction):
        """Handle directional movement"""
        try:
            distance = 30  # Default distance in cm
            self.api.move(direction, distance)
        except Exception as e:
            messagebox.showerror("Move Failed", str(e))
    
    def _on_rotate(self, clockwise: bool):
        """Handle rotation"""
        try:
            degrees = 90  # Default rotation
            self.api.rotate(degrees, clockwise)
        except Exception as e:
            messagebox.showerror("Rotation Failed", str(e))
    
    def _on_flip(self, direction: FlipDirection):
        """Handle flip maneuver"""
        try:
            self.api.flip(direction)
        except Exception as e:
            messagebox.showerror("Flip Failed", str(e))
    
    def _on_stop(self):
        """Handle stop/hover"""
        try:
            self.api.stop()
        except Exception as e:
            messagebox.showerror("Stop Failed", str(e))
    
    def _on_speed_change(self, value: float):
        """Handle speed slider change"""
        speed = int(value)
        self.speed_label.configure(text=f"Speed: {speed} cm/s")
        
        if self.is_connected:
            try:
                self.api.set_speed(speed)
            except Exception as e:
                logger.error(f"Set speed failed: {e}")
    
    def _update_button_states(self):
        """Update button states based on connection and flight status"""
        # Movement buttons need connection and flight
        movement_state = "normal" if self.is_connected and self.is_flying else "disabled"
        
        # Update movement buttons
        for direction in Direction:
            btn = getattr(self, f"move_{direction.value}_btn", None)
            if btn:
                btn.configure(state=movement_state)
        
        # Update other flight controls
        self.stop_btn.configure(state=movement_state)
        self.rotate_cw_btn.configure(state=movement_state)
        self.rotate_ccw_btn.configure(state=movement_state)
        
        # Flip buttons
        for flip_dir in FlipDirection:
            btn = getattr(self, f"flip_{flip_dir.name.lower()}_btn", None)
            if btn:
                btn.configure(state=movement_state)
        
        # Basic controls need just connection
        connection_state = "normal" if self.is_connected else "disabled"
        self.takeoff_btn.configure(state=connection_state)
        self.speed_slider.configure(state=connection_state)