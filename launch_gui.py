#!/usr/bin/env python3
"""
Tello Drone GUI Launcher

Launch the Tello Control Panel GUI with integrated MCP server.

Usage:
    python launch_gui.py
"""

import sys
import logging
from src.gui.main_window import main

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

if __name__ == "__main__":
    try:
        print("=" * 60)
        print("🚁 Starting Tello Control Panel...")
        print("=" * 60)
        print("📡 WebSocket server will start on port 8765")
        print("🔗 This allows Claude Desktop to control the drone")
        print("📶 Connect to Tello WiFi before attempting drone connection")
        print("=" * 60)
        print("\n⚠️  Keep this window open while using Claude Desktop!\n")
        main()
    except KeyboardInterrupt:
        print("\n\n✅ GUI closed by user")
        sys.exit(0)
    except Exception as e:
        logging.error(f"GUI Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)