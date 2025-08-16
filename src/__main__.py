#!/usr/bin/env python3
"""Main entry point for the Tello MCP server"""

import sys
import os
import logging

# Fix Unicode issues on Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Check if we should use WebSocket mode based on environment or args
use_websocket = os.getenv("TELLO_MCP_WEBSOCKET", "").lower() in ["true", "1", "yes"]

# Check command line args
if len(sys.argv) > 1:
    if "--websocket" in sys.argv:
        use_websocket = True
    elif "--direct" in sys.argv:
        use_websocket = False

if use_websocket:
    logger.info("Starting Tello MCP Server in WebSocket mode...")
    logger.info("Make sure the GUI is running with: python launch_gui.py")
    from .websocket_server import main
else:
    logger.info("Starting Tello MCP Server in direct GUI control mode...")
    logger.info("Warning: This mode requires the GUI to be launched by the MCP server")
    from .server import main

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())