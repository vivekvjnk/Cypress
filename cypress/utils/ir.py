import yaml
from cypress.models.pcb import PCB

def load_pcb_from_yaml(path: str) -> PCB:
    with open(path, "r") as f:
        data = yaml.safe_load(f)
    
    # Simple mapping from old IR to new model
    # Note: The old IR format in pcb.py (pcb-util) is slightly different but compatible
    return PCB.from_dict({
        "name": data.get("name", "unnamed"),
        "x_range": data["x_range"],
        "y_range": data["y_range"],
        "components": data["components"],
        "nets": data["nets"]
    })
