# Component Boundary & Courtyard Keep-Out Transformation Modeling

## 1. Executive Summary & Problem Context

In Cypress and VLSI physical design tools (e.g., DREAMPlace / Bookshelf format), component placement optimization treats components as 2D rigid rectangular blocks. During global placement, the placer optimizes continuous $(x, y)$ position coordinates and discrete orientation angles ($0^\circ, 90^\circ, 180^\circ, 270^\circ$) to minimize total wirelength while enforcing density limits to prevent component overlap.

Previously, the Circuit JSON to Bookshelf converter (`bms_project/circuitjson_to_bookshelf_utils/matrix_converter.py`) extracted component dimensions directly from `pcb_component.width` and `pcb_component.height`. However, these fields store only the **nominal component physical body size**, ignoring soldering clearances, mechanical tolerances, and pick-and-place margins.

In standard PCB CAD design (IPC-7351), the **Courtyard** defines the true physical **keep-out geometry** surrounding a component. Relying on nominal body dimensions causes Cypress to place components too close together, resulting in severe physical courtyard collisions (`pcb_courtyard_overlap_error`) when back-annotated.

This document details the empirical analysis of courtyard geometries in Circuit JSON (`bms_project/power_circuit/circuit.json`), formulates the mathematical transformation required to map arbitrary keep-out geometries into Cypress rectangular nodes, and evaluates the architectural approaches for component boundary modeling.

---

## 2. Empirical Analysis of Circuit JSON Keep-Out Geometries

Analysis of `bms_project/power_circuit/circuit.json` (178 `pcb_component` instances) reveals that keep-out boundaries are represented across three distinct courtyard object types:

### 2.1 Courtyard Object Taxonomy in Circuit JSON

1. **`pcb_courtyard_rect`** (131 occurrences)
   - Fields: `center` $\{x, y\}$, `width`, `height`, `ccw_rotation`, `layer`.
   - Represents rectangular courtyard keep-outs specified relative to local or world axes.

2. **`pcb_courtyard_outline`** (57 occurrences)
   - Fields: `outline` (list of 2D vertex points $[(x_1, y_1), (x_2, y_2), \dots]$), `layer`.
   - 43 occurrences are closed 5-vertex polygons (closed 4-sided rectangles where vertex 5 equals vertex 1).
   - 14 occurrences are multi-segment line paths forming complex non-rectangular or notched boundaries.

3. **`pcb_courtyard_circle`** (3 occurrences)
   - Fields: `center` $\{x, y\}$, `radius`, `layer`.
   - Represents circular keep-outs (e.g., radial electrolytic capacitors, mounting holes).

### 2.2 Discrepancy: Nominal Body vs. Courtyard Keep-Out

Comparing `pcb_component` body dimensions against the actual courtyard keep-out bounding boxes highlights why nominal dimensions fail during placement:

| Component ID | Nominal `pcb_component` (W x H) | Courtyard Keep-Out Bounding Box | Implication for Global Placement |
| :--- | :--- | :--- | :--- |
| `pcb_component_0` | $13.00 \times 13.00 \text{ mm}$ | $13.23 \times 13.76 \text{ mm}$ | Placer underestimates required area by ~5% |
| `pcb_component_3` | $2.45 \times 0.95 \text{ mm}$ | $2.96 \times 1.46 \text{ mm}$ | Placer underestimates height by ~53% |
| `pcb_component_141` | **$1.60 \times 8.90 \text{ mm}$** | **$7.10 \times 9.40 \text{ mm}$** | **Placer underestimates width by over 340%!** |

In `pcb_component_141`, using nominal dimensions causes Cypress to allow other components to be placed within $1.6 \text{ mm}$ of its center, severely violating its $7.1 \text{ mm}$ wide courtyard boundary.

---

## 3. Coordinate System & Frame Un-Rotation Mechanics

### 3.1 World Coordinates in Circuit JSON
Courtyard vertex coordinates (`pcb_courtyard_outline.outline`), rectangle centers (`pcb_courtyard_rect.center`), and circle centers (`pcb_courtyard_circle.center`) in Circuit JSON are stored in **absolute world coordinates** on the board. They reflect the component's current placed position $\mathbf{C}_{\text{world}} = [x_c, y_c]^T$ and current rotation angle $\theta$.

### 3.2 Reference Local Frame ($0^\circ$ / Orientation 'N') Requirement
Bookshelf format (`.nodes`) requires fixed component node dimensions $(W_{\text{ref}}, H_{\text{ref}})$ in the unrotated reference frame ($\theta = 0^\circ$).

