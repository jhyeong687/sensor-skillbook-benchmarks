/* Independent validator, calls MuJoCo once for every pixel. No rendering code. */
#include <mujoco/mujoco.h>
#include <math.h>

void compare_z(const mjModel* m, const mjData* d, int camera, int width, int height,
               const mjtByte visible[mjNGROUP], double* depth_m, int* geom_id) {
  const mjtNum* pos = d->cam_xpos + 3 * camera;
  const mjtNum* R = d->cam_xmat + 9 * camera;
  const double f = height / (2. * tan(m->cam_fovy[camera] * mjPI / 360.));
  for (int y = 0; y < height; ++y) {
    const double b = ((height - 1)*0.5 - y) / f;
    for (int x = 0; x < width; ++x) {
      const int k = y * width + x;
      const double a = (x - (width - 1)*0.5) / f;
      const double norm = sqrt(a*a + b*b + 1.);
      mjtNum unit[3];
      for (int j = 0; j < 3; ++j) {
        unit[j] = (R[j*3]*a + R[j*3+1]*b - R[j*3+2]) / norm;
      }
      const double length = mj_ray(m, d, pos, unit, visible, 1, -1, geom_id + k);
      depth_m[k] = length < 0 ? -1 : length / norm;
    }
  }
}
