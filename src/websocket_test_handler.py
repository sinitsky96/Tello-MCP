"""Minimal WebSocket handler for testing"""

import asyncio
import websockets
import json
import logging
from dataclasses import asdict
from .models import DroneStatus

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


class TestWebSocketHandler:
    """Minimal handler for testing WebSocket issues"""
    
    def __init__(self):
        self.handlers = {
            "get_status": self._handle_get_status,
            "ping": self._handle_ping
        }
        logger.info("TestWebSocketHandler initialized")
    
    def _handle_ping(self, data):
        """Simple ping handler"""
        logger.info("Handling ping")
        return {"success": True, "message": "pong"}
    
    def _handle_get_status(self, data):
        """Simple status handler"""
        logger.info("Handling get_status")
        try:
            # Create a basic status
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
            return {"success": True, "status": asdict(status)}
        except Exception as e:
            logger.error(f"Error in get_status: {e}")
            return {"success": False, "error": str(e)}
    
    async def handle_client(self, websocket, path):
        """Handle WebSocket client"""
        logger.info(f"Client connected from {websocket.remote_address}")
        try:
            async for message in websocket:
                try:
                    logger.info(f"Received: {message}")
                    data = json.loads(message)
                    
                    msg_type = data.get("type")
                    msg_id = data.get("id")
                    
                    if msg_type in self.handlers:
                        result = self.handlers[msg_type](data.get("data", {}))
                        response = {
                            "type": "response",
                            "id": msg_id,
                            "data": result
                        }
                        await websocket.send(json.dumps(response))
                        logger.info(f"Sent response: {response}")
                    else:
                        response = {
                            "type": "response",
                            "id": msg_id,
                            "data": {"error": f"Unknown type: {msg_type}"}
                        }
                        await websocket.send(json.dumps(response))
                        
                except Exception as e:
                    logger.error(f"Error handling message: {e}")
                    import traceback
                    traceback.print_exc()
                    
        except websockets.exceptions.ConnectionClosed:
            logger.info("Client disconnected")
        except Exception as e:
            logger.error(f"Connection error: {e}")
            import traceback
            traceback.print_exc()


async def run_test_server():
    """Run the test WebSocket server"""
    handler = TestWebSocketHandler()
    logger.info("Starting test WebSocket server on 127.0.0.1:8766...")
    
    async with websockets.serve(handler.handle_client, "127.0.0.1", 8766):
        logger.info("Test server running on port 8766")
        await asyncio.Future()  # Run forever


if __name__ == "__main__":
    asyncio.run(run_test_server())