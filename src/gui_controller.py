"""GUI Controller for MCP Server Integration

This module provides full control and visibility of the GUI from the MCP server.
It acts as a bridge between the MCP server and the GUI, allowing programmatic
control of all GUI elements and access to visual state.
"""

import logging
import queue
import threading
import time
from typing import Optional, Dict, Any, Callable, Tuple
import base64
import io
import numpy as np
import cv2
try:
    from PIL import ImageGrab
except ImportError:
    # Try alternative import for Linux
    import pyscreenshot as ImageGrab
from dataclasses import dataclass
from enum import Enum

from .models import Direction, FlipDirection, DroneStatus

logger = logging.getLogger(__name__)


class CommandType(Enum):
    """Types of commands that can be sent to GUI"""
    # Connection commands
    CONNECT = "connect"
    DISCONNECT = "disconnect"
    
    # Flight commands
    TAKEOFF = "takeoff"
    LAND = "land"
    EMERGENCY = "emergency"
    
    # Movement commands
    MOVE = "move"
    ROTATE = "rotate"
    FLIP = "flip"
    STOP = "stop"
    
    # Camera commands
    START_STREAM = "start_stream"
    STOP_STREAM = "stop_stream"
    TAKE_PICTURE = "take_picture"
    
    # Settings commands
    SET_SPEED = "set_speed"
    
    # Inspection commands
    GET_SCREENSHOT = "get_screenshot"
    GET_BUTTON_STATES = "get_button_states"
    GET_TELEMETRY = "get_telemetry"
    GET_CAMERA_FRAME = "get_camera_frame"
    GET_GUI_STATE = "get_gui_state"


@dataclass
class GuiCommand:
    """Command to be executed by the GUI"""
    command_type: CommandType
    parameters: Dict[str, Any]
    callback: Optional[Callable[[bool, Any], None]] = None
    timestamp: float = 0.0
    
    def __post_init__(self):
        if self.timestamp == 0.0:
            self.timestamp = time.time()


@dataclass
class GuiState:
    """Current state of the GUI"""
    connected: bool = False
    flying: bool = False
    streaming: bool = False
    battery: Optional[int] = None
    height: Optional[int] = None
    temperature: Optional[float] = None
    speed: Optional[int] = None
    button_states: Dict[str, bool] = None
    last_error: Optional[str] = None
    last_update: float = 0.0


