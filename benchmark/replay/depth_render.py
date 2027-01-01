"""Re-render one of the six dated captures. No policy or score request.

Unlike replay/depth.py (offline), this needs the Panda environment. It compares
all frames to their own archived geometry, including the pre-mask optical Z,
per-pixel visibility classes, and individual first-hit ray samples.
"""
import argparse
import hashlib
import json

import numpy as np

from check import BASE, read, sha
from depth import ROOT, SHAPE
from repeat import inputs


def render(record):
    import mujoco as mj
    from kit.bench import init
    from kit.bridge import Episode
    from kit.optics import GROUP
    from kit.stock_contact import state

    init()
    code, geo, key = record['code'], record['geometry'], record['key']
    meta = next(row for row in read(BASE/'manifest.json') if row['key'] == key)
    assert meta['mujoco'] == mj.__version__
    commands = inputs(meta)
    assert len(commands)+1 == record['frames'] and sha(commands) == record['action_sha']
    path = ROOT/record['file']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == record['sha256']
    with np.load(path, allow_pickle=False) as data:
        expected, kinds = data['depth_mm'], data['kind']
        uv, rays = data['uv'], data['ray_m']
    h, w = SHAPE
    u, v = uv.T
    stats = dict(scene=code, geometry=geo, frames=len(expected), empty_frames=0,
                 different_pixels=0, different_kinds=0, ray_errors_above_1mm=0)
    digests = {name: hashlib.sha256() for name in
               ('state_sha', 'tactile_sha', 'depth_sha', 'z_pre_sha', 'old_depth_sha')}
    with Episode(domain='lab' if code=='lab' else 'bowls', seed=321, layout=0, goal=0, endpoint=4,
                 geometry=geo, contract=True, protocol='B', touch_format='skillbook77',
                 fixed=['measure_depth', 'feel_contact'], directory=None) as ep:
        assert sha(ep.e.get_sim_state()) == record['initial_sha']
        model, data = ep.e.sim.model._model, ep.e.sim.data._data
        cid = model.cam('robot0_eye_in_hand').id
        view = ep.v
        assert view.ren.width == w and view.ren.height == h
        scale = np.tan(np.radians(model.cam_fovy[cid]/2))/h
        camera = np.column_stack(((2*(u+.5)-w)*scale, (h-2*(v+.5))*scale, -np.ones(len(uv))))
        norms = np.linalg.norm(camera, axis=1)
        names = [model.body(int(b)).name for b in model.geom_bodyid]
        labels = np.array([1 if b.startswith(('gripper','robot')) else 2 if b == record['goal']
                           else 3 if b == record['secondary']
                           else 4 if b.startswith(('akita_black_bowl_', 'sample_cell_', 'meter_dock_'))
                           else 5 for b in names]+[0], dtype='u1')
        for i in range(len(expected)):
            request = {'op':'move', 'actions':[commands[i-1].tolist()]} if i else {'op':'begin'}
            header, sent = ep.handle(request)
            if not i:
                assert header['depth_range_mm'] == [40,2000]
            assert set(sent) == {'measure_depth','feel_contact'} and not data.warning.number.any()
            assert abs(header['simulation_s'] - i/20.) < 1e-8
            actual = sent['measure_depth']
            stats['different_pixels'] += int(np.count_nonzero(actual != expected[i]))
            stats['empty_frames'] += int(not actual.any())

            # The audit runs only after the sensor packet is complete. No diagnostic IDs
            # or ray results are used to change a packet or choose an action.
            z = view.metric()
            reconstructed = np.zeros_like(actual)
            for cut in (.04, .195):
                keep = np.isfinite(z) & (z >= cut) & (z <= 2.)
                reconstructed.fill(0)
                reconstructed[keep] = np.rint(1000.*z[keep]).astype('<u2')
                if cut == .04:
                    assert np.array_equal(reconstructed, actual)
            digests['old_depth_sha'].update(reconstructed.tobytes())
            digests['z_pre_sha'].update(z.tobytes())
            digests['depth_sha'].update(actual.tobytes())
            digests['tactile_sha'].update(sent['feel_contact'].tobytes())
            digests['state_sha'].update(state(model, data).tobytes())

            view.ren.enable_segmentation_rendering()
            try:
                ids = view.ren.render().copy()
            finally:
                view.ren.disable_segmentation_rendering()
            geom = np.where(ids[:,:,1] == int(mj.mjtObj.mjOBJ_GEOM), ids[:,:,0], -1)
            stats['different_kinds'] += int(np.count_nonzero(labels[geom] != kinds[i]))
            directions = np.ascontiguousarray((camera / norms[:,None]) @ data.cam_xmat[cid].reshape(3,3).T)
            origin = data.cam_xpos[cid].copy()
            hit = np.empty(1, np.int32)
            axial = np.array([mj.mj_ray(model, data, origin, vec, GROUP, True, -1, hit)
                              for vec in directions]) / norms
            np.testing.assert_allclose(axial, rays[i], rtol=0, atol=1e-8)
            stats['ray_errors_above_1mm'] += int(np.count_nonzero(abs(actual[v,u] - 1000*axial) > 1.))
        assert sha(np.stack(ep.actions)) == record['action_sha']
    stats['matches'] = {name: digest.hexdigest()==record[name] for name,digest in digests.items()}
    return stats


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python with assertions enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', choices=['Heat', 'lab'])
    parser.add_argument('--geometry', choices=['compliant','stock','fitted'], default='compliant')
    args = parser.parse_args()
    result = render(next(i for i in read(ROOT/'manifest.json')
                         if i['code']==args.scene and i['geometry']==args.geometry))
    print(json.dumps(result, indent=2))
    if not all(result['matches'].values()) or result['different_kinds'] or result['different_pixels']:
        raise SystemExit('This renderer or simulation differs from the archive. See per-field comparisons above.')
