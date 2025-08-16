#!/usr/bin/env python3
"""
Debug version of Tello GUI launcher with verbose logging
"""

import sys
import logging
import asyncio

# Set up very verbose logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('tello_gui_debug.log')
    ]
)

# Enable asyncio debug mode
asyncio.set_event_loop(asyncio.new_event_loop())
loop = asyncio.get_event_loop()
loop.set_debug(True)

# Import after logging is configured
from src.gui.main_window import main

if __name__ == "__main__":
    try:
        print("=" * 60)
        print("🚁 Starting Tello Control Panel (DEBUG MODE)...")
        print("=" * 60)
        print("📡 WebSocket server will start on port 8765")
        print("📝 Debug log will be written to: tello_gui_debug.log")
        print("=" * 60)
        print("\n⚠️  Keep this window open while using Claude Desktop!\n")
        
        # Enable debug for websockets
        logging.getLogger('websockets').setLevel(logging.DEBUG)
        logging.getLogger('src.websocket_bridge').setLevel(logging.DEBUG)
        
        main()
    except KeyboardInterrupt:
        print("\n\n✅ GUI closed by user")
        sys.exit(0)
    except Exception as e:
        logging.error(f"GUI Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)