To derive reference dimensions from world courtyard geometry, every courtyard vertex or shape point $\mathbf{P}_{\text{world}} = [x_w, y_w]^T$ must be transformed back to the component's local reference frame centered at $\mathbf{C}_{\text{world}}$:

$$\mathbf{P}_{\text{local}} = \mathbf{R}_{-\theta} \cdot (\mathbf{P}_{\text{world}} - \mathbf{C}_{\text{world}})$$

where $\mathbf{R}_{-\theta}$ is the inverse 2D rotation matrix:

$$\mathbf{R}_{-\theta} = \begin{bmatrix} \cos(-\theta) & -\sin(-\theta) \\ \sin(-\theta) & \cos(-\theta) \end{bmatrix} = \begin{bmatrix} \cos\theta & \sin\theta \\ -\sin\theta & \cos\theta \end{bmatrix}$$

---

## 4. Conceptualization of Boundary Transformation Approaches

Three architectural approaches were evaluated to model non-rectangular or multi-shape keep-out geometries into Cypress's rectangular domain:

```
+-----------------------------------------------------------------------------------+
|                                 Circuit JSON                                      |
|  [pcb_courtyard_rect]   [pcb_courtyard_outline]   [pcb_courtyard_circle]  [pads]  |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
                      +--------------------------------------+
                      |  Inverse Rotation: R_{-theta}        |
                      |  Map to Local Ref Frame (theta = 0)  |
                      +--------------------------------------+
                                         |
            +----------------------------+----------------------------+
            |                                                         |
            v                                                         v
  [Approach 1: Local AABB]                                [Approach 2: Hybrid Union]
  - Min/Max bounds across all courtyards                  - Courtyard BBox U Pad BBox
  - Local Center Shift Recalibration                      - Safety Clearance Margin
            |                                                         |
            +----------------------------+----------------------------+
                                         |
                                         v
                      +--------------------------------------+
                      |    Cypress Bookshelf Representation   |
                      |    - .nodes: (W_ref, H_ref)          |
                      |    - .nets: Recalibrated Pin Offsets |
                      +--------------------------------------+
```

---

### Approach 1: Unrotated Local Axis-Aligned Bounding Box (Local AABB) — **[Recommended Standard]**

#### Method Formulation
1. **Gather Keep-Out Geometry**: For a `pcb_component`, collect all associated `pcb_courtyard_rect`, `pcb_courtyard_outline`, and `pcb_courtyard_circle` elements.
2. **Transform Vertices to Reference Frame**:
   - For `pcb_courtyard_outline`: Un-rotate each point $\mathbf{p}_i \in \text{outline}$ using $\mathbf{R}_{-\theta}(\mathbf{p}_i - \mathbf{C}_{\text{world}})$.
   - For `pcb_courtyard_rect`: Un-rotate rectangle center $\mathbf{c}_{\text{rect}}$, calculate its local corners using local width/height and relative angle $\theta_{\text{rect}} - \theta$.
   - For `pcb_courtyard_circle`: Un-rotate center $\mathbf{c}_{\text{circle}}$, extend min/max extents by radius $\pm r$.
3. **Compute Extents**:
   $$x_{\min} = \min(x_{\text{local}}), \quad x_{\max} = \max(x_{\text{local}})$$
   $$y_{\min} = \min(y_{\text{local}}), \quad y_{\max} = \max(y_{\text{local}})$$
4. **Derive Reference Node Size**:
   $$W_{\text{ref}} = x_{\max} - x_{\min}, \quad H_{\text{ref}} = y_{\max} - y_{\min}$$
5. **Local Courtyard Center Offset Recalibration**:
   If the courtyard bounding box center $\mathbf{C}_{\text{courtyard\_local}} = \left[ \frac{x_{\min} + x_{\max}}{2}, \frac{y_{\min} + y_{\max}}{2} \right]^T \neq \mathbf{0}$, the courtyard is asymmetric relative to the component origin.
   - Adjust net pin relative offsets ($\mathbf{p}_{\text{rel}}$) in `.nets`:
     $$\mathbf{p}_{\text{rel\_adjusted}} = \mathbf{p}_{\text{rel\_original}} - \mathbf{C}_{\text{courtyard\_local}}$$

#### Evaluation
- **Pros**: Guaranteed zero physical overlap during Cypress placement; mathematically exact for all standard step rotations ($0^\circ, 90^\circ, 180^\circ, 270^\circ$); fully compatible with Bookshelf format.
- **Cons**: Slightly overestimates area for non-convex (L-shaped) footprints, but safe and conservative.

---

### Approach 2: Courtyard + Pad Clearance Envelope Union

