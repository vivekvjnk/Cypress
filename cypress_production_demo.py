import os
import shutil
from cypress.utils.ir import load_pcb_from_yaml
from cypress.utils.bookshelf import BookshelfExporter
from cypress.engine import CypressEngine

def run_production_flow(ir_yaml_path: str, output_dir: str):
    """
    Demonstrates a hardened production flow:
    1. Load high-level IR
    2. Export to optimized Bookshelf
    3. Execute GPU-accelerated placement
    4. Retrieve final coordinates
    """
    print(f"--- Starting Production Flow for {ir_yaml_path} ---")
    
    # 1. Load Design
    pcb = load_pcb_from_yaml(ir_yaml_path)
    
    # 2. Prepare Bookshelf (Sandbox environment)
    sandbox_dir = os.path.join(output_dir, "sandbox")
    exporter = BookshelfExporter(sandbox_dir, pcb.name)
    aux_file = exporter.export(pcb)
    
    # 3. Initialize and Run Engine
    engine = CypressEngine({
        "result_dir": os.path.join(output_dir, "results"),
        "plot_flag": 1,
        "enable_rotation": 1,
        "net_crossing_flag": 1
    })
    
    ppa = engine.run_placement(aux_file)
    print(f"Placement Complete. PPA: {ppa}")
    
    # 4. Extract Final Layout
    final_layout = engine.get_final_positions()
    print(f"Extracted {len(final_layout)} component positions.")
    
    # Clean up sandbox (optional)
    # shutil.rmtree(sandbox_dir)
    print("--- Flow Finished Successfully ---")

if __name__ == "__main__":
    # Example usage (assuming small-1 exists in ir/)
    example_ir = "pcb-util/ir/small-1.yaml"
    if os.path.exists(example_ir):
        run_production_flow(example_ir, "outputs/prod_demo")
    else:
        print(f"Example IR not found at {example_ir}. Please ensure conversion is run first.")
