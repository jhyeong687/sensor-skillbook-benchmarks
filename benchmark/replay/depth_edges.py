"""Diagnose original depth edges with a 2×2 controlled renderer comparison.

Only replays the two saved inputs. The original sensor packet is complete
before any debug rendering. A different GL backend can rasterise differently.
"""
import json
import numpy as np
from check import BASE, read, sha
from depth import ROOT
from repeat import inputs


def cases(capture):
    """Select every old >1 mm grid discrepancy and the full-image maximum."""
    u, v = capture['uv'].T
    z = capture['depth_mm'].copy()
    z.ravel()[capture['changed_index']] = capture['previous_mm']
    rays = capture['ray_m']*1000
    for frame, col in np.argwhere(np.abs(z[:,v,u]-rays)>1):
        yield int(frame), int(u[col]), int(v[col]), float(rays[frame,col]), 'grid'
    old, ref = capture['previous_mm'], capture['changed_ray_m']*1000
    j = np.argmax(abs(old-ref))
    i, y, x = np.unravel_index(capture['changed_index'][j], z.shape)
    yield int(i), int(x), int(y), float(ref[j]), 'full_max'


def raster(mj, view, data, x, y, factor, both):
    """Keep the test pixel's ray fixed. Scale the frustum about that ray."""
    ren = view.ren
    ren.update_scene(data, camera='robot0_eye_in_hand', scene_option=view.opt)
    saved = ren.scene.flags.copy()
    try:
        if factor != 1:
            for eye in ren.scene.camera:
                step = (eye.frustum_top - eye.frustum_bottom)/ren.height
                bias = (1.-1./factor)*step
                dy = (ren.height/2-(y+.5))*bias
                eye.frustum_top = eye.frustum_top/factor+dy
                eye.frustum_bottom = eye.frustum_bottom/factor+dy
                eye.frustum_center += (x+.5-ren.width/2)*bias
        ren.scene.flags[mj.mjtRndFlag.mjRND_CULL_FACE] = not both
        ren.enable_depth_rendering()
        z = float(ren.render()[y,x])*1000
        ren.disable_depth_rendering()
        ren.enable_segmentation_rendering()
        gid, kind = ren.render()[y,x]
        assert int(kind) == int(mj.mjtObj.mjOBJ_GEOM)
        return dict(mm=z, geom=int(gid))
    finally:
        ren.disable_depth_rendering()
        ren.disable_segmentation_rendering()
        ren.scene.flags[:] = saved
        ren.update_scene(data, camera='robot0_eye_in_hand', scene_option=view.opt)


def check(item):
    import mujoco as mj
    from kit.bench import init
    from kit.bridge import Episode
    from kit.optics import GROUP
    init()
    command = inputs(next(m for m in read(BASE/'manifest.json') if m['key']==item['key']))
    assert sha(command)==item['action_sha']
    with np.load(ROOT/item['file']) as capture:
        selected = list(cases(capture))
        depth = capture['depth_mm']
        archived = depth.copy()
        archived.ravel()[capture['changed_index']] = capture['previous_mm']
        assert sha(archived)==item['archived_52_sha']
    lab = item['code']=='lab'
    out = []
    with Episode(domain='lab' if lab else 'bowls', seed=321, layout=0, goal=0, endpoint=4,
                 geometry='compliant', contract=True, protocol='B', touch_format='skillbook77',
                 fixed=['measure_depth'], directory=None) as ep:
        assert sha(ep.e.get_sim_state())==item['initial_sha']
        m, d = ep.e.sim.model._model, ep.e.sim.data._data
        c = m.cam('robot0_eye_in_hand').id
        scale = np.tan(np.radians(m.cam_fovy[c]/2))/144
        for i in range(1+max(pt[0] for pt in selected)):
            req = dict(op='move', actions=[command[i-1].tolist()]) if i else dict(op='begin')
            _, packet = ep.handle(req)
            assert set(packet) == {'measure_depth'}
            assert np.array_equal(depth[i],packet['measure_depth'])
            for frame, x, y, ref, selection in selected:
                if i != frame:
                    continue
                uv = np.array([(x+.5-192)*scale,(144-y-.5)*scale,-1.])
                q = d.cam_xmat[c].reshape(3,3) @ (uv/np.linalg.norm(uv))
                tag = np.empty(1,np.int32)
                ray = 1000*mj.mj_ray(m,d,d.cam_xpos[c],q,GROUP,True,-1,tag)/np.linalg.norm(uv)
                assert abs(ray-ref) < 1.e-6 and abs(depth[i,y,x]-ray) <= .5
                variants = {key:raster(mj,ep.v,d,x,y,scale,back) for key,scale,back in
                            [('front',1,False), ('both',1,True), ('detail_front',64,False), ('detail_both',64,True)]}
                out.append(dict(scene=item['code'], frame=i, x=x, y=y, selection=selection,
                                previous_mm=int(archived[i,y,x]), current_mm=int(depth[i,y,x]),
                                ray_mm=ref, ray_geom=int(tag[0]), visual=m.geom(tag[0]).name,
                                matches_52=round(variants['front']['mm'])==int(archived[i,y,x]), **variants))
    return out


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use Python with assertions enabled')
    output = []
    for item in read(ROOT/'manifest.json'):
        if item['geometry']=='compliant':
            output.extend(check(item))
    assert len(output) == 10
    print(json.dumps(output, indent=2, allow_nan=False))
