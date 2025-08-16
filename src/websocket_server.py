#!/usr/bin/env python3
"""
Tello MCP Server with WebSocket GUI Communication

This server communicates with the GUI via WebSocket to control the drone.
It provides the same MCP interface but uses the GUI as a proxy to the drone.
"""

import logging
import asyncio
import json
from typing import Any, Dict, List, Optional, Sequence
import base64
import io

from mcp.server.models import InitializationOptions
import mcp.types as types
from mcp.server import NotificationOptions, Server
import mcp.server.stdio

from .websocket_bridge import MCPWebSocketClient
from .models import (
    Direction, FlipDirection, Position, RCControl,
    VideoSettings, VideoResolution
)


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Log that this server is starting
logger.info("Tello WebSocket MCP Server starting up!")
print("Tello WebSocket MCP Server starting up!")
print("Will connect to GUI WebSocket server on localhost:8765")
print("WARNING: Make sure the GUI is running with: python launch_gui.py")

# Create server instance
server = Server("tello-mcp")

# Global WebSocket client instance
ws_client = MCPWebSocketClient()


@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """List available tools for controlling the Tello drone via GUI"""
    
    tools = [
        # Connection Management
        types.Tool(
            name="connect",
            description="Connect to the Tello drone via GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="disconnect",
            description="Disconnect from the drone via GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="get_status",
            description="Get drone status from GUI including battery, height, temperature",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        
        # Flight Control
        types.Tool(
            name="takeoff",
            description="Takeoff the drone via GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="land",
            description="Land the drone via GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="emergency",
            description="Emergency stop all motors via GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="move",
            description="Move in a direction by specified distance via GUI",
            inputSchema={
                "type": "object",
                "properties": {
                    "direction": {
                        "type": "string",
                        "enum": ["up", "down", "left", "right", "forward", "back"],
                        "description": "Direction to move"
                    },
                    "distance": {
                        "type": "integer",
                        "minimum": 20,
                        "maximum": 500,
                        "description": "Distance in cm (20-500)"
                    }
                },
                "required": ["direction", "distance"]
            }
        ),
        types.Tool(
            name="rotate",
            description="Rotate the drone by specified degrees via GUI",
            inputSchema={
                "type": "object",
                "properties": {
                    "degrees": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 360,
                        "description": "Degrees to rotate (1-360)"
                    },
                    "clockwise": {
                        "type": "boolean",
                        "description": "True for clockwise, False for counter-clockwise",
                        "default": True
                    }
                },
                "required": ["degrees"]
            }
        ),
        types.Tool(
            name="flip",
            description="Perform a flip in specified direction via GUI",
            inputSchema={
                "type": "object",
                "properties": {
                    "direction": {
                        "type": "string",
                        "enum": ["left", "right", "forward", "back"],
                        "description": "Direction to flip"
                    }
                },
                "required": ["direction"]
            }
        ),
        
        # Camera Controls
        types.Tool(
            name="start_stream",
            description="Start video streaming via GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="stop_stream",
            description="Stop video streaming via GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="get_frame",
            description="Get current video frame as image from GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="take_picture",
            description="Take a picture and save it via GUI",
            inputSchema={
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": "Filename to save the picture"
                    }
                },
                "required": ["filename"]
            }
        ),
        
        # Telemetry
        types.Tool(
            name="get_battery",
            description="Get battery percentage from GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="get_height",
            description="Get current height in cm from GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="get_temperature",
            description="Get drone temperature from GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        
        # GUI Inspection Tools
        types.Tool(
            name="get_gui_screenshot",
            description="Get a screenshot of the entire GUI window",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="get_button_states",
            description="Get the enabled/disabled state of all GUI buttons",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        types.Tool(
            name="get_telemetry_readings",
            description="Get all telemetry values displayed in the GUI",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
    ]
    
    return tools


@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    """Handle tool calls for drone operations via GUI WebSocket"""
    
    arguments = arguments or {}
    
    try:
        # Connect to GUI WebSocket if not connected
        if not ws_client.bridge.websocket:
            logger.info("Attempting to connect to GUI WebSocket server...")
            connected = await ws_client.connect()
            if not connected:
                error_msg = (
                    "ERROR: Cannot connect to GUI WebSocket server!\n\n"
                    "Please ensure:\n"
                    "1. The GUI is running (python launch_gui.py)\n"
                    "2. The WebSocket server is active on port 8765\n"
                    "3. No firewall is blocking the connection\n\n"
                    "Check the GUI window for 'WebSocket: Running (port 8765)' status."
                )
                logger.error(error_msg)
                return [types.TextContent(
                    type="text",
                    text=error_msg
                )]
            else:
                logger.info("Successfully connected to GUI WebSocket server!")
        
        if name == "connect":
            status = await ws_client.connect_drone()
            if status:
                return [types.TextContent(
                    type="text",
                    text=f"Connected! Battery: {status.battery}%, Height: {status.height}cm"
                )]
            else:
                return [types.TextContent(type="text", text="Connection failed")]
            
        elif name == "disconnect":
            success = await ws_client.disconnect_drone()
            return [types.TextContent(
                type="text",
                text="Disconnected" if success else "Disconnect failed"
            )]
            
        elif name == "get_status":
            status = await ws_client.get_status()
            status_text = f"""Drone Status:
- Connected: {status.connected}
- Battery: {status.battery}%
- Height: {status.height}cm
- Temperature: {status.temperature}°C
- Flight Time: {status.flight_time}s
- Speed: {status.speed}cm/s
- Flying: {status.is_flying}
- Streaming: {status.is_streaming}"""
            return [types.TextContent(type="text", text=status_text)]
            
        elif name == "takeoff":
            success = await ws_client.takeoff()
            return [types.TextContent(
                type="text",
                text="Takeoff successful" if success else "Takeoff failed"
            )]
            
        elif name == "land":
            success = await ws_client.land()
            return [types.TextContent(
                type="text",
                text="Landing complete" if success else "Landing failed"
            )]
            
        elif name == "emergency":
            success = await ws_client.emergency()
            return [types.TextContent(
                type="text",
                text="EMERGENCY STOP" if success else "Emergency stop failed"
            )]
            
        elif name == "move":
            direction = Direction(arguments["direction"].lower())
            distance = arguments["distance"]
            success = await ws_client.move(direction, distance)
            return [types.TextContent(
                type="text",
                text=f"Moved {arguments['direction']} {distance}cm" if success else "Move failed"
            )]
            
        elif name == "rotate":
            degrees = arguments["degrees"]
            clockwise = arguments.get("clockwise", True)
            success = await ws_client.rotate(degrees, clockwise)
            direction = "clockwise" if clockwise else "counter-clockwise"
            return [types.TextContent(
                type="text",
                text=f"Rotated {degrees}° {direction}" if success else "Rotation failed"
            )]
            
        elif name == "flip":
            direction = arguments["direction"]
            flip_dir = FlipDirection[direction.upper()]
            success = await ws_client.flip(flip_dir)
            return [types.TextContent(
                type="text",
                text=f"Flipped {direction}" if success else "Flip failed"
            )]
            
        elif name == "start_stream":
            success = await ws_client.start_stream()
            return [types.TextContent(
                type="text",
                text="Streaming started" if success else "Stream start failed"
            )]
            
        elif name == "stop_stream":
            success = await ws_client.stop_stream()
            return [types.TextContent(
                type="text",
                text="Streaming stopped" if success else "Stream stop failed"
            )]
            
        elif name == "get_frame":
            frame_base64 = await ws_client.get_frame()
            if frame_base64:
                return [
                    types.TextContent(type="text", text="Current frame captured"),
                    types.ImageContent(
                        type="image",
                        data=frame_base64,
                        mimeType="image/jpeg"
                    )
                ]
            else:
                return [types.TextContent(
                    type="text",
                    text="No frame available (is streaming on?)"
                )]
                
        elif name == "take_picture":
            filename = arguments["filename"]
            success = await ws_client.take_picture(filename)
            return [types.TextContent(
                type="text",
                text=f"Picture saved to {filename}" if success else "Picture failed"
            )]
            
        elif name == "get_battery":
            battery = await ws_client.get_battery()
            return [types.TextContent(type="text", text=f"Battery: {battery}%")]
            
        elif name == "get_height":
            height = await ws_client.get_height()
            return [types.TextContent(type="text", text=f"Height: {height}cm")]
            
        elif name == "get_temperature":
            temp = await ws_client.get_temperature()
            return [types.TextContent(type="text", text=f"Temperature: {temp}°C")]
            
        elif name == "get_gui_screenshot":
            screenshot_base64 = await ws_client.get_screenshot()
            if screenshot_base64:
                return [
                    types.TextContent(type="text", text="GUI screenshot captured"),
                    types.ImageContent(
                        type="image",
                        data=screenshot_base64,
                        mimeType="image/png"
                    )
                ]
            else:
                return [types.TextContent(type="text", text="Failed to capture screenshot")]
                
        elif name == "get_button_states":
            states = await ws_client.get_button_states()
            states_text = json.dumps(states, indent=2)
            return [types.TextContent(type="text", text=f"Button States:\n{states_text}")]
            
        elif name == "get_telemetry_readings":
            telemetry = await ws_client.get_telemetry()
            telemetry_text = json.dumps(telemetry, indent=2)
            return [types.TextContent(type="text", text=f"Telemetry Readings:\n{telemetry_text}")]
            
        else:
            raise ValueError(f"Unknown tool: {name}")
            
    except Exception as e:
        logger.error(f"Tool {name} failed: {e}")
        return [types.TextContent(type="text", text=f"Error: {str(e)}")]


async def main():
    """Run the MCP server using stdio transport"""
    logger.info("Starting MCP server with stdio transport...")
    try:
        # Try to connect to GUI immediately to provide early feedback
        logger.info("Attempting initial connection to GUI WebSocket server...")
        initial_connected = await ws_client.connect()
        if initial_connected:
            logger.info("Initial GUI connection successful!")
            print("Connected to GUI WebSocket server successfully!")
        else:
            logger.warning("Could not connect to GUI initially - will retry on first command")
            print("Warning: Could not connect to GUI. Make sure it's running!")
        
        async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
            logger.info("MCP stdio transport initialized")
            await server.run(
                read_stream,
                write_stream,
                InitializationOptions(
                    server_name="tello-mcp",
                    server_version="1.0.0",
                    capabilities=server.get_capabilities(
                        notification_options=NotificationOptions(),
                        experimental_capabilities={},
                    ),
                ),
            )
    except Exception as e:
        logger.error(f"MCP server error: {e}")
        raise
    finally:
        # Clean up WebSocket connection
        logger.info("Cleaning up WebSocket connection...")
        await ws_client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())