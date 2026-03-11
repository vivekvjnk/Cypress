import os
import datetime
from typing import List, Optional
from cypress.models.pcb import PCB

class BookshelfExporter:
    def __init__(self, target_dir: str, design_name: str, unit_factor: float = 10.0):
        self.target_dir = target_dir
        self.design_name = design_name
        self.unit_factor = unit_factor
        os.makedirs(target_dir, exist_ok=True)

    def export(self, pcb: PCB):
        """Generates all Bookshelf files for the given PCB."""
        self._write_nodes(pcb)
        self._write_nets(pcb)
        self._write_pl(pcb)
        self._write_scl(pcb)
        self._write_aux()
        return os.path.join(self.target_dir, f"{self.design_name}.aux")

    def _write_nodes(self, pcb: PCB):
        path = os.path.join(self.target_dir, f"{self.design_name}.nodes")
        with open(path, "w") as f:
            f.write("UCLA nodes 1.0\n")
            f.write(f"NumNodes : {len(pcb.components)}\n")
            terminals = [c for c in pcb.components.values() if c.fixed]
            f.write(f"NumTerminals : {len(terminals)}\n")
            for comp in pcb.components.values():
                w = int(comp.width * self.unit_factor)
                h = int(comp.height * self.unit_factor)
                type_str = "terminal" if comp.fixed else ""
                f.write(f"{comp.name} {w} {h} {type_str}\n")

    def _write_nets(self, pcb: PCB):
        path = os.path.join(self.target_dir, f"{self.design_name}.nets")
        with open(path, "w") as f:
            f.write("UCLA nets 1.0\n")
            valid_nets = [n for n in pcb.nets.values() if len(n.pins) > 1]
            f.write(f"NumNets : {len(valid_nets)}\n")
            num_pins = sum(len(n.pins) for n in valid_nets)
            f.write(f"NumPins : {num_pins}\n")
            for net in valid_nets:
                f.write(f"NetDegree : {len(net.pins)} {net.name}\n")
                for comp_name, pin_name in net.pins:
                    comp = pcb.components[comp_name]
                    pin = comp.pins[pin_name]
                    rx = int(pin.relative_x * self.unit_factor)
                    ry = int(pin.relative_y * self.unit_factor)
                    f.write(f"\t{comp.name} I : {rx} {ry}\n")

    def _write_pl(self, pcb: PCB):
        path = os.path.join(self.target_dir, f"{self.design_name}.pl")
        with open(path, "w") as f:
            f.write("UCLA pl 1.0\n")
            for comp in pcb.components.values():
                bl_x = int((comp.center_x - comp.width/2 - pcb.x_range[0]) * self.unit_factor)
                bl_y = int((comp.center_y - comp.height/2 - pcb.y_range[0]) * self.unit_factor)
                orient = "N" if comp.layer == "TOP" else "FN"
                fixed_str = "/FIXED" if comp.fixed else ""
                f.write(f"{comp.name} {bl_x} {bl_y} : {orient} {fixed_str}\n")

    def _write_scl(self, pcb: PCB):
        path = os.path.join(self.target_dir, f"{self.design_name}.scl")
        # Simplified SCL for PCB (basically a single row layout or highly dense rows)
        canvas_w = int((pcb.x_range[1] - pcb.x_range[0]) * self.unit_factor)
        canvas_h = int((pcb.y_range[1] - pcb.y_range[0]) * self.unit_factor)
        with open(path, "w") as f:
            f.write("UCLA scl 1.0\n")
            f.write("NumRows : 1\n\n")
            f.write("CoreRow Horizontal\n")
            f.write(f"  Coordinate   : 0\n")
            f.write(f"  Height       : {canvas_h}\n")
            f.write(f"  Sitewidth    : 1\n")
            f.write(f"  Sitespacing  : 1\n")
            f.write(f"  Siteorient   : 1\n")
            f.write(f"  Sitesymmetry : 1\n")
            f.write(f"  SubrowOrigin : 0  NumSites : {canvas_w}\n")
            f.write("End\n")

    def _write_aux(self):
        path = os.path.join(self.target_dir, f"{self.design_name}.aux")
        with open(path, "w") as f:
            f.write(f"RowBasedPlacement : {self.design_name}.nodes {self.design_name}.nets {self.design_name}.pl {self.design_name}.scl\n")
