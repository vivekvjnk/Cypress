# Circuit JSON to Bookshelf Matrix Transformation Derivation

## 1. Overview & Mathematical Formulation

This document details the mathematical transformation between the **Circuit JSON** PCB representation and the VLSI **Bookshelf** format (`.aux`, `.nodes`, `.nets`, `.pl`, `.scl`) used by Cypress / DREAMPlace.

The translation handled in `circuitjson_to_bookshelf_utils/matrix_converter.py` maps continuous 2D CAD coordinates in millimeters ($\text{mm}$) into discrete placement grid coordinates in database units ($\mu\text{m}$). This transformation is a 2D affine map (scaling, translation, un-rotation, and origin shift) that can be fully expressed using homogeneous matrix operations.

Under **Approach 1 (Unrotated Local Courtyard AABB)**, component dimensions $(W_i, H_i)$ and placement bounding boxes in Bookshelf are derived from the **unrotated courtyard keep-out boundary** (`pcb_courtyard_rect`, `pcb_courtyard_outline`, `pcb_courtyard_circle`) and pads (`pcb_smtpad`, `pcb_plated_hole`), rather than nominal component body dimensions.

---

## 2. Coordinate Systems & Variables

### Circuit JSON Coordinate System
* **Board Dimensions**: Width $W_{\text{board}}$, Height $H_{\text{board}}$, centered at $(x_{\text{center\_board}}, y_{\text{center\_board}})$.
* **Board Bottom-Left Corner**:
  $$x_{\text{min\_board}} = x_{\text{center\_board}} - \frac{W_{\text{board}}}{2}$$
  $$y_{\text{min\_board}} = y_{\text{center\_board}} - \frac{H_{\text{board}}}{2}$$
* **Scale Factor**: $S$ (default $S = 1000.0$ to convert $\text{mm} \to \mu\text{m}$).
* **Component $i$**:
  * Nominal center coordinate in world space: $\mathbf{c}_i = [x_{c,i}, y_{c,i}]^T$
  * Placement rotation angle: $\theta_i$
* **Unrotated Courtyard Keep-Out Geometry for Component $i$**:
  * Unrotated courtyard reference width: $w_i^{\text{cy}}$
  * Unrotated courtyard reference height: $h_i^{\text{cy}}$
  * Local courtyard bounding box center offset relative to component center: $\Delta \mathbf{c}_i = [\Delta x_{c,i}, \Delta y_{c,i}]^T$
* **Pin/Port $k$**: Absolute world coordinate $\mathbf{p}_k = [x_{\text{pin}, k}, y_{\text{pin}, k}]^T$.

### Bookshelf Coordinate System
* **Grid Origin $(0, 0)$**: Placed at the **bottom-left corner** of the board boundary.
* **Component $i$ (`.nodes`)**: Bounding box size specified by integer scaled courtyard width and height $(W_i, H_i) = (S \cdot w_i^{\text{cy}}, S \cdot h_i^{\text{cy}})$.
* **Component $i$ (`.pl`)**: Specified by the **bottom-left corner** of its courtyard bounding box $\mathbf{b}_i = [x_{\text{bl},i}, y_{\text{bl},i}]^T$.
* **Pin/Port $k$ (`.nets`)**: Specified as a relative offset $[\Delta x_k, \Delta y_k]^T$ from the courtyard bounding box center in reference orientation ($\theta_i = 0^\circ$).

---

## 3. Un-rotation & Courtyard Keep-Out Bounding Box Extraction

### 3.1 Un-rotation Matrix ($\mathbf{R}_{-\theta_i}$)

Courtyard geometry points $\mathbf{p}_{\text{world}} = [x_w, y_w]^T$ stored in Circuit JSON are in absolute world coordinates. To extract reference dimensions ($w_i^{\text{cy}}, h_i^{\text{cy}}$), all courtyard points are transformed back into the component's reference local frame ($\theta_i = 0^\circ$):