class GUIController:
    """Controller for programmatic GUI interaction"""
    
    def __init__(self):
        self.gui_app = None  # Will be set by GUI when initialized
        self.command_queue = queue.Queue()
        self.response_queue = queue.Queue()
        self.gui_state = GuiState()
        self._lock = threading.Lock()
        self._running = False
        self._command_thread = None
        
    def set_gui_app(self, gui_app):
        """Set reference to GUI application"""
        self.gui_app = gui_app
        self._running = True
        # Start command processor thread
        self._command_thread = threading.Thread(target=self._process_commands, daemon=True)
        self._command_thread.start()
        logger.info("GUI Controller initialized with GUI app reference")
        
    def stop(self):
        """Stop the controller"""
        self._running = False
        if self._command_thread:
            self._command_thread.join(timeout=2)
            
    def _process_commands(self):
        """Process commands from queue (runs in separate thread)"""
        while self._running:
            try:
                # Get command with timeout
                command = self.command_queue.get(timeout=0.1)
                
                # Execute command in GUI thread
                if self.gui_app and self.gui_app.root:
                    self.gui_app.root.after(0, lambda cmd=command: self._execute_command(cmd))
                else:
                    # GUI not ready, requeue
                    self.command_queue.put(command)
                    time.sleep(0.1)
                    
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error processing command: {e}")
                
    def _execute_command(self, command: GuiCommand):
        """Execute command in GUI thread"""
        try:
            result = None
            success = False
            
            if command.command_type == CommandType.CONNECT:
                result = self._gui_connect()
                success = result is not None
                
            elif command.command_type == CommandType.DISCONNECT:
                success = self._gui_disconnect()
                
            elif command.command_type == CommandType.TAKEOFF:
                success = self._gui_takeoff()
                
            elif command.command_type == CommandType.LAND:
                success = self._gui_land()
                
            elif command.command_type == CommandType.EMERGENCY:
                success = self._gui_emergency()
                
            elif command.command_type == CommandType.MOVE:
                success = self._gui_move(
                    command.parameters['direction'],
                    command.parameters.get('distance', 30)
                )
                
            elif command.command_type == CommandType.ROTATE:
                success = self._gui_rotate(
                    command.parameters['degrees'],
                    command.parameters.get('clockwise', True)
                )
                
            elif command.command_type == CommandType.FLIP:
                success = self._gui_flip(command.parameters['direction'])
                
            elif command.command_type == CommandType.STOP:
                success = self._gui_stop()
                
            elif command.command_type == CommandType.START_STREAM:
                success = self._gui_start_stream()
                
            elif command.command_type == CommandType.STOP_STREAM:
                success = self._gui_stop_stream()
                
            elif command.command_type == CommandType.TAKE_PICTURE:
                success = self._gui_take_picture(command.parameters['filename'])
                
            elif command.command_type == CommandType.SET_SPEED:
                success = self._gui_set_speed(command.parameters['speed'])
                
            elif command.command_type == CommandType.GET_SCREENSHOT:
                result = self._gui_get_screenshot()
                success = result is not None
                
            elif command.command_type == CommandType.GET_BUTTON_STATES:
                result = self._gui_get_button_states()
                success = True
                
            elif command.command_type == CommandType.GET_TELEMETRY:
                result = self._gui_get_telemetry()
                success = True
                
            elif command.command_type == CommandType.GET_CAMERA_FRAME:
                result = self._gui_get_camera_frame()
                success = result is not None
                
            elif command.command_type == CommandType.GET_GUI_STATE:
                result = self._gui_get_full_state()
                success = True
                
            # Call callback if provided
            if command.callback:
                command.callback(success, result)
                
        except Exception as e:
            logger.error(f"Error executing command {command.command_type}: {e}")
            if command.callback:
                command.callback(False, str(e))
                
    # Public API methods (called by MCP server)
    
    def connect(self) -> Optional[DroneStatus]:
        """Connect to drone through GUI"""
        future = threading.Event()
        result = {'status': None}
        
        def callback(success, data):
            if success:
                result['status'] = data
            future.set()
            
        self.command_queue.put(GuiCommand(
            CommandType.CONNECT,
            {},
            callback
        ))
        
        future.wait(timeout=10)
        return result.get('status')
        
    def disconnect(self) -> bool:
        """Disconnect from drone through GUI"""
        future = threading.Event()
        result = {'success': False}
        
        def callback(success, data):
            result['success'] = success
            future.set()
            
        self.command_queue.put(GuiCommand(
            CommandType.DISCONNECT,
            {},
            callback
        ))
        
        future.wait(timeout=5)
        return result['success']
        
    def get_status(self) -> DroneStatus:
        """Get current drone status from GUI"""
        telemetry = self.get_telemetry()
        button_states = self.get_button_states()
        
        # Check actual GUI state instead of cached state
        actual_connected = False
        actual_flying = False
        actual_streaming = False
        
        if self.gui_app and self.gui_app.control_panel:
            actual_connected = self.gui_app.control_panel.is_connected
            actual_flying = self.gui_app.control_panel.is_flying
            
        if self.gui_app and self.gui_app.camera_view:
            actual_streaming = self.gui_app.camera_view.is_streaming
        
        # Update cached state
        self.gui_state.connected = actual_connected
        self.gui_state.flying = actual_flying
        self.gui_state.streaming = actual_streaming
        
        return DroneStatus(
            connected=actual_connected,
            battery=telemetry.get('battery'),
            height=telemetry.get('height'),
            temperature=telemetry.get('temperature'),
            flight_time=telemetry.get('flight_time'),
            speed=telemetry.get('speed'),
            is_flying=actual_flying,
            is_streaming=actual_streaming
        )
        
    def takeoff(self) -> bool:
        """Takeoff through GUI"""
        return self._execute_command_sync(CommandType.TAKEOFF, {})
        
    def land(self) -> bool:
        """Land through GUI"""
        return self._execute_command_sync(CommandType.LAND, {})
        
    def emergency(self) -> bool:
        """Emergency stop through GUI"""
        return self._execute_command_sync(CommandType.EMERGENCY, {})
        
    def move(self, direction: Direction, distance: int) -> bool:
        """Move drone through GUI"""
        return self._execute_command_sync(CommandType.MOVE, {
            'direction': direction,
            'distance': distance
        })
        
    def rotate(self, degrees: int, clockwise: bool = True) -> bool:
        """Rotate drone through GUI"""
        return self._execute_command_sync(CommandType.ROTATE, {
            'degrees': degrees,
            'clockwise': clockwise
        })
        
    def flip(self, direction: FlipDirection) -> bool:
        """Perform flip through GUI"""
        return self._execute_command_sync(CommandType.FLIP, {
            'direction': direction
        })
        
    def stop(self) -> bool:
        """Stop/hover through GUI"""
        return self._execute_command_sync(CommandType.STOP, {})
        
    def start_stream(self) -> bool:
        """Start video stream through GUI"""
        return self._execute_command_sync(CommandType.START_STREAM, {})
        
    def stop_stream(self) -> bool:
        """Stop video stream through GUI"""
        return self._execute_command_sync(CommandType.STOP_STREAM, {})
        
    def get_frame(self) -> Optional[np.ndarray]:
        """Get current camera frame from GUI"""
        future = threading.Event()
        result = {'frame': None}
        
        def callback(success, data):
            if success:
                result['frame'] = data
            future.set()
            
        self.command_queue.put(GuiCommand(
            CommandType.GET_CAMERA_FRAME,
            {},
            callback
        ))
        
        future.wait(timeout=2)
        return result.get('frame')
        
    def take_picture(self, filename: str) -> bool:
        """Take picture through GUI"""
        return self._execute_command_sync(CommandType.TAKE_PICTURE, {
            'filename': filename
        })
        
    def set_speed(self, speed: int) -> bool:
        """Set drone speed through GUI"""
        return self._execute_command_sync(CommandType.SET_SPEED, {
            'speed': speed
        })
        
    def get_battery(self) -> Optional[int]:
        """Get battery level from GUI"""
        telemetry = self.get_telemetry()
        return telemetry.get('battery')
        
    def get_height(self) -> Optional[int]:
        """Get height from GUI"""
        telemetry = self.get_telemetry()
        return telemetry.get('height')
        
    def get_temperature(self) -> Optional[float]:
        """Get temperature from GUI"""
        telemetry = self.get_telemetry()
        return telemetry.get('temperature')
        
    # GUI inspection methods
    
    def get_screenshot(self) -> Optional[str]:
        """Get screenshot of GUI as base64"""
        future = threading.Event()
        result = {'screenshot': None}
        
        def callback(success, data):
            if success:
                result['screenshot'] = data
            future.set()
            
        self.command_queue.put(GuiCommand(
            CommandType.GET_SCREENSHOT,
            {},
            callback
        ))
        
        future.wait(timeout=2)
        return result.get('screenshot')
        
    def get_button_states(self) -> Dict[str, bool]:
        """Get all button states from GUI"""
        future = threading.Event()
        result = {'states': {}}
        
        def callback(success, data):
            if success:
                result['states'] = data
            future.set()
            
        self.command_queue.put(GuiCommand(
            CommandType.GET_BUTTON_STATES,
            {},
            callback
        ))
        
        future.wait(timeout=2)
        return result.get('states', {})
        
    def get_telemetry(self) -> Dict[str, Any]:
        """Get all telemetry readings from GUI"""
        future = threading.Event()
        result = {'telemetry': {}}
        
        def callback(success, data):
            if success:
                result['telemetry'] = data
            future.set()
            
        self.command_queue.put(GuiCommand(
            CommandType.GET_TELEMETRY,
            {},
            callback
        ))
        
        future.wait(timeout=2)
        return result.get('telemetry', {})
        
    def get_gui_state(self) -> Dict[str, Any]:
        """Get complete GUI state"""
        future = threading.Event()
        result = {'state': {}}
        
        def callback(success, data):
            if success:
                result['state'] = data
            future.set()
            
        self.command_queue.put(GuiCommand(
            CommandType.GET_GUI_STATE,
            {},
            callback
        ))
        
        future.wait(timeout=2)
        return result.get('state', {})
        
    # Helper methods
    
    def _execute_command_sync(self, command_type: CommandType, parameters: Dict[str, Any]) -> bool:
        """Execute command synchronously and return success status"""
        future = threading.Event()
        result = {'success': False}
        
        def callback(success, data):
            result['success'] = success
            future.set()
            
        self.command_queue.put(GuiCommand(
            command_type,
            parameters,
            callback
        ))
        
        future.wait(timeout=5)
        return result['success']
        
    # GUI interaction methods (called in GUI thread)
    
    def _gui_connect(self) -> Optional[DroneStatus]:
        """Connect through GUI control panel"""
        if not self.gui_app:
            return None
            
        try:
            control_panel = self.gui_app.control_panel
            
            # Check if already connected
            if control_panel.is_connected:
                logger.info("Drone already connected through GUI")
                self.gui_state.connected = True
                return self.get_status()
            
            # Try to connect
            logger.info("Connecting to drone through GUI...")
            control_panel._on_connect()
            
            # Update state
            self.gui_state.connected = control_panel.is_connected
            
            # Return status if connected
            if self.gui_state.connected:
                logger.info("Successfully connected through GUI")
                return self.get_status()
            
            logger.warning("GUI connection attempt failed")
            return None
            
        except Exception as e:
            logger.error(f"GUI connect failed: {e}")
            return None
            
    def _gui_disconnect(self) -> bool:
        """Disconnect through GUI control panel"""
        if not self.gui_app:
            return False
            
        try:
            control_panel = self.gui_app.control_panel
            control_panel._on_disconnect()
            
            self.gui_state.connected = False
            self.gui_state.flying = False
            return True
            
        except Exception as e:
            logger.error(f"GUI disconnect failed: {e}")
            return False
            
    def _gui_takeoff(self) -> bool:
        """Takeoff through GUI"""
        if not self.gui_app or not self.gui_state.connected:
            return False
            
        try:
            control_panel = self.gui_app.control_panel
            if not control_panel.is_flying:
                control_panel._on_takeoff_land()
                self.gui_state.flying = control_panel.is_flying
                return True
            return False
            
        except Exception as e:
            logger.error(f"GUI takeoff failed: {e}")
            return False
            
    def _gui_land(self) -> bool:
        """Land through GUI"""
        if not self.gui_app or not self.gui_state.connected:
            return False
            
        try:
            control_panel = self.gui_app.control_panel
            if control_panel.is_flying:
                control_panel._on_takeoff_land()
                self.gui_state.flying = control_panel.is_flying
                return True
            return False
            
        except Exception as e:
            logger.error(f"GUI land failed: {e}")
            return False
            
    def _gui_emergency(self) -> bool:
        """Emergency stop through GUI"""
        if not self.gui_app:
            return False
            
        try:
            # Directly call emergency without confirmation dialog
            self.gui_app.control_panel.api.emergency()
            self.gui_state.flying = False
            self.gui_app.control_panel.is_flying = False
            self.gui_app.control_panel._update_button_states()
            return True
            
        except Exception as e:
            logger.error(f"GUI emergency failed: {e}")
            return False
            
    def _gui_move(self, direction: Direction, distance: int) -> bool:
        """Move through GUI"""
        if not self.gui_app or not self.gui_state.flying:
            return False
            
        try:
            # Directly call API move instead of button click
            self.gui_app.control_panel.api.move(direction, distance)
            return True
            
        except Exception as e:
            logger.error(f"GUI move failed: {e}")
            return False
            
    def _gui_rotate(self, degrees: int, clockwise: bool) -> bool:
        """Rotate through GUI"""
        if not self.gui_app or not self.gui_state.flying:
            return False
            
        try:
            self.gui_app.control_panel.api.rotate(degrees, clockwise)
            return True
            
        except Exception as e:
            logger.error(f"GUI rotate failed: {e}")
            return False
            
    def _gui_flip(self, direction: FlipDirection) -> bool:
        """Flip through GUI"""
        if not self.gui_app or not self.gui_state.flying:
            return False
            
        try:
            self.gui_app.control_panel.api.flip(direction)
            return True
            
        except Exception as e:
            logger.error(f"GUI flip failed: {e}")
            return False
            
    def _gui_stop(self) -> bool:
        """Stop/hover through GUI"""
        if not self.gui_app or not self.gui_state.flying:
            return False
            
        try:
            self.gui_app.control_panel._on_stop()
            return True
            
        except Exception as e:
            logger.error(f"GUI stop failed: {e}")
            return False
            
    def _gui_start_stream(self) -> bool:
        """Start stream through GUI"""
        if not self.gui_app or not self.gui_state.connected:
            return False
            
        try:
            # Use camera view's start method
            self.gui_app.camera_view.start_stream()
            self.gui_state.streaming = True
            return True
            
        except Exception as e:
            logger.error(f"GUI start stream failed: {e}")
            return False
            
    def _gui_stop_stream(self) -> bool:
        """Stop stream through GUI"""
        if not self.gui_app:
            return False
            
        try:
            self.gui_app.camera_view.stop_stream()
            self.gui_state.streaming = False
            return True
            
        except Exception as e:
            logger.error(f"GUI stop stream failed: {e}")
            return False
            
    def _gui_take_picture(self, filename: str) -> bool:
        """Take picture through GUI"""
        if not self.gui_app:
            return False
            
        try:
            # Get frame from camera view
            frame = self.gui_app.camera_view.get_current_frame()
            if frame is not None:
                cv2.imwrite(filename, frame)
                return True
            return False
            
        except Exception as e:
            logger.error(f"GUI take picture failed: {e}")
            return False
            
    def _gui_set_speed(self, speed: int) -> bool:
        """Set speed through GUI"""
        if not self.gui_app:
            return False
            
        try:
            control_panel = self.gui_app.control_panel
            control_panel.speed_slider.set(speed)
            control_panel._on_speed_change(speed)
            return True
            
        except Exception as e:
            logger.error(f"GUI set speed failed: {e}")
            return False
            
    def _gui_get_screenshot(self) -> Optional[str]:
        """Get screenshot of entire GUI window"""
        if not self.gui_app:
            return None
            
        try:
            # Get window geometry
            root = self.gui_app.root
            x = root.winfo_rootx()
            y = root.winfo_rooty()
            width = root.winfo_width()
            height = root.winfo_height()
            
            # Capture screenshot
            screenshot = ImageGrab.grab(bbox=(x, y, x + width, y + height))
            
            # Convert to base64
            buffer = io.BytesIO()
            screenshot.save(buffer, format='PNG')
            img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            return img_base64
            
        except Exception as e:
            logger.error(f"GUI screenshot failed: {e}")
            return None
            
    def _gui_get_button_states(self) -> Dict[str, bool]:
        """Get all button states"""
        if not self.gui_app:
            return {}
            
        try:
            control_panel = self.gui_app.control_panel
            states = {
                'connect': control_panel.connect_btn.cget('state') == 'normal',
                'disconnect': control_panel.disconnect_btn.cget('state') == 'normal',
                'takeoff': control_panel.takeoff_btn.cget('state') == 'normal',
                'emergency': True,  # Always enabled
                'stop': control_panel.stop_btn.cget('state') == 'normal',
            }
            
            # Add movement buttons
            for direction in Direction:
                btn = getattr(control_panel, f"move_{direction.value}_btn", None)
                if btn:
                    states[f'move_{direction.value}'] = btn.cget('state') == 'normal'
                    
            # Add rotation buttons
            states['rotate_cw'] = control_panel.rotate_cw_btn.cget('state') == 'normal'
            states['rotate_ccw'] = control_panel.rotate_ccw_btn.cget('state') == 'normal'
            
            # Add flip buttons
            for flip_dir in FlipDirection:
                btn = getattr(control_panel, f"flip_{flip_dir.name.lower()}_btn", None)
                if btn:
                    states[f'flip_{flip_dir.name.lower()}'] = btn.cget('state') == 'normal'
                    
            return states
            
        except Exception as e:
            logger.error(f"Get button states failed: {e}")
            return {}
            
    def _gui_get_telemetry(self) -> Dict[str, Any]:
        """Get all telemetry readings from GUI"""
        if not self.gui_app:
            return {}
            
        try:
            telemetry_panel = self.gui_app.telemetry_panel
            return telemetry_panel.get_all_readings()
            
        except Exception as e:
            logger.error(f"Get telemetry failed: {e}")
            return {}
            
    def _gui_get_camera_frame(self) -> Optional[np.ndarray]:
        """Get current camera frame"""
        if not self.gui_app:
            return None
            
        try:
            return self.gui_app.camera_view.get_current_frame()
            
        except Exception as e:
            logger.error(f"Get camera frame failed: {e}")
            return None
            
    def _gui_get_full_state(self) -> Dict[str, Any]:
        """Get complete GUI state"""
        return {
            'connected': self.gui_state.connected,
            'flying': self.gui_state.flying,
            'streaming': self.gui_state.streaming,
            'button_states': self._gui_get_button_states(),
            'telemetry': self._gui_get_telemetry(),
            'last_error': self.gui_state.last_error,
            'timestamp': time.time()
        }