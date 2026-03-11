from typing import List, Dict, Optional, Tuple
import math

class Pin:
    def __init__(
        self,
        name: str,
        component_name: str,
        net_name: str,
        relative_x: float,
        relative_y: float,
        absolute_x: Optional[float] = None,
        absolute_y: Optional[float] = None,
    ):
        self.name = name
        self.component_name = component_name
        self.net_name = net_name
        self.relative_x = relative_x
        self.relative_y = relative_y
        self.absolute_x = absolute_x
        self.absolute_y = absolute_y

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "component_name": self.component_name,
            "net_name": self.net_name,
            "relative_x": self.relative_x,
            "relative_y": self.relative_y,
            "absolute_x": self.absolute_x,
            "absolute_y": self.absolute_y,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Pin':
        return cls(
            name=data["name"],
            component_name=data["component_name"],
            net_name=data["net_name"],
            relative_x=data["relative_x"],
            relative_y=data["relative_y"],
            absolute_x=data.get("absolute_x"),
            absolute_y=data.get("absolute_y"),
        )

class Net:
    def __init__(self, name: str, pins: List[Tuple[str, str]]):
        self.name = name
        self.pins = pins # List of [component_name, pin_name]

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "pins": self.pins
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Net':
        return cls(name=data["name"], pins=data["pins"])

class Component:
    def __init__(
        self,
        name: str,
        shape: List[List[float]],
        center_x: float,
        center_y: float,
        layer: str,
        pins: Dict[str, Pin],
        fixed: bool = False,
    ):
        self.name = name
        self.shape = shape
        self.center_x = center_x
        self.center_y = center_y
        self.layer = layer
        self.pins = pins
        self.fixed = fixed

    @property
    def width(self) -> float:
        xs = [p[0] for p in self.shape]
        return max(xs) - min(xs)

    @property
    def height(self) -> float:
        ys = [p[1] for p in self.shape]
        return max(ys) - min(ys)

    def translate_to(self, target_x: float, target_y: float):
        dx = target_x - self.center_x
        dy = target_y - self.center_y
        self.shape = [[p[0] + dx, p[1] + dy] for p in self.shape]
        for pin in self.pins.values():
            pin.absolute_x = target_x + pin.relative_x
            pin.absolute_y = target_y + pin.relative_y
        self.center_x = target_x
        self.center_y = target_y

    def rotate(self, angle_rad: float):
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)
        
        def rotate_pt(x, y):
            nx = (x - self.center_x) * cos_a - (y - self.center_y) * sin_a + self.center_x
            ny = (x - self.center_x) * sin_a + (y - self.center_y) * cos_a + self.center_y
            return [nx, ny]

        self.shape = [rotate_pt(p[0], p[1]) for p in self.shape]
        for pin in self.pins.values():
            px, py = rotate_pt(pin.absolute_x or 0, pin.absolute_y or 0)
            pin.absolute_x = px
            pin.absolute_y = py
            pin.relative_x = px - self.center_x
            pin.relative_y = py - self.center_y

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "shape": self.shape,
            "center_x": self.center_x,
            "center_y": self.center_y,
            "layer": self.layer,
            "fixed": self.fixed,
            "pins": {k: v.to_dict() for k, v in self.pins.items()}
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Component':
        pins = {k: Pin.from_dict(v) for k, v in data["pins"].items()}
        return cls(
            name=data["name"],
            shape=data["shape"],
            center_x=data["center_x"],
            center_y=data["center_y"],
            layer=data["layer"],
            pins=pins,
            fixed=data.get("fixed", False)
        )

class PCB:
    def __init__(
        self, 
        name: str, 
        components: Dict[str, Component], 
        nets: Dict[str, Net],
        x_range: Tuple[float, float],
        y_range: Tuple[float, float]
    ):
        self.name = name
        self.components = components
        self.nets = nets
        self.x_range = x_range
        self.y_range = y_range

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "components": {k: v.to_dict() for k, v in self.components.items()},
            "nets": {k: v.to_dict() for k, v in self.nets.items()},
            "x_range": self.x_range,
            "y_range": self.y_range
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'PCB':
        components = {k: Component.from_dict(v) for k, v in data["components"].items()}
        nets = {k: Net.from_dict(v) for k, v in data["nets"].items()}
        return cls(
            name=data["name"],
            components=components,
            nets=nets,
            x_range=tuple(data["x_range"]),
            y_range=tuple(data["y_range"])
        )
