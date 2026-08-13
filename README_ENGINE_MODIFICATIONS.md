# Cypress Core Engine Modifications (`cypress-engine-modifications`)

## 1. Branch Purpose & Isolation Strategy

The `cypress-engine-modifications` branch isolates **core C++/PyTorch placement engine enhancements** made to the upstream **Cypress / DREAMPlace** non-linear optimization framework. 

While the main conversion layer (`cypress_vhl_intergration_branch`) focuses on lossless bidirectional translation between **Circuit JSON** and **Bookshelf** physical design formats (including fixed component de-overlapping and coordinate un-rotation), this branch contains deep algorithmic improvements to the GPU-accelerated gradient descent engine under `dreamplace/`.

Isolating these modifications into a dedicated branch ensures that:
1. The conversion and interchange layers remain lightweight and modular.
2. Core solver modifications (such as rotation-aware overlap penalties and orientation schedulers) can be tested, benchmarked, and versioned independently.

---

## 2. Key Core Engine Enhancements

### A. Rotation-Aware Macro Overlap Penalty (`dreamplace/ops/macro_overlap/` & `PlaceObj.py`)
* **The Problem**: Upstream DREAMPlace treats macro components as rigid, unrotated bounding boxes ($W \times H$) when computing electrostatic density and pairwise overlap penalties. When components undergo continuous orientation relaxation via Gumbel-Softmax ($\Theta = \{0^\circ, 90^\circ, 180^\circ, 270^\circ\}$), static bounding box assumptions lead to severe overlap calculation errors during global placement.
* **The Solution**: 
  * Upgraded `MacroOverlap.forward()` to accept a runtime orientation tensor ($\theta$).
  * Dynamically computes effective macro footprints ($\text{curr\_size\_x}$, $\text{curr\_size\_y}$) using absolute trigonometric projections ($\cos(\theta)$ and $\sin(\theta)$):
    $$\text{curr\_size\_x} = W \cdot |\cos(\theta)| + H \cdot |\sin(\theta|$$
    $$\text{curr\_size\_y} = W \cdot |\sin(\theta)| + H \cdot |\cos(\theta)|$$
  * Ensures pairwise Bell-shaped overlap bell curves ($\mathcal{P}_x \cdot \mathcal{P}_y$) accurately track component rotation in real time.

### B. Stable Discrete Orientation Extraction & Resolution (`dreamplace/ops/pin_pos/` & `BasicPlace.py`)
* **The Problem**: Orientation logits optimized via Gumbel-Softmax sometimes failed to trigger discrete snapshot updates because rigid iteration thresholds (e.g., `iteration >= 500`) terminated prematurely on fast-converging PCB layouts. Furthermore, `torch.argmax` resolution lacked fallback stability.
* **The Solution**:
  * Added a robust helper `get_theta(orient_logits)` inside `PinPos` (`pin_pos.py`).
  * Replaced unstable stochastic hard sampling with deterministic `torch.argmax(orient_logits, dim=1)` inside `update_best_theta()`.
  * Ensured `update_best_theta()` is safely invoked upon placement completion.

### C. Optimized Orientation Scheduling (`dreamplace/NonLinearPlace.py`)
* **The Problem**: Waiting until iteration 500 to evaluate component orientation caused orientation logits to remain static during early, high-gradient global placement phases where components experience rapid displacement.
* **The Solution**:
  * Lowered the orientation evaluation trigger condition from `iteration >= 500 and iteration % 100 == 0` to **`iteration >= 100 and iteration % 20 == 0`**.
  * Allows continuous orientation logits to co-evolve alongside spatial Nesterov coordinate descent much earlier in the optimization lifecycle.

---

## 3. Affected Source Modules

1. **`dreamplace/ops/macro_overlap/macro_overlap.py`**: Added dynamic $\theta$-dependent bounding box swapping and delta-size matrix recalculation.
2. **`dreamplace/PlaceObj.py`**: Updated objective (`obj_fn`) and two-side evaluation wrappers to feed active orientation tensors into macro overlap operators.
3. **`dreamplace/ops/pin_pos/pin_pos.py`**: Implemented `get_theta()` for clean Gumbel-Softmax discrete angle extraction.
4. **`dreamplace/BasicPlace.py`**: Refined `update_best_theta()` using direct `torch.argmax` resolution.
5. **`dreamplace/NonLinearPlace.py`**: Accelerated orientation update cadence (`iteration >= 100 and iteration % 20 == 0`) and guaranteed final theta synchronization.
6. **`dreamplace/EvalMetrics.py`**: Integrated rotation-aware overlap collection into telemetry evaluation loops.

---

## 4. Usage & Integration

To build and run Cypress with these core engine modifications:
1. Ensure you are on the `cypress-engine-modifications` branch.
2. Compile/reinstall C++/CUDA operators inside the dev container:
   ```bash
   rm -rf build && mkdir build && cd build
   cmake .. -DCMAKE_INSTALL_PREFIX=../
   make -j$(nproc) && make install
   ```
3. Run placement configuration:
   ```bash
   PYTHONUNBUFFERED=1 python -u dreamplace/Placer.py bms_project/power_circuit_strict_v2/power_circuit_config.json
   ```
