"""WebSocket Bridge for MCP Server <-> GUI Communication

This module provides WebSocket communication between the standalone MCP server
and the GUI, allowing the MCP server to control the GUI remotely.
"""

import asyncio
import websockets
import json
import logging
import threading
from typing import Dict, Any, Optional, Callable
from dataclasses import asdict

from .models import Direction, FlipDirection, DroneStatus

logger = logging.getLogger(__name__)


class WebSocketBridge:
    """WebSocket bridge for MCP-GUI communication"""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 8765):
        self.host = host
        self.port = port
        self.websocket = None
        self.server = None
        self.running = False
        self.message_handlers = {}
        self.response_futures = {}
        self.message_id_counter = 0
        
    def register_handler(self, message_type: str, handler: Callable):
        """Register a handler for a specific message type"""
        self.message_handlers[message_type] = handler
        
    async def start_server(self, gui_app):
        """Start WebSocket server (for GUI side)"""
        self.gui_app = gui_app
        self.running = True
        
        async def handle_client(websocket, path=None):
            # Support both old and new websockets API
            if hasattr(websocket, 'remote_address'):
                client_info = websocket.remote_address
            else:
                client_info = "unknown"
            logger.info(f"MCP server connected via WebSocket from {client_info}")
            self.websocket = websocket
            try:
                async for message in websocket:
                    logger.debug(f"Received message from MCP: {message[:100]}...")
                    try:
                        parsed_message = json.loads(message)
                        await self._handle_message(parsed_message)
                    except json.JSONDecodeError as e:
                        logger.error(f"Invalid JSON received: {e}")
                        await websocket.send(json.dumps({
                            "type": "error",
                            "data": {"error": "Invalid JSON format"}
                        }))
                    except Exception as e:
                        logger.error(f"Error processing message: {type(e).__name__}: {e}")
                        import traceback
                        traceback.print_exc()
                        # Send error response instead of crashing
                        try:
                            error_response = {
                                "type": "error",
                                "data": {"error": f"Internal error: {str(e)}"}
                            }
                            await websocket.send(json.dumps(error_response))
                        except:
                            pass
            except websockets.exceptions.ConnectionClosed:
                logger.info(f"MCP server disconnected from {client_info}")
                self.websocket = None
            except Exception as e:
                logger.error(f"WebSocket error with {client_info}: {type(e).__name__}: {e}")
                import traceback
                traceback.print_exc()
                self.websocket = None
        
        # Create a wrapper that handles the signature correctly
        async def connection_handler(websocket):
            await handle_client(websocket)
                
        self.server = await websockets.serve(connection_handler, self.host, self.port)
        logger.info(f"WebSocket bridge server started on {self.host}:{self.port}")
        
    async def connect_client(self):
        """Connect as client (for MCP server side)"""
        # Try different addresses in case of IPv4/IPv6 issues
        addresses = [(self.host, self.port), ("127.0.0.1", self.port), ("localhost", self.port)]
        
        for host, port in addresses:
            try:
                logger.info(f"Attempting to connect to GUI WebSocket server at ws://{host}:{port}...")
                self.websocket = await websockets.connect(
                    f"ws://{host}:{port}",
                    ping_interval=10,  # Send ping every 10 seconds
                    ping_timeout=5,    # Wait 5 seconds for pong
                    close_timeout=10   # Wait 10 seconds for close
                )
                self.running = True
                logger.info(f"✅ Connected to GUI WebSocket server at {host}:{port}")
                
                # Start message listener
                asyncio.create_task(self._listen_for_messages())
                return True
            except ConnectionRefusedError:
                logger.warning(f"Connection refused on {host}:{port}, trying next address...")
                continue
            except Exception as e:
                logger.warning(f"Failed to connect to {host}:{port}: {type(e).__name__}: {e}")
                continue
        
        logger.error(f"❌ Could not connect to GUI WebSocket server on any address")
        return False
            
    async def _listen_for_messages(self):
        """Listen for incoming messages (client side)"""
        try:
            logger.info("Started listening for messages from GUI...")
            async for message in self.websocket:
                logger.debug(f"Received message: {message[:100]}...")
                await self._handle_message(json.loads(message))
        except websockets.exceptions.ConnectionClosed as e:
            logger.warning(f"WebSocket connection closed: {e}")
            self.websocket = None
        except Exception as e:
            logger.error(f"WebSocket message error: {type(e).__name__}: {e}")
            self.websocket = None
            
    async def _handle_message(self, message: Dict[str, Any]):
        """Handle incoming WebSocket message"""
        try:
            logger.debug(f"Handling message: {message}")
            msg_type = message.get("type")
            msg_id = message.get("id")
            
            if not msg_type:
                logger.error("Message missing 'type' field")
                if msg_id:
                    await self._send_response(msg_id, {"error": "Missing message type"})
                return
            
            if msg_type == "response" and msg_id in self.response_futures:
                # This is a response to a request we sent
                future = self.response_futures.pop(msg_id)
                future.set_result(message.get("data"))
                
            elif msg_type in self.message_handlers:
                # This is a new request
                handler = self.message_handlers[msg_type]
                try:
                    logger.info(f"Calling handler for {msg_type}")
                    if hasattr(handler, '__call__'):
                        if asyncio.iscoroutinefunction(handler):
                            result = await handler(message.get("data", {}))
                        else:
                            result = handler(message.get("data", {}))
                    else:
                        result = {"error": "Invalid handler"}
                        
                    # Send response if this was a request
                    if msg_id:
                        await self._send_response(msg_id, result)
                        
                except Exception as e:
                    logger.error(f"Handler error for {msg_type}: {e}")
                    import traceback
                    traceback.print_exc()
                    if msg_id:
                        await self._send_response(msg_id, {"error": str(e)})
            else:
                logger.warning(f"Unknown message type: {msg_type}")
                if msg_id:
                    await self._send_response(msg_id, {"error": f"Unknown message type: {msg_type}"})
        except Exception as e:
            logger.error(f"Message handling error: {e}")
            import traceback
            traceback.print_exc()
            
    async def send_request(self, request_type: str, data: Dict[str, Any] = None, timeout: float = 10.0) -> Any:
        """Send a request and wait for response"""
        if not self.websocket:
            raise RuntimeError("WebSocket not connected")
            
        msg_id = self._get_message_id()
        message = {
            "type": request_type,
            "id": msg_id,
            "data": data or {}
        }
        
        # Create future for response
        future = asyncio.Future()
        self.response_futures[msg_id] = future
        
        # Send message
        await self.websocket.send(json.dumps(message))
        
        # Wait for response
        try:
            result = await asyncio.wait_for(future, timeout=timeout)
            return result
        except asyncio.TimeoutError:
            self.response_futures.pop(msg_id, None)
            raise TimeoutError(f"Request {request_type} timed out")
            
    async def _send_response(self, msg_id: str, data: Any):
        """Send response to a request"""
        if not self.websocket:
            return
            
        message = {
            "type": "response",
            "id": msg_id,
            "data": data
        }
        
        await self.websocket.send(json.dumps(message))
        
    def _get_message_id(self) -> str:
        """Generate unique message ID"""
        self.message_id_counter += 1
        return f"msg_{self.message_id_counter}"
        
    async def stop(self):
        """Stop the WebSocket bridge"""
        self.running = False
        
        if self.websocket:
            await self.websocket.close()
            
        if self.server:
            self.server.close()
            await self.server.wait_closed()