$$\mathbf{p}_{\text{local}} = \mathbf{R}_{-\theta_i} \cdot (\mathbf{p}_{\text{world}} - \mathbf{c}_i)$$

where $\mathbf{R}_{-\theta_i}$ is the 2D rotation matrix:

$$\mathbf{R}_{-\theta_i} = \begin{bmatrix} \cos\theta_i & \sin\theta_i \\ -\sin\theta_i & \cos\theta_i \end{bmatrix}$$

### 3.2 Bounding Box Extents & Local Center Shift

Taking the minimum and maximum extents of all local courtyard points:
$$x_{\min} = \min(x_{\text{local}}), \quad x_{\max} = \max(x_{\text{local}})$$
$$y_{\min} = \min(y_{\text{local}}), \quad y_{\max} = \max(y_{\text{local}})$$

- **Reference Courtyard Width & Height**:
  $$w_i^{\text{cy}} = x_{\max} - x_{\min}, \quad h_i^{\text{cy}} = y_{\max} - y_{\min}$$

- **Local Courtyard Bounding Box Center Shift**:
  $$\Delta \mathbf{c}_i = \begin{bmatrix} \Delta x_{c,i} \\ \Delta y_{c,i} \end{bmatrix} = \begin{bmatrix} \frac{x_{\min} + x_{\max}}{2} \\ \frac{y_{\min} + y_{\max}}{2} \end{bmatrix}$$

### 3.3 Effective World Bounding Box Center ($\mathbf{c}_{i, \text{eff}}$)

In world space at rotation angle $\theta_i$, the effective center of the courtyard bounding box is:

$$\mathbf{c}_{i, \text{eff}} = \begin{bmatrix} x_{c,i, \text{eff}} \\ y_{c,i, \text{eff}} \end{bmatrix} = \mathbf{c}_i + \mathbf{R}_{\theta_i} \Delta \mathbf{c}_i = \begin{bmatrix} x_{c,i} \\ y_{c,i} \end{bmatrix} + \begin{bmatrix} \cos\theta_i & -\sin\theta_i \\ \sin\theta_i & \cos\theta_i \end{bmatrix} \begin{bmatrix} \Delta x_{c,i} \\ \Delta y_{c,i} \end{bmatrix}$$

---

## 4. Forward Transformation: Circuit JSON $\longrightarrow$ Bookshelf

### 4.1 Board Normalization Matrix ($\mathbf{T}_{\text{board}}$)

To map any point $\mathbf{x} = [x, y]^T$ on the board from Circuit JSON coordinates to Bookshelf board coordinates (origin at bottom-left, scaled by $S$):

$$\begin{bmatrix} x^{\text{BS}} \\ y^{\text{BS}} \\ 1 \end{bmatrix} = \mathbf{T}_{\text{board}} \begin{bmatrix} x^{\text{JSON}} \\ y^{\text{JSON}} \\ 1 \end{bmatrix}$$

$$\mathbf{T}_{\text{board}} = \begin{bmatrix} 
S & 0 & -S \cdot x_{\text{min\_board}} \\ 
0 & S & -S \cdot y_{\text{min\_board}} \\ 
0 & 0 & 1 
\end{bmatrix}$$

---

### 4.2 5D State Vector Transformation Matrix ($\mathbf{M}_{\text{JSON} \to \text{BS}}$)

For component $i$, Bookshelf requires:
- Bottom-left position of courtyard bounding box: $x_{\text{bl}, i} = S \left(x_{c, i, \text{eff}} - \frac{w_i^{\text{cy}}}{2} - x_{\text{min\_board}}\right)$
- Bottom-left position of courtyard bounding box: $y_{\text{bl}, i} = S \left(y_{c, i, \text{eff}} - \frac{h_i^{\text{cy}}}{2} - y_{\text{min\_board}}\right)$
- Scaled node size: $W_i = S \cdot w_i^{\text{cy}}, \quad H_i = S \cdot h_i^{\text{cy}}$

