import os
import sys
import logging
import json
import torch
from typing import Dict, Any, Optional

# Add root to sys.path to allow imports from dreamplace
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root_dir not in sys.path:
    sys.path.append(root_dir)

from dreamplace.Params import Params
from dreamplace.Placer import PlacementEngine
from cypress.models.pcb import PCB

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("CypressEngine")

class CypressEngine:
    def __init__(self, config_overrides: Optional[Dict[str, Any]] = None):
        """
        Initializes the Cypress placement engine.
        :param config_overrides: Dictionary of parameters to override from dreamplace/params.json
        """
        self.params = Params()
        if config_overrides:
            self.params.update(config_overrides)
        
        self.engine: Optional[PlacementEngine] = None

    def load_design(self, pcb: PCB):
        """
        Prepares the internal database from a PCB object.
        Optimized to skip the Bookshelf file-system hop where possible,
        though DREAMPlace's core C++ Database currently depends on file-reading.
        For now, this helper will handle the temporary serialization.
        """
        logger.info(f"Loading design: {pcb.name}")
        # TODO: Implement direct memory-to-C++ injection to avoid disk I/O
        # For hardening, we'll use a secure temporary directory
        pass

    def run_placement(self, aux_file: str) -> Dict[str, Any]:
        """
        Runs the placement flow.
        :param aux_file: Path to the .aux file defining the design.
        :return: PPA metrics (Wirelength, Congestion, etc.)
        """
        self.params.aux_input = aux_file
        self.engine = PlacementEngine(self.params.toJson())
        
        logger.info("Starting placement engine...")
        ppa_results = self.engine.run()
        
        return ppa_results

    def get_final_positions(self) -> Dict[str, Dict[str, float]]:
        """
        Extracts final component positions from the engine.
        """
        if not self.engine or not self.engine.placedb:
            raise RuntimeError("Engine has not been run.")
        
        db = self.engine.placedb
        positions = {}
        for i in range(db.num_physical_nodes):
            name = db.node_names[i]
            positions[name] = {
                "x": float(db.node_x[i]),
                "y": float(db.node_y[i]),
                "orient": db.node_orients[i]
            }
        return positions

if __name__ == "__main__":
    # Quick test setup
    engine = CypressEngine({
        "gpu": 1 if torch.cuda.is_available() else 0,
        "plot_flag": 0,
        "result_dir": "outputs/harden_test"
    })
    print("Engine initialized successfully.")
