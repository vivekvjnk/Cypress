---
name: circuit-json-analysis
description: Analyzes Circuit JSON files for structural component relationships, domain mappings (source, schematic, pcb, cad), and geometric layout DRC violations (courtyard overlaps, solder paste misalignments, pad clearances). Trigger this skill whenever analyzing a circuit.json file, inspecting PCB placement, or performing design rule checks on Circuit JSON data.
---

# Circuit JSON Analysis Skill

This skill provides step-by-step guidance and deterministic tooling for inspecting, validating, and performing Design Rule Checks (DRC) on `circuit.json` files.

## Workflow Instructions

### 1. Run Automated DRC & Structure Analysis
Always begin by running the bundled Python analysis script to generate a structured diagnostic report.

```bash
python3 scripts/analyze_circuit.py path/to/circuit.json
```

The script will output:
- **Summary**: Counts of element types across domains (`source_`, `schematic_`, `pcb_`, `cad_`).
- **Component Mapping**: Extracted relationships linking `source_component` to `pcb_component`.
- **Overlap Issues**: Geometric overlaps in courtyards (`pcb_courtyard_rect`) and solder paste stencil layers (`pcb_solder_paste`).
- **DRC Warnings & Errors**: Pre-existing warning and error objects within the Circuit JSON.

### 2. Inspect Foreign Key Relationships
If manual inspection of component hierarchy is required, refer to `REFERENCE.md` (`cat REFERENCE.md`) for detailed domain schema and relational ID mapping rules.

Verify that for every logical component (`source_component_id`):
1. **Source Domain**: Associated `source_port` items reference the `source_component_id`.
2. **PCB Domain**: The corresponding `pcb_component` shares `source_component_id`. Sub-elements (`pcb_smtpad`, `pcb_solder_paste`, `pcb_silkscreen_*`, `pcb_courtyard_*`) share the `pcb_component_id`.
3. **CAD Domain**: The `cad_component` references both `pcb_component_id` and `source_component_id`.

### 3. Diagnose Layout & Overlap Violations
When checking PCB layout issues:
- **Courtyard Overlaps**: Indicates physical component collisions on the board.
- **Solder Paste Overlaps**: Often indicates unapplied coordinate transformation matrices (where child paste elements remain at local origin `(0,0)` instead of component center `(x,y)`).
- **Unconnected Pins**: Look for `source_pin_missing_trace_warning` objects in the JSON payload.
