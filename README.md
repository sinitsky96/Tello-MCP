# Tello MCP Server

A Model Context Protocol (MCP) server for controlling DJI Tello drones through Claude Desktop. This server provides full access to Tello drone capabilities including flight control, camera operations, telemetry, and even swarm control.

**New: GUI Control Panel** - Launch a graphical interface with `tello-gui` for direct drone control with live video feed and real-time telemetry!

## Features

### Connection Management
- Connect/disconnect to Tello drones
- Configure WiFi settings
- Reboot drone
- Real-time status monitoring

### Flight Control
- Basic movements: takeoff, land, move in all directions
- Advanced navigation: go to specific coordinates
- Rotation and flips
- RC-style control
- Emergency stop
- Speed adjustment

### Camera & Video
- Live video streaming
- Capture photos
- Record videos
- Adjust video settings (bitrate, resolution, FPS)
- Get video frames in real-time

### Telemetry
- Battery level monitoring
- Height tracking
- Temperature readings
- Flight time
- Speed monitoring

### Advanced Features
- Mission pad detection and navigation
- Swarm control for multiple drones
- Thread-safe operations
- Comprehensive error handling

## Installation

1. Clone this repository:
```bash
git clone https://github.com/yourusername/tello-mcp.git
cd tello-mcp
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Install the package:
```bash
pip install -e .
```

## GUI Control Panel

Launch the graphical control interface:
```bash
tello-gui
```

The GUI provides:
- **Flight Controls**: Takeoff/land, directional movement, rotation, flips
- **Live Camera View**: Real-time video stream with photo/video capture
- **Telemetry Display**: Battery, altitude, speed, temperature monitoring
- **Safety Features**: Emergency stop, battery warnings, connection status
- **MCP Server Integration**: Automatically launches MCP server for Claude Desktop

## Configuration for Claude Desktop

### Automatic Configuration (Recommended)

Run the configuration script to automatically set up Claude Desktop:

```bash
python configure_claude.py
```

This script will:
- Detect your operating system (Windows/macOS/Linux)
- Find the correct Claude Desktop config file location
- Add the Tello MCP server configuration
- Create backups of existing configurations
- Provide detailed setup information

### Manual Configuration

Alternatively, you can manually add the following to your Claude Desktop configuration file:

### macOS
Location: `~/Library/Application Support/Claude/config.json`

### Windows
Location: `%APPDATA%\Claude\config.json`

### Linux
Location: `~/.config/claude/config.json`

Add this configuration:
```json
{
  "mcpServers": {
    "tello": {
      "command": "python",
      "args": ["-m", "src.server"],
      "cwd": "/path/to/tello-mcp"
    }
  }
}
```

## Usage

Once configured, you can control your Tello drone through Claude Desktop using natural language. Here are some examples:

### Basic Operations
- "Connect to the drone"
- "Take off"
- "Move forward 50cm"
- "Rotate 90 degrees clockwise"
- "Land the drone"

### Camera Operations
- "Start video streaming"
- "Take a picture and save it as 'aerial_photo.jpg'"
- "Start recording video to 'flight_recording.mp4'"
- "Show me the current camera view"

### Status Queries
- "What's the battery level?"
- "How high is the drone?"
- "Get the full drone status"

### Advanced Operations
- "Do a left flip"
- "Fly to coordinates x=100, y=50, z=80 at speed 50"
- "Enable mission pad detection"

### Swarm Control
- "Create a swarm with drones at IPs 192.168.1.1 and 192.168.1.2"
- "Make all drones take off"
- "Move the swarm forward 100cm"

## Safety Features

The MCP server includes several safety features:
- Battery level checks before takeoff and flips
- Automatic landing on disconnect
- Emergency stop functionality
- Parameter validation for all movements
- Thread-safe operations for video streaming

## API Reference

### Connection Tools
- `connect()` - Connect to drone
- `disconnect()` - Safely disconnect
- `reboot()` - Reboot drone
- `set_wifi(ssid, password)` - Configure WiFi
- `get_status()` - Get complete status

### Flight Tools
- `takeoff()` - Automated takeoff
- `land()` - Automated landing
- `emergency()` - Emergency stop
- `move(direction, distance)` - Move in direction
- `rotate(degrees, clockwise)` - Rotate drone
- `flip(direction)` - Perform flip
- `go_xyz_speed(x, y, z, speed)` - Navigate to coordinates
- `rc_control(left_right, forward_backward, up_down, yaw)` - Manual control
- `stop()` - Hover in place
- `set_speed(speed)` - Set flight speed

### Camera Tools
- `start_stream()` - Enable video
- `stop_stream()` - Disable video
- `get_frame()` - Get current frame
- `take_picture(filename)` - Capture photo
- `start_recording(filename, fps)` - Record video
- `stop_recording()` - Stop recording
- `set_video_settings(bitrate, resolution, fps)` - Configure video

### Telemetry Tools
- `get_battery()` - Battery percentage
- `get_height()` - Current altitude
- `get_temperature()` - Drone temperature
- `get_flight_time()` - Flight duration

### Mission Pad Tools
- `enable_mission_pads()` - Enable detection
- `disable_mission_pads()` - Disable detection
- `set_mission_pad_detection_direction(direction)` - Set detection angle

### Swarm Tools
- `create_swarm(ips)` - Initialize swarm
- `swarm_connect()` - Connect all drones
- `swarm_takeoff()` - Coordinated takeoff
- `swarm_land()` - Coordinated landing
- `swarm_move(direction, distance)` - Move all drones

## Troubleshooting

### Connection Issues
1. Ensure your computer is connected to the Tello's WiFi network
2. Default Tello IP is 192.168.10.1
3. Check firewall settings for UDP ports 8889, 8890, and 11111

### Video Streaming Issues
1. Make sure streaming is started before capturing frames
2. Video stream uses port 11111
3. Install OpenCV dependencies: `pip install opencv-python`

### Common Errors
- "Drone not connected" - Run connect() first
- "Battery too low" - Charge drone (minimum 20% for flight)
- "Drone must be flying" - Some commands require takeoff first

## Development

### Running Tests
```bash
pytest tests/
```

### Contributing
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

MIT License - see LICENSE file for details

## Acknowledgments

Built using:
- [DJITelloPy](https://github.com/damiafuentes/DJITelloPy) - Python interface for Tello
- [MCP](https://github.com/anthropics/mcp) - Model Context Protocol by Anthropic