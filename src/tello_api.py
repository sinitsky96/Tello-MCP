import logging
import time
from typing import Optional, List, Dict, Any, Tuple
from threading import Lock
import cv2
import numpy as np
from PIL import Image
from djitellopy import Tello, TelloSwarm
from djitellopy.tello import BackgroundFrameRead

from .models import (
    DroneStatus, Direction, FlipDirection, Position, 
    RCControl, VideoSettings, VideoResolution, MissionPadSettings
)


logger = logging.getLogger(__name__)


class TelloAPI:
    def __init__(self):
        self.drone: Optional[Tello] = None
        self.swarm: Optional[TelloSwarm] = None
        self.frame_reader: Optional[BackgroundFrameRead] = None
        self._lock = Lock()
        self._is_recording = False
        self._video_writer: Optional[cv2.VideoWriter] = None
        self._is_connected = False
        self._speed_bug_logged = False  # Track if we've already logged the speed bug
    
    def _safe_int_convert(self, value) -> Optional[int]:
        """Safely convert a value to int, handling float strings"""
        if value is None:
            return None
        try:
            # Handle both int and float string cases
            return int(float(str(value)))
        except (ValueError, TypeError):
            return None
    
    def _safe_float_convert(self, value) -> Optional[float]:
        """Safely convert a value to float"""
        if value is None:
            return None
        try:
            return float(str(value))
        except (ValueError, TypeError):
            return None
    
    @property
    def is_connected(self) -> bool:
        """Check if drone is connected"""
        if not self.drone or not self._is_connected:
            return False
        
        # Test connection with a simple query
        try:
            # Suppress djitellopy logging during connection tests
            import logging
            tello_logger = logging.getLogger('djitellopy.tello')
            original_level = tello_logger.level
            tello_logger.setLevel(logging.CRITICAL)
            
            # Use our safe conversion method
            battery = self._safe_int_convert(self.drone.get_battery())
            tello_logger.setLevel(original_level)
            return battery is not None
        except:
            self._is_connected = False
            return False
        
    def connect(self) -> DroneStatus:
        """Connect to the Tello drone"""
        try:
            with self._lock:
                if self.drone is None:
                    print("Connecting to Tello drone...")
                    self.drone = Tello()
                    self.drone.LOGGER.setLevel(logging.ERROR)  # Reduce log noise
                
                # Connect to drone
                self.drone.connect()
                
                # Get drone info to verify connection
                battery = self._safe_int_convert(self.drone.get_battery())
                print(f"Connected! Battery: {battery}%")
                
                self._is_connected = True
                return self._get_status()
        except Exception as e:
            print(f"Failed to connect to drone: {e}")
            print("Make sure you're connected to the Tello WiFi network!")
            self._is_connected = False
            raise
    
    def disconnect(self) -> bool:
        """Safely disconnect from drone"""
        try:
            with self._lock:
                if self.drone:
                    if self.frame_reader:
                        self.stop_stream()
                    if self._is_recording:
                        self.stop_recording()
                    if self.drone.is_flying:
                        self.drone.land()
                    self.drone.end()
                    self.drone = None
                    self._is_connected = False
                return True
        except Exception as e:
            logger.error(f"Error during disconnect: {e}")
            return False
    
    def reboot(self) -> bool:
        """Reboot the drone"""
        self._ensure_connected()
        try:
            self.drone.reboot()
            time.sleep(5)  # Wait for reboot
            return True
        except Exception as e:
            logger.error(f"Failed to reboot: {e}")
            return False
    
    def set_wifi_credentials(self, ssid: str, password: str) -> bool:
        """Set WiFi credentials"""
        self._ensure_connected()
        try:
            self.drone.set_wifi_credentials(ssid, password)
            return True
        except Exception as e:
            logger.error(f"Failed to set WiFi: {e}")
            return False
    
    def get_status(self) -> DroneStatus:
        """Get current drone status"""
        self._ensure_connected()
        return self._get_status()
    
    # Flight Control Methods
    def takeoff(self) -> bool:
        """Takeoff the drone"""
        self._ensure_connected()
        self._check_battery()
        try:
            self.drone.takeoff()
            return True
        except Exception as e:
            logger.error(f"Takeoff failed: {e}")
            return False
    
    def land(self) -> bool:
        """Land the drone"""
        self._ensure_connected()
        try:
            self.drone.land()
            return True
        except Exception as e:
            logger.error(f"Landing failed: {e}")
            return False
    
    def emergency(self) -> bool:
        """Emergency stop all motors"""
        if self.drone:
            try:
                self.drone.emergency()
                return True
            except:
                return False
        return False
    
    def move(self, direction: Direction, distance: int) -> bool:
        """Move in specified direction"""
        self._ensure_connected()
        self._ensure_flying()
        
        if not (20 <= distance <= 500):
            raise ValueError("Distance must be between 20 and 500 cm")
        
        try:
            move_func = getattr(self.drone, f"move_{direction.value}")
            move_func(distance)
            return True
        except Exception as e:
            logger.error(f"Move failed: {e}")
            return False
    
    def rotate(self, degrees: int, clockwise: bool = True) -> bool:
        """Rotate the drone"""
        self._ensure_connected()
        self._ensure_flying()
        
        if not (1 <= abs(degrees) <= 360):
            raise ValueError("Rotation must be between 1 and 360 degrees")
        
        try:
            if clockwise:
                self.drone.rotate_clockwise(degrees)
            else:
                self.drone.rotate_counter_clockwise(degrees)
            return True
        except Exception as e:
            logger.error(f"Rotation failed: {e}")
            return False
    
    def flip(self, direction: FlipDirection) -> bool:
        """Perform a flip"""
        self._ensure_connected()
        self._ensure_flying()
        self._check_battery(60)  # Need more battery for flips
        
        try:
            flip_func = getattr(self.drone, f"flip_{direction.name.lower()}")
            flip_func()
            return True
        except Exception as e:
            logger.error(f"Flip failed: {e}")
            return False
    
    def go_xyz_speed(self, x: int, y: int, z: int, speed: int) -> bool:
        """Fly to coordinates at specified speed"""
        self._ensure_connected()
        self._ensure_flying()
        
        # Validate parameters
        for coord in [x, y, z]:
            if not (-500 <= coord <= 500):
                raise ValueError("Coordinates must be between -500 and 500")
        if not (10 <= speed <= 100):
            raise ValueError("Speed must be between 10 and 100")
        
        try:
            self.drone.go_xyz_speed(x, y, z, speed)
            return True
        except Exception as e:
            logger.error(f"Go XYZ failed: {e}")
            return False
    
    def rc_control(self, left_right: int, forward_backward: int, 
                   up_down: int, yaw: int) -> bool:
        """Send RC control commands"""
        self._ensure_connected()
        
        # Validate parameters
        for val in [left_right, forward_backward, up_down, yaw]:
            if not (-100 <= val <= 100):
                raise ValueError("RC values must be between -100 and 100")
        
        try:
            self.drone.send_rc_control(left_right, forward_backward, up_down, yaw)
            return True
        except Exception as e:
            logger.error(f"RC control failed: {e}")
            return False
    
    def stop(self) -> bool:
        """Stop and hover in place"""
        self._ensure_connected()
        try:
            self.drone.send_rc_control(0, 0, 0, 0)
            return True
        except Exception as e:
            logger.error(f"Stop failed: {e}")
            return False
    
    def set_speed(self, speed: int) -> bool:
        """Set drone speed (10-100 cm/s)"""
        self._ensure_connected()
        
        if not (10 <= speed <= 100):
            raise ValueError("Speed must be between 10 and 100 cm/s")
        
        try:
            self.drone.set_speed(speed)
            return True
        except Exception as e:
            logger.error(f"Set speed failed: {e}")
            return False
    
    # Camera and Streaming Methods
    def start_stream(self) -> bool:
        """Start video streaming"""
        self._ensure_connected()
        try:
            with self._lock:
                if not self.frame_reader:
                    self.drone.streamon()
                    self.frame_reader = self.drone.get_frame_read()
                return True
        except Exception as e:
            logger.error(f"Start stream failed: {e}")
            return False
    
    def stop_stream(self) -> bool:
        """Stop video streaming"""
        self._ensure_connected()
        try:
            with self._lock:
                if self.frame_reader:
                    self.frame_reader.stop()
                    self.frame_reader = None
                    self.drone.streamoff()
                return True
        except Exception as e:
            logger.error(f"Stop stream failed: {e}")
            return False
    
    def get_frame(self) -> Optional[np.ndarray]:
        """Get current video frame"""
        if not self.frame_reader:
            return None
        
        try:
            return self.frame_reader.frame
        except Exception as e:
            logger.error(f"Get frame failed: {e}")
            return None
    
    def take_picture(self, filename: str) -> bool:
        """Take a picture and save it"""
        frame = self.get_frame()
        if frame is None:
            if not self.start_stream():
                return False
            time.sleep(0.5)  # Wait for stream to stabilize
            frame = self.get_frame()
        
        if frame is not None:
            try:
                cv2.imwrite(filename, frame)
                return True
            except Exception as e:
                logger.error(f"Save picture failed: {e}")
                return False
        return False
    
    def start_recording(self, filename: str, fps: int = 30) -> bool:
        """Start recording video"""
        if self._is_recording:
            return False
        
        frame = self.get_frame()
        if frame is None:
            if not self.start_stream():
                return False
            time.sleep(0.5)
            frame = self.get_frame()
        
        if frame is not None:
            try:
                height, width = frame.shape[:2]
                fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                self._video_writer = cv2.VideoWriter(filename, fourcc, fps, (width, height))
                self._is_recording = True
                return True
            except Exception as e:
                logger.error(f"Start recording failed: {e}")
                return False
        return False
    
    def stop_recording(self) -> bool:
        """Stop recording video"""
        with self._lock:
            if self._is_recording and self._video_writer:
                self._video_writer.release()
                self._video_writer = None
                self._is_recording = False
                return True
        return False
    
    def set_video_settings(self, settings: VideoSettings) -> bool:
        """Configure video settings"""
        self._ensure_connected()
        try:
            if settings.bitrate:
                self.drone.set_video_bitrate(settings.bitrate)
            if settings.resolution:
                self.drone.set_video_resolution(settings.resolution.value)
            if settings.fps:
                self.drone.set_video_fps(settings.fps)
            return True
        except Exception as e:
            logger.error(f"Set video settings failed: {e}")
            return False
    
    # Telemetry Methods
    def get_battery(self) -> int:
        """Get battery percentage"""
        if not self.drone:
            return None
        try:
            battery = self.drone.get_battery()
            return self._safe_int_convert(battery)
        except Exception as e:
            logger.debug(f"Battery read failed: {e}")
            return None
    
    def get_height(self) -> int:
        """Get current height in cm"""
        if not self.drone:
            return None
        try:
            height = self.drone.get_height()
            return self._safe_int_convert(height)
        except Exception as e:
            logger.debug(f"Height read failed: {e}")
            return None
    
    def get_temperature(self) -> float:
        """Get drone temperature"""
        if not self.drone:
            return None
        try:
            temp = self.drone.get_temperature()
            return self._safe_float_convert(temp)
        except Exception as e:
            logger.debug(f"Temperature read failed: {e}")
            return None
    
    def get_flight_time(self) -> int:
        """Get flight time in seconds"""
        if not self.drone:
            return None
        try:
            flight_time = self.drone.get_flight_time()
            return self._safe_int_convert(flight_time)
        except Exception as e:
            logger.debug(f"Flight time read failed: {e}")
            return None
    
    def get_speed(self) -> int:
        """Get current speed"""
        if not self.drone:
            return None
        try:
            speed = self.drone.query_speed()
            return self._safe_int_convert(speed)
        except Exception as e:
            # This is expected to fail due to djitellopy bug with float responses
            if not self._speed_bug_logged:
                logger.info(f"Speed telemetry disabled due to djitellopy bug (float response '100.0' cannot be parsed as int)")
                self._speed_bug_logged = True
            return None
    
    # Mission Pad Methods
    def enable_mission_pads(self) -> bool:
        """Enable mission pad detection"""
        self._ensure_connected()
        try:
            self.drone.enable_mission_pads()
            return True
        except Exception as e:
            logger.error(f"Enable mission pads failed: {e}")
            return False
    
    def disable_mission_pads(self) -> bool:
        """Disable mission pad detection"""
        self._ensure_connected()
        try:
            self.drone.disable_mission_pads()
            return True
        except Exception as e:
            logger.error(f"Disable mission pads failed: {e}")
            return False
    
    def set_mission_pad_detection_direction(self, direction: int) -> bool:
        """Set mission pad detection direction (0: down, 1: forward, 2: both)"""
        self._ensure_connected()
        if direction not in [0, 1, 2]:
            raise ValueError("Direction must be 0 (down), 1 (forward), or 2 (both)")
        
        try:
            self.drone.set_mission_pad_detection_direction(direction)
            return True
        except Exception as e:
            logger.error(f"Set mission pad direction failed: {e}")
            return False
    
    # Swarm Methods
    def create_swarm(self, ips: List[str]) -> bool:
        """Create a swarm from IP addresses"""
        try:
            self.swarm = TelloSwarm.fromIps(ips)
            return True
        except Exception as e:
            logger.error(f"Create swarm failed: {e}")
            return False
    
    def swarm_connect(self) -> bool:
        """Connect all drones in swarm"""
        if not self.swarm:
            return False
        try:
            self.swarm.connect()
            return True
        except Exception as e:
            logger.error(f"Swarm connect failed: {e}")
            return False
    
    def swarm_takeoff(self) -> bool:
        """Takeoff all drones in swarm"""
        if not self.swarm:
            return False
        try:
            self.swarm.takeoff()
            return True
        except Exception as e:
            logger.error(f"Swarm takeoff failed: {e}")
            return False
    
    def swarm_land(self) -> bool:
        """Land all drones in swarm"""
        if not self.swarm:
            return False
        try:
            self.swarm.land()
            return True
        except Exception as e:
            logger.error(f"Swarm land failed: {e}")
            return False
    
    def swarm_move(self, direction: Direction, distance: int) -> bool:
        """Move all drones in swarm"""
        if not self.swarm:
            return False
        try:
            move_func = f"move_{direction.value}"
            self.swarm.parallel(lambda i, tello: getattr(tello, move_func)(distance))
            return True
        except Exception as e:
            logger.error(f"Swarm move failed: {e}")
            return False
    
    # Helper Methods
    def _ensure_connected(self):
        """Ensure drone is connected"""
        if not self.drone:
            raise RuntimeError("Drone not connected")
    
    def _ensure_flying(self):
        """Ensure drone is flying"""
        if not self.drone.is_flying:
            raise RuntimeError("Drone must be flying")
    
    def _check_battery(self, min_battery: int = 20):
        """Check battery level"""
        battery = self.get_battery()
        if battery < min_battery:
            raise RuntimeError(f"Battery too low: {battery}% (minimum: {min_battery}%)")
    
    def _get_status(self) -> DroneStatus:
        """Get current drone status"""
        if not self.drone:
            return DroneStatus(connected=False)
        
        try:
            # Get raw values and convert them safely
            # Handle each telemetry call individually to catch specific failures
            
            battery = None
            try:
                raw_battery = self.drone.get_battery()
                battery = self._safe_int_convert(raw_battery)
            except Exception as e:
                logger.debug(f"Battery read failed: {e}")
            
            height = None
            try:
                raw_height = self.drone.get_height()
                height = self._safe_int_convert(raw_height)
            except Exception as e:
                logger.debug(f"Height read failed: {e}")
            
            temperature = None
            try:
                raw_temperature = self.drone.get_temperature()
                temperature = self._safe_float_convert(raw_temperature)
            except Exception as e:
                logger.debug(f"Temperature read failed: {e}")
            
            flight_time = None
            try:
                raw_flight_time = self.drone.get_flight_time()
                flight_time = self._safe_int_convert(raw_flight_time)
            except Exception as e:
                logger.debug(f"Flight time read failed: {e}")
            
            speed = None
            try:
                raw_speed = self.drone.query_speed()
                speed = self._safe_int_convert(raw_speed)
            except Exception as e:
                # This is expected to fail due to djitellopy bug with float responses
                if not self._speed_bug_logged:
                    logger.info(f"Speed telemetry disabled due to djitellopy bug (float response '100.0' cannot be parsed as int)")
                    self._speed_bug_logged = True
            
            return DroneStatus(
                connected=True,
                battery=battery,
                height=height,
                temperature=temperature,
                flight_time=flight_time,
                speed=speed,
                is_flying=self.drone.is_flying,
                is_streaming=self.frame_reader is not None
            )
        except Exception as e:
            logger.debug(f"Failed to get drone status: {e}")
            import traceback
            logger.debug(f"Traceback: {traceback.format_exc()}")
            # If we can't get basic telemetry, we're not really connected
            self._is_connected = False
            return DroneStatus(connected=False)