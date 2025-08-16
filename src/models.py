from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from enum import Enum


class Direction(Enum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"
    FORWARD = "forward"
    BACK = "back"


class FlipDirection(Enum):
    LEFT = "l"
    RIGHT = "r"
    FORWARD = "f"
    BACK = "b"


class VideoResolution(Enum):
    LOW = "480p"
    HIGH = "720p"


@dataclass
class DroneStatus:
    connected: bool
    battery: Optional[int] = None
    height: Optional[int] = None
    temperature: Optional[float] = None
    flight_time: Optional[int] = None
    speed: Optional[int] = None
    is_flying: bool = False
    is_streaming: bool = False


@dataclass
class Position:
    x: int
    y: int
    z: int
    speed: int


@dataclass
class RCControl:
    left_right: int  # -100 to 100
    forward_backward: int  # -100 to 100
    up_down: int  # -100 to 100
    yaw: int  # -100 to 100


@dataclass
class VideoSettings:
    bitrate: Optional[int] = None
    resolution: Optional[VideoResolution] = None
    fps: Optional[int] = None


@dataclass
class SwarmCommand:
    drone_ips: List[str]
    command: str
    params: Dict[str, Any]


@dataclass
class MissionPadSettings:
    enabled: bool
    direction: int  # 0: down, 1: forward, 2: both