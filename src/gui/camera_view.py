"""Camera View Widget for Video Streaming"""

import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox, filedialog
import cv2
import numpy as np
from PIL import Image, ImageTk
import logging
import datetime
import os

from .styles import COLORS, FONTS, PADDING, BUTTON_STYLES
from ..tello_api import TelloAPI
from ..models import VideoResolution, VideoSettings

logger = logging.getLogger(__name__)


class CameraView:
    def __init__(self, parent, api: TelloAPI):
        self.api = api
        self.is_streaming = False
        self.is_recording = False
        self.photo_count = 0
        
        # Create main frame
        self.frame = ctk.CTkFrame(parent, fg_color=COLORS['bg_secondary'])
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup the camera view UI"""
        # Title
        title = ctk.CTkLabel(
            self.frame,
            text="Camera View",
            font=FONTS['heading'],
            text_color=COLORS['text_primary']
        )
        title.pack(pady=PADDING['medium'])
        
        # Video display
        self._create_video_display()
        
        # Camera controls
        self._create_camera_controls()
        
        # Video settings
        self._create_video_settings()
    
    def _create_video_display(self):
        """Create the video display area"""
        # Video frame container
        video_container = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_primary'])
        video_container.pack(fill="both", expand=True, padx=PADDING['medium'])
        
        # Video label (will display frames)
        self.video_label = tk.Label(
            video_container,
            bg=COLORS['bg_primary'],
            text="No Video Stream",
            font=("Segoe UI", 20),
            fg=COLORS['text_secondary']
        )
        self.video_label.pack(fill="both", expand=True, padx=2, pady=2)
        
        # Status overlay
        self.status_frame = ctk.CTkFrame(
            video_container,
            fg_color=COLORS['bg_primary'],
            bg_color=COLORS['bg_primary'],
            height=30
        )
        self.status_frame.place(relx=0, rely=0, x=10, y=10)
        
        # Recording indicator
        self.recording_indicator = ctk.CTkLabel(
            self.status_frame,
            text="● REC",
            font=FONTS['small'],
            text_color=COLORS['danger']
        )
        # Initially hidden
    
    def _create_camera_controls(self):
        """Create camera control buttons"""
        controls_frame = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_tertiary'])
        controls_frame.pack(fill="x", padx=PADDING['medium'], pady=PADDING['small'])
        
        # Controls label
        ctk.CTkLabel(
            controls_frame,
            text="Camera Controls",
            font=FONTS['subheading'],
            text_color=COLORS['text_primary']
        ).pack(pady=(PADDING['small'], 0))
        
        # Button container
        btn_frame = ctk.CTkFrame(controls_frame, fg_color=COLORS['bg_tertiary'])
        btn_frame.pack(pady=PADDING['medium'])
        
        # Stream toggle button
        self.stream_btn = ctk.CTkButton(
            btn_frame,
            text="Start Stream",
            command=self._on_stream_toggle,
            **BUTTON_STYLES['primary'],
            width=120
        )
        self.stream_btn.pack(side="left", padx=PADDING['small'])
        
        # Take photo button
        self.photo_btn = ctk.CTkButton(
            btn_frame,
            text="Take Photo",
            command=self._on_take_photo,
            **BUTTON_STYLES['secondary'],
            width=120,
            state="disabled"
        )
        self.photo_btn.pack(side="left", padx=PADDING['small'])
        
        # Record video button
        self.record_btn = ctk.CTkButton(
            btn_frame,
            text="Record Video",
            command=self._on_record_toggle,
            **BUTTON_STYLES['secondary'],
            width=120,
            state="disabled"
        )
        self.record_btn.pack(side="left", padx=PADDING['small'])
    
    def _create_video_settings(self):
        """Create video settings controls"""
        settings_frame = ctk.CTkFrame(self.frame, fg_color=COLORS['bg_tertiary'])
        settings_frame.pack(fill="x", padx=PADDING['medium'], pady=PADDING['small'])
        
        # Settings label
        ctk.CTkLabel(
            settings_frame,
            text="Video Settings",
            font=FONTS['subheading'],
            text_color=COLORS['text_primary']
        ).pack(pady=(PADDING['small'], 0))
        
        # Settings container
        settings_container = ctk.CTkFrame(settings_frame, fg_color=COLORS['bg_tertiary'])
        settings_container.pack(pady=PADDING['medium'], padx=PADDING['medium'])
        
        # Resolution selector
        res_frame = ctk.CTkFrame(settings_container, fg_color=COLORS['bg_tertiary'])
        res_frame.pack(side="left", padx=PADDING['medium'])
        
        ctk.CTkLabel(
            res_frame,
            text="Resolution:",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        ).pack()
        
        self.resolution_var = tk.StringVar(value="720p")
        self.resolution_menu = ctk.CTkOptionMenu(
            res_frame,
            values=["480p", "720p"],
            variable=self.resolution_var,
            command=self._on_resolution_change,
            fg_color=COLORS['button_bg'],
            button_color=COLORS['button_hover'],
            button_hover_color=COLORS['accent_primary'],
            state="disabled"
        )
        self.resolution_menu.pack(pady=PADDING['small'])
        
        # FPS selector
        fps_frame = ctk.CTkFrame(settings_container, fg_color=COLORS['bg_tertiary'])
        fps_frame.pack(side="left", padx=PADDING['medium'])
        
        ctk.CTkLabel(
            fps_frame,
            text="FPS:",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        ).pack()
        
        self.fps_var = tk.StringVar(value="30")
        self.fps_menu = ctk.CTkOptionMenu(
            fps_frame,
            values=["30", "60"],
            variable=self.fps_var,
            command=self._on_fps_change,
            fg_color=COLORS['button_bg'],
            button_color=COLORS['button_hover'],
            button_hover_color=COLORS['accent_primary'],
            state="disabled"
        )
        self.fps_menu.pack(pady=PADDING['small'])
    
    def update_frame(self):
        """Update the video frame display"""
        if not self.is_streaming or not self.api.frame_reader:
            return
        
        try:
            frame = self.api.get_frame()
            if frame is not None:
                # Resize frame to fit display
                height, width = frame.shape[:2]
                max_height = 600
                if height > max_height:
                    scale = max_height / height
                    width = int(width * scale)
                    height = max_height
                    frame = cv2.resize(frame, (width, height))
                
                # Convert BGR to RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Convert to PIL Image
                image = Image.fromarray(frame_rgb)
                
                # Convert to PhotoImage
                photo = ImageTk.PhotoImage(image=image)
                
                # Update label
                self.video_label.configure(image=photo, text="")
                self.video_label.image = photo  # Keep reference
                
        except Exception as e:
            logger.error(f"Frame update error: {e}")
    
    # Event handlers
    def _on_stream_toggle(self):
        """Handle stream toggle button"""
        try:
            if not self.is_streaming:
                if not self.api.is_connected:
                    messagebox.showerror("Error", "Connect to drone first")
                    return
                
                self.stream_btn.configure(text="Starting...", state="disabled")
                self.frame.update()
                
                if self.api.start_stream():
                    self.is_streaming = True
                    self.stream_btn.configure(
                        text="Stop Stream",
                        fg_color=COLORS['warning'],
                        state="normal"
                    )
                    self._update_button_states()
                else:
                    self.stream_btn.configure(text="Start Stream", state="normal")
                    messagebox.showerror("Error", "Failed to start stream")
            else:
                self.stream_btn.configure(text="Stopping...", state="disabled")
                self.frame.update()
                
                # Stop recording if active
                if self.is_recording:
                    self._on_record_toggle()
                
                if self.api.stop_stream():
                    self.is_streaming = False
                    self.stream_btn.configure(
                        text="Start Stream",
                        fg_color=COLORS['accent_primary'],
                        state="normal"
                    )
                    self.video_label.configure(image="", text="No Video Stream")
                    self._update_button_states()
                else:
                    self.stream_btn.configure(text="Stop Stream", state="normal")
                    
        except Exception as e:
            self.stream_btn.configure(state="normal")
            messagebox.showerror("Stream Error", str(e))
    
    def _on_take_photo(self):
        """Handle take photo button"""
        try:
            # Generate filename with timestamp
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"tello_photo_{timestamp}.jpg"
            
            # Ask user for save location
            filepath = filedialog.asksaveasfilename(
                defaultextension=".jpg",
                filetypes=[("JPEG files", "*.jpg"), ("All files", "*.*")],
                initialfile=filename
            )
            
            if filepath:
                if self.api.take_picture(filepath):
                    self.photo_count += 1
                    messagebox.showinfo("Success", f"Photo saved to {filepath}")
                else:
                    messagebox.showerror("Error", "Failed to take photo")
                    
        except Exception as e:
            messagebox.showerror("Photo Error", str(e))
    
    def _on_record_toggle(self):
        """Handle record video toggle"""
        try:
            if not self.is_recording:
                # Generate filename with timestamp
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"tello_video_{timestamp}.mp4"
                
                # Ask user for save location
                filepath = filedialog.asksaveasfilename(
                    defaultextension=".mp4",
                    filetypes=[("MP4 files", "*.mp4"), ("All files", "*.*")],
                    initialfile=filename
                )
                
                if filepath:
                    fps = int(self.fps_var.get())
                    if self.api.start_recording(filepath, fps):
                        self.is_recording = True
                        self.record_btn.configure(
                            text="Stop Recording",
                            fg_color=COLORS['danger']
                        )
                        # Show recording indicator
                        self.recording_indicator.pack(side="left", padx=PADDING['small'])
                    else:
                        messagebox.showerror("Error", "Failed to start recording")
            else:
                if self.api.stop_recording():
                    self.is_recording = False
                    self.record_btn.configure(
                        text="Record Video",
                        fg_color=COLORS['button_bg']
                    )
                    # Hide recording indicator
                    self.recording_indicator.pack_forget()
                    messagebox.showinfo("Success", "Recording saved")
                else:
                    messagebox.showerror("Error", "Failed to stop recording")
                    
        except Exception as e:
            messagebox.showerror("Recording Error", str(e))
    
    def _on_resolution_change(self, value: str):
        """Handle resolution change"""
        if not self.api.is_connected:
            return
        
        try:
            resolution = VideoResolution.LOW if value == "480p" else VideoResolution.HIGH
            settings = VideoSettings(resolution=resolution)
            self.api.set_video_settings(settings)
        except Exception as e:
            logger.error(f"Resolution change error: {e}")
    
    def _on_fps_change(self, value: str):
        """Handle FPS change"""
        if not self.api.is_connected:
            return
        
        try:
            fps = int(value)
            settings = VideoSettings(fps=fps)
            self.api.set_video_settings(settings)
        except Exception as e:
            logger.error(f"FPS change error: {e}")
    
    def _update_button_states(self):
        """Update button states based on streaming status"""
        stream_state = "normal" if self.is_streaming else "disabled"
        self.photo_btn.configure(state=stream_state)
        self.record_btn.configure(state=stream_state)
        self.resolution_menu.configure(state=stream_state)
        self.fps_menu.configure(state=stream_state)
    
    def stop(self):
        """Stop streaming and recording"""
        if self.is_recording:
            self.api.stop_recording()
        if self.is_streaming:
            self.api.stop_stream()
    
    # Methods for GUI Controller integration
    
    def get_current_frame(self) -> np.ndarray:
        """Get the current video frame for external access"""
        if self.is_streaming and self.api.frame_reader:
            return self.api.get_frame()
        return None
    
    def start_stream(self) -> bool:
        """Start streaming programmatically"""
        if not self.is_streaming and self.api.is_connected:
            if self.api.start_stream():
                self.is_streaming = True
                self.stream_btn.configure(
                    text="Stop Stream",
                    fg_color=COLORS['warning']
                )
                self._update_button_states()
                return True
        return False
    
    def stop_stream(self) -> bool:
        """Stop streaming programmatically"""
        if self.is_streaming:
            # Stop recording if active
            if self.is_recording:
                self.api.stop_recording()
                self.is_recording = False
                self.record_btn.configure(
                    text="Record Video",
                    fg_color=COLORS['button_bg']
                )
                self.recording_indicator.pack_forget()
            
            if self.api.stop_stream():
                self.is_streaming = False
                self.stream_btn.configure(
                    text="Start Stream",
                    fg_color=COLORS['accent_primary']
                )
                self.video_label.configure(image="", text="No Video Stream")
                self._update_button_states()
                return True
        return False
    
    def is_stream_active(self) -> bool:
        """Check if streaming is active"""
        return self.is_streaming
    
    def is_recording_active(self) -> bool:
        """Check if recording is active"""
        return self.is_recording