#!/usr/bin/env python3
"""
Claude Desktop Configuration Script for Tello MCP Server

This script automatically configures Claude Desktop to use the Tello MCP server.
It detects the operating system and updates the appropriate configuration file.
"""

import json
import os
import sys
import platform
import shutil
from pathlib import Path
from typing import Dict, Any, Optional


def get_claude_config_path() -> Optional[Path]:
    """Get the Claude Desktop configuration file path based on OS"""
    system = platform.system().lower()
    
    if system == "darwin":  # macOS
        config_path = Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    elif system == "windows":  # Windows
        appdata = os.environ.get("APPDATA")
        if appdata:
            config_path = Path(appdata) / "Claude" / "claude_desktop_config.json"
        else:
            print("❌ Error: Could not find APPDATA environment variable")
            return None
    elif system == "linux":  # Linux
        # Claude Desktop on Linux typically uses XDG config
        xdg_config = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
        config_path = Path(xdg_config) / "Claude" / "claude_desktop_config.json"
    else:
        print(f"❌ Error: Unsupported operating system: {system}")
        return None
    
    return config_path


def load_existing_config(config_path: Path) -> Dict[str, Any]:
    """Load existing Claude Desktop configuration or create empty one"""
    if config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                print(f"✅ Loaded existing configuration from {config_path}")
                return config
        except json.JSONDecodeError as e:
            print(f"⚠️  Warning: Invalid JSON in existing config: {e}")
            print("Creating backup and starting with fresh configuration...")
            # Create backup
            backup_path = config_path.with_suffix('.json.backup')
            shutil.copy2(config_path, backup_path)
            print(f"📁 Backup saved to: {backup_path}")
    
    print("📝 Creating new configuration...")
    return {}


def get_tello_mcp_command() -> list:
    """Get the command to run the Tello MCP server"""
    # Always use the current Python executable with module execution
    python_executable = sys.executable
    
    # Use the new __main__.py entry point with WebSocket flag
    return [python_executable, "-m", "src", "--websocket"]


def update_claude_config(config_path: Path) -> bool:
    """Update Claude Desktop configuration with Tello MCP server"""
    
    # Ensure config directory exists
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Load existing configuration
    config = load_existing_config(config_path)
    
    # Ensure mcpServers section exists
    if "mcpServers" not in config:
        config["mcpServers"] = {}
    
    # Get the command to run Tello MCP
    tello_command = get_tello_mcp_command()
    
    # Configure Tello MCP server
    tello_mcp_config = {
        "command": tello_command[0],
        "args": tello_command[1:] if len(tello_command) > 1 else [],
        "env": {
            "PYTHONPATH": str(Path(__file__).parent.absolute())
        }
    }
    
    # Check if Tello MCP server is already configured
    if "tello-mcp" in config["mcpServers"]:
        existing = config["mcpServers"]["tello-mcp"]
        if existing == tello_mcp_config:
            print("✅ Tello MCP server is already properly configured!")
            return True
        else:
            print("🔄 Updating existing Tello MCP server configuration...")
    else:
        print("➕ Adding Tello MCP server to configuration...")
    
    # Add/update Tello MCP server configuration
    config["mcpServers"]["tello-mcp"] = tello_mcp_config
    
    # Write updated configuration
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        print(f"✅ Configuration updated successfully!")
        print(f"📁 Config file: {config_path}")
        return True
    except Exception as e:
        print(f"❌ Error writing configuration: {e}")
        return False


def print_configuration_info(config_path: Path):
    """Print information about the configuration"""
    print("\n" + "="*60)
    print("📋 CONFIGURATION SUMMARY")
    print("="*60)
    print(f"🖥️  Operating System: {platform.system()}")
    print(f"📁 Config File: {config_path}")
    print(f"🐍 Python Executable: {sys.executable}")
    
    # Show the final configuration
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
            if "mcpServers" in config and "tello-mcp" in config["mcpServers"]:
                tello_config = config["mcpServers"]["tello-mcp"]
                print(f"🚁 Tello MCP Command: {tello_config['command']}")
                if tello_config.get('args'):
                    print(f"⚙️  Arguments: {' '.join(tello_config['args'])}")
                print(f"🌍 Environment: PYTHONPATH={tello_config['env']['PYTHONPATH']}")
    except Exception as e:
        print(f"⚠️  Could not read final configuration: {e}")


def print_next_steps():
    """Print next steps for the user"""
    print("\n" + "="*60)
    print("🚀 NEXT STEPS")
    print("="*60)
    print("1. 📱 Turn on your Tello drone")
    print("2. 📶 Connect your computer to the Tello's WiFi (TELLO-XXXXXX)")
    print("3. 🚀 Launch the GUI with: python launch_gui.py")
    print("   (The GUI must be running for the MCP server to work!)")
    print("4. 🖥️  Restart Claude Desktop if it's running")
    print("5. 💬 Open Claude Desktop and try commands like:")
    print("   • 'Connect to the Tello drone'")
    print("   • 'Take off and hover'")
    print("   • 'Take a photo'")
    print("   • 'Show me the drone status'")
    print("\n⚠️  IMPORTANT: The GUI must be running before using Claude Desktop!")
    print("="*60)


def main():
    """Main function"""
    print("🚁 Tello MCP Server - Claude Desktop Configuration")
    print("="*60)
    
    # Get configuration path
    config_path = get_claude_config_path()
    if not config_path:
        sys.exit(1)
    
    # Update configuration
    if update_claude_config(config_path):
        print_configuration_info(config_path)
        print_next_steps()
        print("✅ Configuration completed successfully!")
    else:
        print("❌ Configuration failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()