Operating on the 5D effective component state vector:

$$\mathbf{v}_i^{\text{BS}} = \mathbf{M}_{\text{JSON} \to \text{BS}} \; \mathbf{v}_{i, \text{eff}}^{\text{JSON}}$$

Where:
$$\mathbf{v}_{i, \text{eff}}^{\text{JSON}} = \begin{bmatrix} x_{c,i,\text{eff}} \\ y_{c,i,\text{eff}} \\ w_i^{\text{cy}} \\ h_i^{\text{cy}} \\ 1 \end{bmatrix}, \quad \mathbf{v}_i^{\text{BS}} = \begin{bmatrix} x_{\text{bl},i} \\ y_{\text{bl},i} \\ W_i \\ H_i \\ 1 \end{bmatrix}$$

$$\mathbf{M}_{\text{JSON} \to \text{BS}} = \begin{bmatrix} 
S & 0 & -\frac{S}{2} & 0 & -S \cdot x_{\text{min\_board}} \\ 
0 & S & 0 & -\frac{S}{2} & -S \cdot y_{\text{min\_board}} \\ 
0 & 0 & S & 0 & 0 \\ 
0 & 0 & 0 & S & 0 \\ 
0 & 0 & 0 & 0 & 1 
\end{bmatrix}$$

---

## 5. Reverse Transformation (Back-Annotation): Bookshelf $\longrightarrow$ Circuit JSON

After global placement completes, updated bottom-left coordinates $(x_{\text{bl}}^{\text{new}}, y_{\text{bl}}^{\text{new}})$ are output in `<design>.gp.pl`.

### 5.1 Inverse Matrix Transformation

$$\mathbf{v}_{i, \text{eff}}^{\text{JSON, new}} = \mathbf{M}_{\text{BS} \to \text{JSON}} \; \mathbf{v}_i^{\text{BS, new}}$$

$$\mathbf{M}_{\text{BS} \to \text{JSON}} = \begin{bmatrix} 
\frac{1}{S} & 0 & \frac{1}{2S} & 0 & x_{\text{min\_board}} \\ 
0 & \frac{1}{S} & 0 & \frac{1}{2S} & y_{\text{min\_board}} \\ 
0 & 0 & \frac{1}{S} & 0 & 0 \\ 
0 & 0 & 0 & \frac{1}{S} & 0 \\ 
0 & 0 & 0 & 0 & 1 
\end{bmatrix}$$

This yields the new effective world center of the courtyard bounding box:
$$x_{c, i, \text{eff}}^{\text{new}} = \frac{x_{\text{bl}, i}^{\text{new}}}{S} + \frac{w_i^{\text{cy}}}{2} + x_{\text{min\_board}}$$
$$y_{c, i, \text{eff}}^{\text{new}} = \frac{y_{\text{bl}, i}^{\text{new}}}{S} + \frac{h_i^{\text{cy}}}{2} + y_{\text{min\_board}}$$

### 5.2 Deriving Nominal Component Center & World Displacement Shift

To find the new nominal component center $\mathbf{c}_i^{\text{new}}$:

$$\mathbf{c}_i^{\text{new}} = \begin{bmatrix} x_{c,i}^{\text{new}} \\ y_{c,i}^{\text{new}} \end{bmatrix} = \mathbf{c}_{i, \text{eff}}^{\text{new}} - \mathbf{R}_{\theta_i} \Delta \mathbf{c}_i$$

The component world displacement vector $\Delta \mathbf{d}_i$ is:

$$\Delta \mathbf{d}_i = \begin{bmatrix} \Delta x_i \\ \Delta y_i \end{bmatrix} = \mathbf{c}_i^{\text{new}} - \mathbf{c}_i^{\text{old}}$$

The component nominal center `pcb_component.center` is updated to $\mathbf{c}_i^{\text{new}}$, and all associated child elements (pads, ports, silkscreen paths, solder paste) are shifted by $\Delta \mathbf{d}_i$.