#### Method Formulation
1. Compute the local unrotated bounding box of all courtyard elements ($B_{\text{courtyard}}$).
2. Compute the local unrotated bounding box of all SMT pads (`pcb_smtpad`, `pcb_plated_hole`) ($B_{\text{pads}}$).
3. Compute the envelope union $B_{\text{union}} = B_{\text{courtyard}} \cup B_{\text{pads}}$.
4. Add an optional safety clearance margin $\delta_{\text{clearance}}$:
   $$W_{\text{ref}} = \max(W_{\text{courtyard}}, W_{\text{pads}}) + 2 \cdot \delta_{\text{clearance}}$$
   $$H_{\text{ref}} = \max(H_{\text{courtyard}}, H_{\text{pads}}) + 2 \cdot \delta_{\text{clearance}}$$

#### Evaluation
- **Pros**: Highly robust against incomplete, missing, or malformed courtyard definitions in user footprints.
- **Cons**: Requires additional parameter tuning ($\delta_{\text{clearance}}$) to avoid artificial board over-crowding.

---

### Approach 3: Multi-Tile Sub-Rectangle Polygon Decomposition

#### Method Formulation
1. For complex L-shaped or T-shaped courtyard outlines, apply polygon decomposition (e.g., ear clipping or horizontal trapezoidal decomposition) into $K$ non-overlapping sub-rectangles $R_1, R_2, \dots, R_K$.
2. Model each sub-rectangle $R_k$ as an independent Cypress node in `.nodes`.
3. Enforce rigid-body coupling between sub-nodes using high-weight pseudo-nets or fixed offset penalty functions in `NonLinearPlace.py`.

#### Evaluation
- **Pros**: Allows smaller components to nest inside the cutout corners of L-shaped macro components.
- **Cons**: Substantially increases problem dimension and optimization complexity; introduces potential numerical instability during gradient descent in Cypress.

---

## 5. Architectural Data Pipeline & Integration Workflow

The recommended data pipeline architecture for transforming Circuit JSON courtyard keep-outs into Bookshelf nodes and back-annotating placement results is structured as follows:

```
[Circuit JSON File]
       |
       v
1. Extract Component World Position (C_world, theta) & Courtyard Geometries
       |
       v
2. Un-rotate Courtyards to Reference Frame (theta = 0) via R_{-theta}
       |
       v
3. Calculate Reference Bounding Box (W_ref, H_ref) & Center Shift (Delta C)
       |
       v
4. Re-calibrate Pin Relative Offsets in .nets (P_rel_new = P_rel - Delta C)
       |
       v
5. Generate Bookshelf Input (.nodes, .nets, .pl, .scl, .aux)
       |
       v
[Cypress Global Placement Engine (Placer.py)]
       |
       v
6. Extract Optimized Positions (X_new, Y_new, theta_new) from .gp.pl
       |
       v
7. Back-Annotate Position Shifts & Rotations Recursively to Circuit JSON
```

### Back-Annotation Displacement Transformation
When Cypress outputs an updated placement $(X_{\text{BS}}, Y_{\text{BS}})$ and orientation $\theta_{\text{new}}$:

1. Map Bookshelf lower-left origin back to world center coordinate $\mathbf{C}_{\text{world, new}}$.
2. Compute the translation vector $\Delta \mathbf{T} = \mathbf{C}_{\text{world, new}} - \mathbf{C}_{\text{world, old}}$ and rotation shift $\Delta \theta = \theta_{\text{new}} - \theta_{\text{old}}$.
3. Recursively transform all child geometry elements (`pcb_smtpad`, `pcb_courtyard_*`, `pcb_silkscreen_*`, `pcb_plated_hole`):
   $$\mathbf{P}_{\text{child, new}} = \mathbf{C}_{\text{world, new}} + \mathbf{R}_{\Delta \theta} \cdot (\mathbf{P}_{\text{child, old}} - \mathbf{C}_{\text{world, old}})$$

---

## 6. Conclusion & Recommendations

1. **Keep-Out Truth**: Courtyard objects (`pcb_courtyard_rect`, `pcb_courtyard_outline`, `pcb_courtyard_circle`) represent the true physical keep-out boundary in Circuit JSON and must replace direct usage of `pcb_component.width`/`height`.
2. **Standard Bounding Model**: **Approach 1 (Unrotated Local AABB)** is recommended as the core transformation algorithm due to its mathematical simplicity, zero DRC overlap guarantee, and seamless integration with Bookshelf/Cypress data formats.
3. **Fallback Protection**: Implement **Approach 2 (Hybrid Union)** as a fallback for components lacking explicit courtyard objects.
