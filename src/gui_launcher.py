#!/usr/bin/env python3
"""
Tello Drone GUI Launcher

This script launches the Tello Control Panel GUI which includes:
- Drone control interface
- Live camera feed
- Real-time telemetry
- MCP server for Claude Desktop integration
"""

import sys
import os
import logging

# Add parent directory to path so imports work correctly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.gui.main_window import main

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nGUI closed by user")
        sys.exit(0)
    except Exception as e:
        logging.error(f"GUI Error: {e}")
        sys.exit(1)