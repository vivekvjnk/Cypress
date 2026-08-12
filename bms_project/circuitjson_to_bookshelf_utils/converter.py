import json
import os
from typing import List, Dict, Any

class CircuitJSONConverter:
    def __init__(self, scale: float = 1000.0):
        """
        :param scale: Scale factor to convert mm to internal units (default 1000 for um).
        """
        self.scale = scale

    def _load_json(self, path: str) -> Any:
        with open(path, 'r') as f:
            return json.load(f)

    def _extract_pcb_elements(self, data: List[Dict]) -> Dict[str, Any]:
        return {
            "components": [obj for obj in data if obj.get("type") == "pcb_component"],
            "ports": [obj for obj in data if obj.get("type") == "pcb_port"],
            "traces": [obj for obj in data if obj.get("type") == "source_trace"],
            "boards": [obj for obj in data if obj.get("type") == "pcb_board"],
        }

    def _extract_schematic_elements(self, data: List[Dict]) -> Dict[str, Any]:
        return {
            "components": [obj for obj in data if obj.get("type") == "schematic_component"],
            "ports": [obj for obj in data if obj.get("type") == "schematic_port"],
            "traces": [obj for obj in data if obj.get("type") == "source_trace"],
        }

    def _calculate_bounding_box(self, items: List[Dict], padding: float = 10.0) -> Dict[str, Any]:
        if not items:
            return {"width": 100, "height": 100, "center": {"x": 0, "y": 0}}
        
        # Determine x and y ranges
        xs, ys = [], []
        for item in items:
            # schematic elements use 'center' and 'size'
            x = item.get("center", {}).get("x", 0)
            y = item.get("center", {}).get("y", 0)
            w = item.get("size", {}).get("width", 0) or item.get("width", 0)
            h = item.get("size", {}).get("height", 0) or item.get("height", 0)
            xs.extend([x - w/2, x + w/2])
            ys.extend([y - h/2, y + h/2])
        
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        
        width = (max_x - min_x) + 2 * padding
        height = (max_y - min_y) + 2 * padding
        center_x = (min_x + max_x) / 2
        center_y = (min_y + max_y) / 2
        
        return {
            "width": width,
            "height": height,
            "center": {"x": center_x, "y": center_y}
        }

    def _get_normalization(self, area: Dict) -> Dict[str, Any]:
        b_width = area["width"]
        b_height = area["height"]
        b_center_x = area["center"]["x"]
        b_center_y = area["center"]["y"]

        offset_x = -(b_center_x - b_width / 2)
        offset_y = -(b_center_y - b_height / 2)

        return {
            "offset_x": offset_x,
            "offset_y": offset_y,
            "width": b_width,
            "height": b_height,
            "norm_x": lambda x: (x + offset_x) * self.scale,
            "norm_y": lambda y: (y + offset_y) * self.scale,
            "scale_val": lambda v: v * self.scale
        }

    def _generate_bookshelf_files(
        self, 
        output_dir: str, 
        design_name: str, 
        components: List[Dict], 
        board: Dict, 
        port_map: Dict, 
        valid_nets: List, 
        norm_info: Dict[str, Any]
    ) -> str:
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        norm_x = norm_info["norm_x"]
        norm_y = norm_info["norm_y"]
        scale_val = norm_info["scale_val"]

        # Sort components: movable first, then fixed (area > 49mm2)
        def is_fixed(comp):
            w = comp.get("width", 0) or comp.get("size", {}).get("width", 0)
            h = comp.get("height", 0) or comp.get("size", {}).get("height", 0)
            return w > 7.0 and h > 7.0

        movable_comps = [c for c in components if not is_fixed(c)]
        fixed_comps = [c for c in components if is_fixed(c)]
        sorted_components = movable_comps + fixed_comps

        # Generate .nodes
        with open(os.path.join(output_dir, f"{design_name}.nodes"), 'w') as f:
            f.write("UCLA nodes 1.0\n\n")
            f.write(f"NumNodes : {len(sorted_components)}\n")
            f.write(f"NumTerminals : {len(fixed_comps)}\n\n")
            for comp in sorted_components:
                w = scale_val(comp.get("width", 0) or comp.get("size", {}).get("width", 0))
                h = scale_val(comp.get("height", 0) or comp.get("size", {}).get("height", 0))
                comp_id = comp.get("pcb_component_id") or comp.get("schematic_component_id")
                movetype = "terminal" if is_fixed(comp) else ""
                f.write(f"{comp_id} {int(w)} {int(h)} {movetype}\n")

        # Generate .nets
        with open(os.path.join(output_dir, f"{design_name}.nets"), 'w') as f:
            f.write("UCLA nets 1.0\n\n")
            f.write(f"NumNets : {len(valid_nets)}\n")
            total_pins = sum(len(ports_list) for _, ports_list in valid_nets)
            f.write(f"NumPins : {total_pins}\n\n")
            
            for net_index, valid_ports in valid_nets:
                f.write(f"NetDegree : {len(valid_ports)} N{net_index}\n")
                for sp_id in valid_ports:
                    pm = port_map[sp_id]
                    f.write(f"\t{pm['comp_id']} I : {int(pm['rel_x'])} {int(pm['rel_y'])}\n")

        # Generate .pl (Initial placement)
        with open(os.path.join(output_dir, f"{design_name}.pl"), 'w') as f:
            f.write("UCLA pl 1.0\n\n")
            for comp in sorted_components:
                w = comp.get("width", 0) or comp.get("size", {}).get("width", 0)
                h = comp.get("height", 0) or comp.get("size", {}).get("height", 0)
                bl_x = norm_x(comp["center"]["x"] - w/2)
                bl_y = norm_y(comp["center"]["y"] - h/2)
                comp_id = comp.get("pcb_component_id") or comp.get("schematic_component_id")
                
                orient = "N"
                rotation = comp.get("rotation", 0)
                if rotation == 90: orient = "W"
                elif rotation == 180: orient = "S"
                elif rotation == 270: orient = "E"
                
                if comp.get("layer", "top").lower() == "bottom":
                    orient = "F" + orient
                    
                fixed_str = "FIXED" if is_fixed(comp) else ""
                f.write(f"{comp_id} {int(bl_x)} {int(bl_y)} : {orient} {fixed_str}\n")

        # Generate .scl (Fixed grid rows)
        with open(os.path.join(output_dir, f"{design_name}.scl"), 'w') as f:
            f.write("UCLA scl 1.0\n\n")
            b_width, b_height = norm_info["width"], norm_info["height"]
            num_rows = int(b_height * self.scale) # 1 unit high rows
            f.write(f"NumRows : {num_rows}\n\n")
            for i in range(num_rows):
                f.write("CoreRow Horizontal\n")
                f.write(f"    Coordinate   : {i}\n")
                f.write("    Height       : 1\n")
                f.write("    Sitewidth    : 1\n")
                f.write("    Sitespacing  : 1\n")
                f.write("    Siteorient   : 1\n")
                f.write("    Sitesymmetry : 1\n")
                num_sites = int(b_width * self.scale)
                f.write(f"    SubrowOrigin : 0  NumSites : {num_sites}\n")
                f.write("End\n")

        # Generate .aux
        with open(os.path.join(output_dir, f"{design_name}.aux"), 'w') as f:
            f.write(f"RowBasedPlacement : {design_name}.nodes {design_name}.nets {design_name}.pl {design_name}.scl\n")

        return os.path.join(output_dir, f"{design_name}.aux")

    def _parse_pl_file(self, pl_path: str) -> Dict[str, tuple]:
        new_positions = {}
        if not os.path.exists(pl_path):
            return new_positions
            
        with open(pl_path, 'r') as f:
            for line in f:
                if line.startswith("UCLA") or line.startswith("#") or not line.strip():
                    continue
                parts = line.split()
                if len(parts) >= 3:
                    node_id = parts[0]
                    try:
                        x = float(parts[1])
                        y = float(parts[2])
                        new_positions[node_id] = (x, y)
                    except ValueError:
                        continue
        return new_positions

    def _apply_placement_updates(self, data: List[Dict], new_positions: Dict[str, tuple], board_info: Dict[str, Any]) -> List[Dict]:
        offset_x = board_info["offset_x"]
        offset_y = board_info["offset_y"]
        
        def denorm_x(nx): return (nx / self.scale) - offset_x
        def denorm_y(ny): return (ny / self.scale) - offset_y

        shifts = {}
        for obj in data:
            if obj.get("type") == "pcb_component":
                comp_id = obj["pcb_component_id"]
                if comp_id in new_positions:
                    nx, ny = new_positions[comp_id]
                    old_center_x = obj["center"]["x"]
                    old_center_y = obj["center"]["y"]
                    
                    w = obj.get("width", 0) or obj.get("size", {}).get("width", 0)
                    h = obj.get("height", 0) or obj.get("size", {}).get("height", 0)
                    
                    new_center_x = denorm_x(nx) + w / 2
                    new_center_y = denorm_y(ny) + h / 2
                    
                    shifts[comp_id] = (new_center_x - old_center_x, new_center_y - old_center_y)
                    obj["center"]["x"] = new_center_x
                    obj["center"]["y"] = new_center_y

        def shift_recursive(item, dx, dy):
            if isinstance(item, dict):
                if "x" in item and isinstance(item["x"], (int, float)):
                    item["x"] += dx
                if "y" in item and isinstance(item["y"], (int, float)):
                    item["y"] += dy
                for key, val in item.items():
                    if key not in ["pcb_component_id", "schematic_component_id"]: 
                        shift_recursive(val, dx, dy)
            elif isinstance(item, list):
                for subitem in item:
                    shift_recursive(subitem, dx, dy)

        for obj in data:
            c_id = obj.get("pcb_component_id") or obj.get("schematic_component_id")
            if c_id and c_id in shifts and obj.get("type") not in ["pcb_component", "schematic_component"]:
                dx, dy = shifts[c_id]
                shift_recursive(obj, dx, dy)
        
        return data

    def to_bookshelf_pcb(self, circuit_json_path: str, output_dir: str, design_name: str = "design"):
        data = self._load_json(circuit_json_path)
        elements = self._extract_pcb_elements(data)
        components = elements["components"]
        ports = elements["ports"]
        traces = elements["traces"]
        boards = elements["boards"]

        if not boards:
            raise ValueError("No pcb_board found in circuit.json")
        board = boards[0]

        norm_info = self._get_normalization(board)
        scale_val = norm_info["scale_val"]

        # Map port_id to component and relative offset
        port_map = {}
        for port in ports:
            comp_id = port["pcb_component_id"]
            comp = next((c for c in components if c["pcb_component_id"] == comp_id), None)
            if not comp:
                continue
            
            rel_x = scale_val(port["x"] - comp["center"]["x"])
            rel_y = scale_val(port["y"] - comp["center"]["y"])
            port_map[port["source_port_id"]] = {
                "comp_id": comp_id,
                "rel_x": rel_x,
                "rel_y": rel_y
            }

        # Prepare nets data
        valid_nets = []
        for i, trace in enumerate(traces):
            connected_ports = trace.get("connected_source_port_ids", [])
            valid_ports = [sp_id for sp_id in connected_ports if sp_id in port_map]
            if valid_ports:
                valid_nets.append((i, valid_ports))
        print("Generating bookshelf files...")
        return self._generate_bookshelf_files(output_dir, design_name, components, board, port_map, valid_nets, norm_info)

    def to_bookshelf_schematic(self, circuit_json_path: str, output_dir: str, design_name: str = "design"):
        data = self._load_json(circuit_json_path)
        elements = self._extract_schematic_elements(data)
        components = elements["components"]
        ports = elements["ports"]
        traces = elements["traces"]

        # Schematic doesn't have a board, calculate a virtual one
        board = self._calculate_bounding_box(components)

        norm_info = self._get_normalization(board)
        scale_val = norm_info["scale_val"]

        # Map port_id to component and relative offset
        port_map = {}
        for port in ports:
            comp_id = port["schematic_component_id"]
            comp = next((c for c in components if c["schematic_component_id"] == comp_id), None)
            if not comp:
                continue
            
            rel_x = scale_val(port["center"]["x"] - comp["center"]["x"])
            rel_y = scale_val(port["center"]["y"] - comp["center"]["y"])
            port_map[port["source_port_id"]] = {
                "comp_id": comp_id,
                "rel_x": rel_x,
                "rel_y": rel_y
            }

        # Prepare nets data
        valid_nets = []
        for i, trace in enumerate(traces):
            connected_ports = trace.get("connected_source_port_ids", [])
            valid_ports = [sp_id for sp_id in connected_ports if sp_id in port_map]
            if valid_ports:
                valid_nets.append((i, valid_ports))

        return self._generate_bookshelf_files(output_dir, design_name, components, board, port_map, valid_nets, norm_info)

    def from_bookshelf_pcb(self, original_json_path: str, pl_path: str, output_path: str):
        data = self._load_json(original_json_path)
        new_positions = self._parse_pl_file(pl_path)
        
        elements = self._extract_pcb_elements(data)
        boards = elements["boards"]
        if not boards:
            print("[E] No pcb_board found in circuit.json")
            return
        
        norm_info = self._get_normalization(boards[0])
        self._apply_placement_updates(data, new_positions, norm_info)

        self._save_json(data, output_path)

    def from_bookshelf_schematic(self, original_json_path: str, pl_path: str, output_path: str):
        data = self._load_json(original_json_path)
        new_positions = self._parse_pl_file(pl_path)
        
        elements = self._extract_schematic_elements(data)
        components = elements["components"]
        
        board = self._calculate_bounding_box(components)
        norm_info = self._get_normalization(board)
        
        self._apply_placement_updates(data, new_positions, norm_info)

        self._save_json(data, output_path)

    def _save_json(self, data: Any, output_path: str):
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        print(f"[I] Saving updated JSON to {output_path}")
        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print("[I] Done.")

    def render_to_png(self, circuit_json_path: str, output_png_path: str):
        try:
            import cairocffi as cairo
        except ImportError:
            print("[E] cairocffi not found. Please install it to use rendering features.")
            return

        with open(circuit_json_path, 'r') as f:
            data = json.load(f)

        components = [obj for obj in data if obj.get("type") == "pcb_component"]
        boards = [obj for obj in data if obj.get("type") == "pcb_board"]

        if not boards:
            raise ValueError("No pcb_board found in circuit.json")
        board = boards[0]

        # Calculate boundaries
        xl = board["center"]["x"] - board["width"] / 2
        yl = board["center"]["y"] - board["height"] / 2
        xh = board["center"]["x"] + board["width"] / 2
        yh = board["center"]["y"] + board["height"] / 2

        if not board.get("width") or not board.get("height"):
            print("[E] Board dimensions are missing or zero. Cannot render.")
            return

        # Image setup
        width = 800
        height = int(width * (board["height"] / board["width"]))

        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        ctx = cairo.Context(surface)

        def norm_x(x): return (x - xl) / (xh - xl) * width
        def norm_y(y): return (1.0 - (y - yl) / (yh - yl)) * height

        # Draw board background
        ctx.set_source_rgb(0.95, 0.95, 0.95)
        ctx.rectangle(0, 0, width, height)
        ctx.fill()

        # Draw board border
        ctx.set_source_rgb(0, 0, 0)
        ctx.set_line_width(2)
        ctx.rectangle(0, 0, width, height)
        ctx.stroke()

        # Draw components
        for comp in components:
            c_xl = comp["center"]["x"] - comp["width"] / 2
            c_yl = comp["center"]["y"] - comp["height"] / 2
            c_xh = comp["center"]["x"] + comp["width"] / 2
            c_yh = comp["center"]["y"] + comp["height"] / 2

            px_xl = norm_x(c_xl)
            px_yh = norm_y(c_yh)
            px_w = (c_xh - c_xl) / (xh - xl) * width
            px_h = (c_yh - c_yl) / (yh - yl) * height

            ctx.set_source_rgba(0, 0, 1, 0.4)
            ctx.rectangle(px_xl, px_yh, px_w, px_h)
            ctx.fill_preserve()
            
            ctx.set_source_rgb(0, 0, 0.8)
            ctx.set_line_width(1)
            ctx.stroke()

        surface.write_to_png(output_png_path)
        print(f"[I] Rendered board to {output_png_path}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python converter.py to_bookshelf <json> <out_dir> [name]")
        print("       python converter.py from_bookshelf <orig_json> <pl_file> <out_json>")
        print("       python converter.py render <json> <out_png>")
        sys.exit(1)

    cmd = sys.argv[1].lstrip('-')
    conv = CircuitJSONConverter()
    if cmd in ["to_bookshelf_pcb", "to_bookshelf"]:
        name = sys.argv[4] if len(sys.argv) > 4 else "circuit"
        print("calling bookshelf converter...")
        conv.to_bookshelf_pcb(sys.argv[2], sys.argv[3], name)
    elif cmd == "to_bookshelf_schematic":
        name = sys.argv[4] if len(sys.argv) > 4 else "circuit"
        conv.to_bookshelf_schematic(sys.argv[2], sys.argv[3], name)
    elif cmd in ["from_bookshelf_pcb", "from_bookshelf"]:
        conv.from_bookshelf_pcb(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "from_bookshelf_schematic":
        conv.from_bookshelf_schematic(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "render":
        conv.render_to_png(sys.argv[2], sys.argv[3])
    else:
        print(f"[E] Unrecognized command: '{sys.argv[1]}'")
        print("Usage: python converter.py to_bookshelf_pcb <json> <out_dir> [name]")
        print("       python converter.py from_bookshelf_pcb <orig_json> <pl_file> <out_json>")
        sys.exit(1)