---

## 6. Auxiliary Transformations

### 6.1 Pin/Port Relative Offset Matrix ($\mathbf{M}_{\text{pin}}$)
In `.nets`, pin offsets must be relative to the courtyard bounding box center in reference orientation ($\theta_i = 0^\circ$).

For pin $k$ with world coordinate $\mathbf{p}_k = [x_{\text{pin}}, y_{\text{pin}}]^T$:

$$\begin{bmatrix} \Delta x_k \\ \Delta y_k \end{bmatrix} = S \cdot \left( \mathbf{R}_{-\theta_i} (\mathbf{p}_k - \mathbf{c}_i) - \Delta \mathbf{c}_i \right)$$

### 6.2 Component Displacement & Child Element Shift Matrix ($\mathbf{T}_{\Delta}$)
When component $i$ is moved by global placement, its child elements are shifted via translation matrix $\mathbf{T}_{\Delta}$:

$$\begin{bmatrix} x_p^{\text{new}} \\ y_p^{\text{new}} \\ 1 \end{bmatrix} = \mathbf{T}_{\Delta} \begin{bmatrix} x_p^{\text{old}} \\ y_p^{\text{old}} \\ 1 \end{bmatrix} = \begin{bmatrix} 1 & 0 & \Delta x_i \\ 0 & 1 & \Delta y_i \\ 0 & 0 & 1 \end{bmatrix} \begin{bmatrix} x_p^{\text{old}} \\ y_p^{\text{old}} \\ 1 \end{bmatrix}$$

---

## 7. Concrete Example (`power_circuit/circuit.json`)

For `pcb_component_141` in `power_circuit/circuit.json`:
* Nominal body size: $1.60\text{ mm} \times 8.90\text{ mm}$, center $(6.747, -31.084)$, rotation $90^\circ$.
* Unrotated courtyard keep-out bounding box: $w_i^{\text{cy}} = 9.40\text{ mm}$, $h_i^{\text{cy}} = 7.10\text{ mm}$, center offset $\Delta \mathbf{c}_i = (0, 0)$.
* Scaled Bookshelf node dimensions: $W_i = 9400\mu\text{m}$, $H_i = 7100\mu\text{m}$ (versus nominal $1600 \mu\text{m} \times 8900 \mu\text{m}$).

---

## 8. Mapping to Code Implementation (`matrix_converter.py`)

| Mathematical Concept | Matrix / Formula Representation | Method in `matrix_converter.py` |
| :--- | :--- | :--- |
| Courtyard Un-rotation & BBox | $\mathbf{R}_{-\theta_i} (\mathbf{p}_w - \mathbf{c}_i) \implies (w_i^{\text{cy}}, h_i^{\text{cy}}, \Delta \mathbf{c}_i)$ | `_get_courtyard_bbox()` |
| Effective World Center | $\mathbf{c}_{i, \text{eff}} = \mathbf{c}_i + \mathbf{R}_{\theta_i} \Delta \mathbf{c}_i$ | `to_bookshelf_pcb()` |
| Courtyard Node & BL Offset | $\mathbf{M}_{\text{JSON} \to \text{BS}} \mathbf{v}_{i, \text{eff}}^{\text{JSON}}$ | `_generate_bookshelf_files()` |
| Courtyard-Adjusted Pin Offsets | $S \cdot (\mathbf{R}_{-\theta_i} (\mathbf{p}_k - \mathbf{c}_i) - \Delta \mathbf{c}_i)$ | `to_bookshelf_pcb()` |
| Back-Annotation Center Shift | $\mathbf{c}_i^{\text{new}} = \mathbf{c}_{i, \text{eff}}^{\text{new}} - \mathbf{R}_{\theta_i} \Delta \mathbf{c}_i$ | `_apply_placement_updates()` |
| Recursive Child Shifts | $\mathbf{T}_{\Delta}$ | `shift_recursive()` in `_apply_placement_updates()` |
