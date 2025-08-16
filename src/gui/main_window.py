"""Main Application Window"""

import tkinter as tk
import customtkinter as ctk
import subprocess
import sys
import os
from typing import Optional
import threading
import signal
import logging

from .styles import COLORS, FONTS, PADDING
from .control_panel import ControlPanel
from .camera_view import CameraView
from .telemetry_panel import TelemetryPanel
from ..tello_api import TelloAPI
from ..websocket_bridge import GUIWebSocketHandler

logger = logging.getLogger(__name__)

# Configure CustomTkinter
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# Enable debug logging for troubleshooting
logging.getLogger('src.tello_api').setLevel(logging.DEBUG)


class TelloControlPanel:
    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("Tello Drone Control Panel")
        self.root.geometry("1400x900")
        self.root.configure(fg_color=COLORS['bg_primary'])
        
        # Initialize components
        self.api = TelloAPI()
        self.websocket_handler = GUIWebSocketHandler(self)
        self.update_thread: Optional[threading.Thread] = None
        self.running = False
        
        # Setup UI
        self._setup_ui()
        
        # Setup event handlers
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        signal.signal(signal.SIGINT, lambda s, f: self.on_closing())
        
        # Start WebSocket server for MCP communication
        self._start_websocket_server()
        
        # Start telemetry updates
        self._start_telemetry_updates()
    
    def _setup_ui(self):
        """Setup the main UI layout"""
        # Create main container
        self.main_container = ctk.CTkFrame(self.root, fg_color=COLORS['bg_primary'])
        self.main_container.pack(fill="both", expand=True, padx=PADDING['medium'], pady=PADDING['medium'])
        
        # Title bar
        self._create_title_bar()
        
        # Create main content area with 3 columns
        self.content_frame = ctk.CTkFrame(self.main_container, fg_color=COLORS['bg_primary'])
        self.content_frame.pack(fill="both", expand=True, pady=(PADDING['medium'], 0))
        
        # Configure grid weights
        self.content_frame.grid_columnconfigure(0, weight=1)  # Control panel
        self.content_frame.grid_columnconfigure(1, weight=2)  # Camera view
        self.content_frame.grid_columnconfigure(2, weight=1)  # Telemetry panel
        self.content_frame.grid_rowconfigure(0, weight=1)
        
        # Create main panels
        self.control_panel = ControlPanel(self.content_frame, self.api)
        self.control_panel.frame.grid(row=0, column=0, sticky="nsew", padx=(0, PADDING['small']))
        
        self.camera_view = CameraView(self.content_frame, self.api)
        self.camera_view.frame.grid(row=0, column=1, sticky="nsew", padx=PADDING['small'])
        
        self.telemetry_panel = TelemetryPanel(self.content_frame, self.api)
        self.telemetry_panel.frame.grid(row=0, column=2, sticky="nsew", padx=(PADDING['small'], 0))
    
    def _create_title_bar(self):
        """Create the title bar with status indicators"""
        title_frame = ctk.CTkFrame(self.main_container, fg_color=COLORS['bg_secondary'], height=60)
        title_frame.pack(fill="x", pady=(0, PADDING['medium']))
        title_frame.pack_propagate(False)
        
        # Title
        title = ctk.CTkLabel(
            title_frame,
            text="Tello Drone Control Panel",
            font=FONTS['title'],
            text_color=COLORS['text_primary']
        )
        title.pack(side="left", padx=PADDING['large'])
        
        # Status indicators container
        status_frame = ctk.CTkFrame(title_frame, fg_color=COLORS['bg_secondary'])
        status_frame.pack(side="right", padx=PADDING['large'])
        
        # WebSocket Server status
        self.mcp_status = ctk.CTkLabel(
            status_frame,
            text="WebSocket: Starting...",
            font=FONTS['small'],
            text_color=COLORS['text_secondary']
        )
        self.mcp_status.pack(side="left", padx=PADDING['medium'])
        
        # Connection status LED
        self.connection_led = ctk.CTkFrame(
            status_frame,
            width=20,
            height=20,
            corner_radius=10,
            fg_color=COLORS['danger']
        )
        self.connection_led.pack(side="left")
    
    def _start_websocket_server(self):
        """Start the WebSocket server for MCP communication"""
        try:
            logger.info("Initializing WebSocket server...")
            # Start WebSocket server in a separate thread
            self.websocket_thread = threading.Thread(
                target=self._run_websocket_server,
                daemon=True,
                name="WebSocketServerThread"
            )
            self.websocket_thread.start()
            
            # Update status after a short delay
            self.root.after(2000, self._update_websocket_status)
            
        except Exception as e:
            logger.error(f"Failed to start WebSocket server: {e}")
            import traceback
            traceback.print_exc()
            self.mcp_status.configure(text="WebSocket: Failed")
            
    def _run_websocket_server(self):
        """Run the WebSocket server in a separate thread"""
        try:
            import asyncio
            import websockets
            
            # Create a new event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            logger.info("Starting WebSocket server in thread...")
            
            # Start the actual WebSocket handler
            async def start_server():
                logger.info("Starting WebSocket handler...")
                try:
                    # Start the WebSocket server with the GUI handler
                    await self.websocket_handler.start()
                    logger.info("WebSocket handler started successfully")
                    
                    # Update GUI status to show it's running
                    self.root.after(0, lambda: self.mcp_status.configure(
                        text="WebSocket: Running (port 8765)",
                        text_color=COLORS['success']
                    ))
                    
                    # Keep the server running
                    await asyncio.Future()  # Run forever
                    
                except Exception as e:
                    logger.error(f"Failed to start WebSocket handler: {e}")
                    import traceback
                    traceback.print_exc()
                    # Update status to show failure
                    self.root.after(0, lambda: self.mcp_status.configure(
                        text="WebSocket: Failed to start",
                        text_color=COLORS['danger']
                    ))
                    raise
            
            # Run the server
            loop.run_until_complete(start_server())
            
        except Exception as e:
            logger.error(f"WebSocket server error: {e}")
            import traceback
            traceback.print_exc()
            # Update status to show failure
            self.root.after(0, lambda: self.mcp_status.configure(
                text="WebSocket: Failed to start",
                text_color=COLORS['danger']
            ))
    
    def _update_websocket_status(self):
        """Update WebSocket server status"""
        if hasattr(self, 'websocket_thread') and self.websocket_thread.is_alive():
            # Check if the server is actually listening
            if hasattr(self.websocket_handler, 'bridge') and hasattr(self.websocket_handler.bridge, 'server'):
                self.mcp_status.configure(
                    text="WebSocket: Running (port 8765)",
                    text_color=COLORS['success']
                )
            else:
                # Thread is alive but server might still be starting
                self.mcp_status.configure(
                    text="WebSocket: Starting...",
                    text_color=COLORS['warning']
                )
                # Check again in a second
                self.root.after(1000, self._update_websocket_status)
        else:
            self.mcp_status.configure(
                text="WebSocket: Not Running",
                text_color=COLORS['danger']
            )
    
    def _start_telemetry_updates(self):
        """Start the telemetry update thread"""
        self.running = True
        self.update_thread = threading.Thread(target=self._telemetry_loop, daemon=True)
        self.update_thread.start()
    
    def _telemetry_loop(self):
        """Background thread for telemetry updates"""
        while self.running:
            try:
                # Update connection status
                if self.api.is_connected:
                    self.root.after(0, lambda: self.connection_led.configure(fg_color=COLORS['success']))
                else:
                    self.root.after(0, lambda: self.connection_led.configure(fg_color=COLORS['danger']))
                
                # Update telemetry panel
                self.root.after(0, self.telemetry_panel.update_telemetry)
                
                # Update camera view if streaming
                if self.api.frame_reader:
                    self.root.after(0, self.camera_view.update_frame)
                
                # Sleep for 100ms (10Hz update rate)
                threading.Event().wait(0.1)
                
            except Exception as e:
                logger.error(f"Telemetry update error: {e}")
    
    def on_closing(self):
        """Handle window closing"""
        self.running = False
        
        # Stop WebSocket server
        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self.websocket_handler.stop())
            loop.close()
        except Exception as e:
            logger.error(f"Error stopping WebSocket server: {e}")
        
        # Stop camera view
        self.camera_view.stop()
        
        # Disconnect drone
        if self.api.drone:
            self.api.disconnect()
        
        # Close window
        self.root.destroy()
    
    def run(self):
        """Start the GUI application"""
        self.root.mainloop()


def main():
    """Main entry point for GUI application"""
    app = TelloControlPanel()
    app.run()


if __name__ == "__main__":
    main()