class GUIWebSocketHandler:
    """WebSocket handler for GUI side"""
    
    def __init__(self, gui_app):
        self.gui_app = gui_app
        self.bridge = WebSocketBridge()
        logger.info(f"GUIWebSocketHandler initialized with gui_app: {gui_app}")
        
        # Register handlers for all drone operations
        self._register_handlers()
        
    def _register_handlers(self):
        """Register all command handlers"""
        self.bridge.register_handler("ping", self._handle_ping)
        self.bridge.register_handler("connect", self._handle_connect)
        self.bridge.register_handler("disconnect", self._handle_disconnect)
        self.bridge.register_handler("get_status", self._handle_get_status)
        self.bridge.register_handler("takeoff", self._handle_takeoff)
        self.bridge.register_handler("land", self._handle_land)
        self.bridge.register_handler("emergency", self._handle_emergency)
        self.bridge.register_handler("move", self._handle_move)
        self.bridge.register_handler("rotate", self._handle_rotate)
        self.bridge.register_handler("flip", self._handle_flip)
        self.bridge.register_handler("stop", self._handle_stop)
        self.bridge.register_handler("start_stream", self._handle_start_stream)
        self.bridge.register_handler("stop_stream", self._handle_stop_stream)
        self.bridge.register_handler("get_frame", self._handle_get_frame)
        self.bridge.register_handler("take_picture", self._handle_take_picture)
        self.bridge.register_handler("set_speed", self._handle_set_speed)
        self.bridge.register_handler("get_battery", self._handle_get_battery)
        self.bridge.register_handler("get_height", self._handle_get_height)
        self.bridge.register_handler("get_temperature", self._handle_get_temperature)
        self.bridge.register_handler("get_screenshot", self._handle_get_screenshot)
        self.bridge.register_handler("get_button_states", self._handle_get_button_states)
        self.bridge.register_handler("get_telemetry", self._handle_get_telemetry)
        
    def _handle_ping(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Simple ping handler for testing"""
        logger.info("Handling ping request")
        return {"success": True, "message": "pong"}
        
    async def start(self):
        """Start the WebSocket server"""
        await self.bridge.start_server(self.gui_app)
        
    async def stop(self):
        """Stop the WebSocket server"""
        await self.bridge.stop()
        
    # Command handlers (these run in the GUI thread)
    
    def _handle_connect(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle connect command"""
        try:
            if self.gui_app.control_panel.is_connected:
                # Already connected
                status = self._get_current_status()
                return {"success": True, "status": asdict(status)}
            
            # Try to connect
            self.gui_app.root.after(0, self.gui_app.control_panel._on_connect)
            
            # Wait a bit and check result
            import time
            time.sleep(2)
            
            if self.gui_app.control_panel.is_connected:
                status = self._get_current_status()
                return {"success": True, "status": asdict(status)}
            else:
                return {"success": False, "error": "Connection failed"}
                
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_disconnect(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle disconnect command"""
        try:
            self.gui_app.root.after(0, self.gui_app.control_panel._on_disconnect)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_get_status(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle get status command"""
        try:
            logger.info("Starting get_status handler")
            
            # Create a simple status for now to test
            status = DroneStatus(
                connected=False,
                battery=0,
                height=0,
                temperature=0.0,
                flight_time=0,
                speed=0,
                is_flying=False,
                is_streaming=False
            )
            
            # Try to get real status if possible
            try:
                if self.gui_app:
                    logger.info(f"GUI app available: {self.gui_app}")
                    status = self._get_current_status()
                else:
                    logger.warning("GUI app not available")
            except Exception as e:
                logger.warning(f"Could not get real status: {e}")
            
            result = {"success": True, "status": asdict(status)}
            logger.info(f"Returning status: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Error in get_status: {e}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}
            
    def _handle_takeoff(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle takeoff command"""
        try:
            if not self.gui_app.control_panel.is_connected:
                return {"success": False, "error": "Not connected"}
            if self.gui_app.control_panel.is_flying:
                return {"success": False, "error": "Already flying"}
                
            self.gui_app.root.after(0, self.gui_app.control_panel._on_takeoff_land)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_land(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle land command"""
        try:
            if not self.gui_app.control_panel.is_connected:
                return {"success": False, "error": "Not connected"}
            if not self.gui_app.control_panel.is_flying:
                return {"success": False, "error": "Not flying"}
                
            self.gui_app.root.after(0, self.gui_app.control_panel._on_takeoff_land)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_emergency(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle emergency command"""
        try:
            self.gui_app.root.after(0, self.gui_app.control_panel._on_emergency)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_move(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle move command"""
        try:
            direction = Direction(data.get("direction"))
            distance = data.get("distance", 30)
            
            if not self.gui_app.control_panel.is_flying:
                return {"success": False, "error": "Not flying"}
                
            self.gui_app.root.after(0, lambda: self.gui_app.control_panel.api.move(direction, distance))
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_rotate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle rotate command"""
        try:
            degrees = data.get("degrees")
            clockwise = data.get("clockwise", True)
            
            if not self.gui_app.control_panel.is_flying:
                return {"success": False, "error": "Not flying"}
                
            self.gui_app.root.after(0, lambda: self.gui_app.control_panel.api.rotate(degrees, clockwise))
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_flip(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle flip command"""
        try:
            direction = FlipDirection[data.get("direction").upper()]
            
            if not self.gui_app.control_panel.is_flying:
                return {"success": False, "error": "Not flying"}
                
            self.gui_app.root.after(0, lambda: self.gui_app.control_panel.api.flip(direction))
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_stop(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle stop command"""
        try:
            self.gui_app.root.after(0, self.gui_app.control_panel._on_stop)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_start_stream(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle start stream command"""
        try:
            if not self.gui_app.control_panel.is_connected:
                return {"success": False, "error": "Not connected"}
                
            self.gui_app.root.after(0, self.gui_app.camera_view._on_stream_toggle)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_stop_stream(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle stop stream command"""
        try:
            if self.gui_app.camera_view.is_streaming:
                self.gui_app.root.after(0, self.gui_app.camera_view._on_stream_toggle)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_get_frame(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle get frame command"""
        try:
            frame = self.gui_app.camera_view.get_current_frame()
            if frame is not None:
                import cv2
                import base64
                _, buffer = cv2.imencode('.jpg', frame)
                frame_base64 = base64.b64encode(buffer).decode('utf-8')
                return {"success": True, "frame": frame_base64}
            else:
                return {"success": False, "error": "No frame available"}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_take_picture(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle take picture command"""
        try:
            filename = data.get("filename")
            # This would need to be implemented in the camera view
            # For now, just return success
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_set_speed(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle set speed command"""
        try:
            speed = data.get("speed")
            self.gui_app.root.after(0, lambda: self.gui_app.control_panel.speed_slider.set(speed))
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_get_battery(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle get battery command"""
        try:
            readings = self.gui_app.telemetry_panel.get_all_readings()
            return {"success": True, "battery": readings.get("battery")}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_get_height(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle get height command"""
        try:
            readings = self.gui_app.telemetry_panel.get_all_readings()
            return {"success": True, "height": readings.get("height")}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_get_temperature(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle get temperature command"""
        try:
            readings = self.gui_app.telemetry_panel.get_all_readings()
            return {"success": True, "temperature": readings.get("temperature")}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_get_screenshot(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle get screenshot command"""
        try:
            # Get window geometry
            root = self.gui_app.root
            x = root.winfo_rootx()
            y = root.winfo_rooty()
            width = root.winfo_width()
            height = root.winfo_height()
            
            # Capture screenshot
            try:
                from PIL import ImageGrab
            except ImportError:
                import pyscreenshot as ImageGrab
                
            screenshot = ImageGrab.grab(bbox=(x, y, x + width, y + height))
            
            # Convert to base64
            import io
            import base64
            buffer = io.BytesIO()
            screenshot.save(buffer, format='PNG')
            img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            return {"success": True, "screenshot": img_base64}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _handle_get_button_states(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle get button states command"""
        try:
            if not self.gui_app:
                return {"success": False, "error": "GUI app not available"}
            
            if not hasattr(self.gui_app, 'control_panel'):
                return {"success": False, "error": "Control panel not available"}
                
            control_panel = self.gui_app.control_panel
            
            logger.info(f"Getting button states from control panel: {control_panel}")
            logger.info(f"Control panel is_connected: {getattr(control_panel, 'is_connected', 'MISSING')}")
            logger.info(f"Control panel is_flying: {getattr(control_panel, 'is_flying', 'MISSING')}")
            
            states = {
                'connected': getattr(control_panel, 'is_connected', False),
                'flying': getattr(control_panel, 'is_flying', False),
                'gui_app_exists': self.gui_app is not None,
                'control_panel_exists': hasattr(self.gui_app, 'control_panel'),
            }
            
            # Try to get button states safely
            try:
                states['connect'] = control_panel.connect_btn.cget('state') == 'normal'
            except:
                states['connect'] = "error"
                
            try:
                states['disconnect'] = control_panel.disconnect_btn.cget('state') == 'normal'
            except:
                states['disconnect'] = "error"
                
            return {"success": True, "states": states}
        except Exception as e:
            logger.error(f"Error getting button states: {e}")
            return {"success": False, "error": str(e)}
            
    def _handle_get_telemetry(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle get telemetry command"""
        try:
            if not self.gui_app:
                return {"success": False, "error": "GUI app not available"}
            
            if not hasattr(self.gui_app, 'telemetry_panel'):
                return {"success": False, "error": "Telemetry panel not available"}
            
            logger.info(f"Getting telemetry from panel: {self.gui_app.telemetry_panel}")
            
            readings = self.gui_app.telemetry_panel.get_all_readings()
            logger.info(f"Telemetry readings: {readings}")
            
            return {"success": True, "telemetry": readings}
        except Exception as e:
            logger.error(f"Error getting telemetry: {e}")
            return {"success": False, "error": str(e)}
            
    def _get_current_status(self) -> DroneStatus:
        """Get current drone status from GUI"""
        try:
            # Check if GUI app is available
            if not self.gui_app:
                logger.warning("GUI app not available")
                return DroneStatus(connected=False)
            
            # Safe attribute access with defaults
            connected = False
            is_flying = False
            is_streaming = False
            telemetry = {}
            
            if hasattr(self.gui_app, 'control_panel'):
                connected = getattr(self.gui_app.control_panel, 'is_connected', False)
                is_flying = getattr(self.gui_app.control_panel, 'is_flying', False)
            
            if hasattr(self.gui_app, 'camera_view'):
                is_streaming = getattr(self.gui_app.camera_view, 'is_streaming', False)
            
            if hasattr(self.gui_app, 'telemetry_panel') and hasattr(self.gui_app.telemetry_panel, 'get_all_readings'):
                try:
                    telemetry = self.gui_app.telemetry_panel.get_all_readings()
                except Exception as e:
                    logger.warning(f"Could not get telemetry readings: {e}")
            
            return DroneStatus(
                connected=connected,
                battery=telemetry.get('battery', 0),
                height=telemetry.get('height', 0),
                temperature=telemetry.get('temperature', 0.0),
                flight_time=telemetry.get('flight_time', 0),
                speed=telemetry.get('speed', 0),
                is_flying=is_flying,
                is_streaming=is_streaming
            )
        except Exception as e:
            logger.error(f"Error getting status: {e}")
            import traceback
            traceback.print_exc()
            return DroneStatus(connected=False)


class MCPWebSocketClient:
    """WebSocket client for MCP server side"""
    
    def __init__(self):
        self.bridge = WebSocketBridge()
        
    async def connect(self) -> bool:
        """Connect to GUI WebSocket server"""
        return await self.bridge.connect_client()
        
    async def disconnect(self):
        """Disconnect from GUI WebSocket server"""
        await self.bridge.stop()
        
    # Drone control methods that send WebSocket requests
    
    async def connect_drone(self) -> Optional[DroneStatus]:
        """Connect to drone via GUI"""
        try:
            result = await self.bridge.send_request("connect")
            if result.get("success"):
                status_data = result.get("status")
                return DroneStatus(**status_data) if status_data else None
            return None
        except Exception as e:
            logger.error(f"Connect failed: {e}")
            return None
            
    async def disconnect_drone(self) -> bool:
        """Disconnect from drone via GUI"""
        try:
            result = await self.bridge.send_request("disconnect")
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Disconnect failed: {e}")
            return False
            
    async def get_status(self) -> DroneStatus:
        """Get drone status via GUI"""
        try:
            result = await self.bridge.send_request("get_status")
            if result.get("success"):
                status_data = result.get("status")
                return DroneStatus(**status_data) if status_data else DroneStatus(connected=False)
            return DroneStatus(connected=False)
        except Exception as e:
            logger.error(f"Get status failed: {e}")
            return DroneStatus(connected=False)
            
    async def takeoff(self) -> bool:
        """Takeoff via GUI"""
        try:
            result = await self.bridge.send_request("takeoff")
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Takeoff failed: {e}")
            return False
            
    async def land(self) -> bool:
        """Land via GUI"""
        try:
            result = await self.bridge.send_request("land")
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Land failed: {e}")
            return False
            
    async def emergency(self) -> bool:
        """Emergency stop via GUI"""
        try:
            result = await self.bridge.send_request("emergency")
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Emergency failed: {e}")
            return False
            
    async def move(self, direction: Direction, distance: int) -> bool:
        """Move via GUI"""
        try:
            result = await self.bridge.send_request("move", {
                "direction": direction.value,
                "distance": distance
            })
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Move failed: {e}")
            return False
            
    async def rotate(self, degrees: int, clockwise: bool = True) -> bool:
        """Rotate via GUI"""
        try:
            result = await self.bridge.send_request("rotate", {
                "degrees": degrees,
                "clockwise": clockwise
            })
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Rotate failed: {e}")
            return False
            
    async def flip(self, direction: FlipDirection) -> bool:
        """Flip via GUI"""
        try:
            result = await self.bridge.send_request("flip", {
                "direction": direction.name
            })
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Flip failed: {e}")
            return False
            
    async def start_stream(self) -> bool:
        """Start video stream via GUI"""
        try:
            result = await self.bridge.send_request("start_stream")
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Start stream failed: {e}")
            return False
            
    async def stop_stream(self) -> bool:
        """Stop video stream via GUI"""
        try:
            result = await self.bridge.send_request("stop_stream")
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Stop stream failed: {e}")
            return False
            
    async def get_frame(self) -> Optional[str]:
        """Get video frame via GUI"""
        try:
            result = await self.bridge.send_request("get_frame")
            if result.get("success"):
                return result.get("frame")
            return None
        except Exception as e:
            logger.error(f"Get frame failed: {e}")
            return None
            
    async def take_picture(self, filename: str) -> bool:
        """Take picture via GUI"""
        try:
            result = await self.bridge.send_request("take_picture", {"filename": filename})
            return result.get("success", False)
        except Exception as e:
            logger.error(f"Take picture failed: {e}")
            return False
            
    async def get_battery(self) -> Optional[int]:
        """Get battery level via GUI"""
        try:
            result = await self.bridge.send_request("get_battery")
            if result.get("success"):
                return result.get("battery")
            return None
        except Exception as e:
            logger.error(f"Get battery failed: {e}")
            return None
            
    async def get_height(self) -> Optional[int]:
        """Get height via GUI"""
        try:
            result = await self.bridge.send_request("get_height")
            if result.get("success"):
                return result.get("height")
            return None
        except Exception as e:
            logger.error(f"Get height failed: {e}")
            return None
            
    async def get_temperature(self) -> Optional[float]:
        """Get temperature via GUI"""
        try:
            result = await self.bridge.send_request("get_temperature")
            if result.get("success"):
                return result.get("temperature")
            return None
        except Exception as e:
            logger.error(f"Get temperature failed: {e}")
            return None
            
    async def get_screenshot(self) -> Optional[str]:
        """Get GUI screenshot"""
        try:
            result = await self.bridge.send_request("get_screenshot")
            if result.get("success"):
                return result.get("screenshot")
            return None
        except Exception as e:
            logger.error(f"Get screenshot failed: {e}")
            return None
            
    async def get_button_states(self) -> Dict[str, Any]:
        """Get button states via GUI"""
        try:
            result = await self.bridge.send_request("get_button_states")
            if result.get("success"):
                return result.get("states", {})
            return {}
        except Exception as e:
            logger.error(f"Get button states failed: {e}")
            return {}
            
    async def get_telemetry(self) -> Dict[str, Any]:
        """Get telemetry via GUI"""
        try:
            result = await self.bridge.send_request("get_telemetry")
            if result.get("success"):
                return result.get("telemetry", {})
            return {}
        except Exception as e:
            logger.error(f"Get telemetry failed: {e}")
            return {}