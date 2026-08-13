---
name: circuitjson-bookshelf-converter
description: Converts Circuit JSON PCB and schematic designs into Bookshelf physical design format (.nodes, .nets, .pl, .scl, .aux) with courtyard keep-out boundary modeling, and back-annotates Cypress placement optimization results back into Circuit JSON. Trigger this skill whenever converting circuit.json files to Bookshelf format or back-annotating .pl / .gp.pl placement outputs into Circuit JSON.
---

# Circuit JSON <-> Bookshelf Converter Skill

This skill provides step-by-step guidance and CLI/Python tools for translating **Circuit JSON** designs into the **Bookshelf** format (`.aux`, `.nodes`, `.nets`, `.pl`, `.scl`) required by the Cypress / DREAMPlace placement engine, and back-annotating global placement results (`.gp.pl`) back into updated `circuit.json` files.

---

## Workflow Instructions

### 1. Forward Conversion (Circuit JSON $\longrightarrow$ Bookshelf PCB)

Converts a Circuit JSON file into a set of Bookshelf files using courtyard keep-out boundary extraction and coordinate normalization.

```bash
python3 bms_project/circuitjson_to_bookshelf_utils/matrix_converter.py to_bookshelf_pcb <circuit_json_path> <output_dir> [design_name]
```

**Example:**
```bash
python3 bms_project/circuitjson_to_bookshelf_utils/matrix_converter.py to_bookshelf_pcb bms_project/power_circuit/circuit.json /tmp/bookshelf_out power_circuit
```

#### What happens during conversion:
1. **Courtyard Keep-out Extraction**: Un-rotates all courtyard geometries (`pcb_courtyard_rect`, `pcb_courtyard_outline`, `pcb_courtyard_circle`) and pads (`pcb_smtpad`, `pcb_plated_hole`) into the component's unrotated reference frame ($\theta = 0^\circ$).
2. **Courtyard Center Offset Recalibration**: Computes any offset ($\Delta \mathbf{c}$) between the component origin and its courtyard bounding box center, updating pin relative offsets in `.nets` accordingly.
3. **Generated Artifacts in `<output_dir>`**:
   - `<design_name>.nodes`: Scaled node sizes $(W, H)$ based on courtyard keep-outs.
   - `<design_name>.nets`: Net degrees and pin relative offsets in database units ($\mu\text{m}$).
   - `<design_name>.pl`: Initial bottom-left placement coordinates and orientations (`N`, `W`, `S`, `E`).
   - `<design_name>.scl`: Core row placement grid definition derived from `pcb_board`.
   - `<design_name>.aux`: Entry point file referencing `.nodes`, `.nets`, `.pl`, and `.scl`.

---

### 2. Back-Annotation (Bookshelf Placement $\longrightarrow$ Circuit JSON PCB)

After Cypress completes global placement and outputs an updated placement file (`<design_name>.gp.pl` or `<design_name>.pl`), back-annotate the updated positions into Circuit JSON.

```bash
python3 bms_project/circuitjson_to_bookshelf_utils/matrix_converter.py from_bookshelf_pcb <original_json_path> <pl_file_path> <output_json_path>
```

**Example:**
```bash
python3 bms_project/circuitjson_to_bookshelf_utils/matrix_converter.py from_bookshelf_pcb bms_project/power_circuit/circuit.json /tmp/bookshelf_out/power_circuit.gp.pl /tmp/updated_circuit.json
```

#### What happens during back-annotation:
1. Inverse matrix transformation converts Bookshelf placement coordinates back to effective world bounding box centers.
2. Un-shifts local courtyard center offsets to recover nominal component centers (`pcb_component.center`).
3. Recursively applies the displacement shift $(\Delta x, \Delta y)$ to all child elements (`pcb_smtpad`, `pcb_courtyard_*`, `pcb_silkscreen_*`, `pcb_port`, `cad_component`).

---

### 3. Schematic Conversion & Back-Annotation

For schematic domain placement:

```bash
# Forward Schematic Conversion
python3 bms_project/circuitjson_to_bookshelf_utils/matrix_converter.py to_bookshelf_schematic <circuit_json_path> <output_dir> [design_name]

# Reverse Schematic Back-Annotation
python3 bms_project/circuitjson_to_bookshelf_utils/matrix_converter.py from_bookshelf_schematic <original_json_path> <pl_file_path> <output_json_path>
```

---

### 4. Board Preview Rendering

Generates a 2D PNG visualization of component layout boundaries against the PCB board outline.

```bash
python3 bms_project/circuitjson_to_bookshelf_utils/matrix_converter.py render <circuit_json_path> <output_png_path>
```

---

## Python API Usage

To integrate the converter directly inside Python automation flows or custom Cypress pipelines:

```python
from bms_project.circuitjson_to_bookshelf_utils.matrix_converter import CircuitJSONMatrixConverter

# Initialize converter with scale=1000.0 (mm to um)
converter = CircuitJSONMatrixConverter(scale=1000.0)

# 1. Convert Circuit JSON to Bookshelf
aux_file_path = converter.to_bookshelf_pcb(
    circuit_json_path="bms_project/power_circuit/circuit.json",
    output_dir="/tmp/bookshelf_out",
    design_name="power_circuit"
)
print(f"Bookshelf aux file generated: {aux_file_path}")

# ... Run Cypress Placement Engine (Placer.py) ...

# 2. Back-annotate placement output back into Circuit JSON
converter.from_bookshelf_pcb(
    original_json_path="bms_project/power_circuit/circuit.json",
    pl_path="/tmp/bookshelf_out/power_circuit.gp.pl",
    output_path="/tmp/updated_circuit.json"
)
print("Circuit JSON successfully updated.")
```

---

## Validation & Verification Checklist

1. **Verify Board Existence**: Confirm the input `circuit.json` contains a `pcb_board` object with valid `width` and `height`.
2. **Inspect Bounding Box Dimensions**: Check `<design_name>.nodes` to verify that large components (e.g. multi-pin ICs or connectors) reflect courtyard keep-out boundaries rather than underestimated nominal body sizes.
3. **Verify Placement Coordinates**: Inspect `<design_name>.pl` to confirm all initial component bottom-left coordinates are non-negative integer database units within board grid range $[0, S \cdot W_{\text{board}}]$.
4. **DRC Overlap Inspection**: Run `python3 scripts/analyze_circuit.py <output_json_path>` after back-annotation to verify courtyard overlap errors are resolved.
