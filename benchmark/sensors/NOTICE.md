# MuJoCo touch_grid adaptation

The source files in `src/` are modified copies of [touch_grid.cc](https://github.com/google-deepmind/mujoco/blob/3.3.0/plugin/sensor/touch_grid.cc) and [touch_grid.h](https://github.com/google-deepmind/mujoco/blob/3.3.0/plugin/sensor/touch_grid.h) at version 3.3.0.

Copyright 2023 DeepMind Technologies Limited. The license is [Apache 2.0](../licenses/MUJOCO-Apache-2.0.txt). Original copyright and license headers are retained in both files. The accompanying patch shows the exact differences against the tagged sources.

The separately compiled plugin registers as `skillbook.sensor.touch_grid` in its own C++ namespace. It uses the first contact geometry's welded body to orient force towards the body of interest. This follows the convention in the [upstream source](https://github.com/google-deepmind/mujoco/blob/main/plugin/sensor/touch_grid.cc). It gates the optional visualization on the contact-point display flag. It does not overwrite any MuJoCo library. The two new model sites have no collision geometry and are hidden from task cameras.

The tagged version inferred the sign from body numbering. Solver contacts in the lab include geometry pairs whose order does not match that assumption. `kit.grid_audit` loads the unmodified plugin and this derivative side by side, and calculates the site-frame result independently from [mj_contactForce](https://mujoco.readthedocs.io/en/3.3.0/APIreference/APIfunctions.html#mj-contactforce). The comparator groups contacts classified at the actual pad geoms separately. Only in-field contacts contribute to the optical grid. The comparison is scene-specific.

The separate M3L environment uses its own original sensors and MuJoCo 3.1.2. This derivative is never loaded there. No endorsement from the upstream authors or commercial sensor vendors is implied.
