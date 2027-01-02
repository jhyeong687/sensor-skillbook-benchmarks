"""Shared v5 entry-point rules. This module is safe to import without MuJoCo."""
import json
from pathlib import Path


VERSION = "5.4.0"
LIBERO_RESOLUTIONS = (256, 128)


def _camera_shapes(size):
    return {
        'resolution': size,
        'rgb_shapes': {n: [size, size, 3] for n in ('look_left', 'look_right', 'look_wrist')},
        'depth_shape': [size, size],
    }


def profile_for(config, name, resolution=None):
    """Resolve the four LIBERO arrays together without changing the shared defaults."""
    profile = config['profiles'][name]
    if name != 'LIBERO':
        if resolution is not None:
            raise ValueError('Only LIBERO supports --resolution')
        return profile
    if resolution is None:
        resolution = profile['resolution']
    if type(resolution) is not int or resolution not in LIBERO_RESOLUTIONS:
        raise ValueError('LIBERO resolution must be 256 or 128')
    return {**profile, **_camera_shapes(resolution)}


def spec():
    config = json.loads((Path(__file__).resolve().parents[1] / 'benchmark.json').read_text(encoding='utf-8'))
    if config['version'] != VERSION:
        raise ValueError('Configuration does not match this runner')
    rig = json.loads(Path(__file__).with_name('rig.json').read_text(encoding='utf-8'))
    default, comparison = LIBERO_RESOLUTIONS
    profile = config['profiles']['LIBERO']
    mount = rig['profiles']['stock_supplement']
    if (profile != profile_for(config, 'LIBERO', default) or
            profile.get('resolution_options') != list(LIBERO_RESOLUTIONS) or
            mount['size_wh'] != [default, default] or
            mount.get('comparison_size_wh') != [comparison, comparison] or
            any(profile[k] != rig['benchmark_profiles']['LIBERO'].get(k)
                for k in ('resolution', 'resolution_options', 'camera_channels')) or
            not config['access'].get('resolution_locked')):
        raise ValueError('LIBERO camera configuration mismatch')
    for name, profile in config['profiles'].items():
        mm = profile['depth_mm']
        if name in ('Heat','lab') and not (
                profile.get('depth_method') == rig['benchmark_profiles'][name].get('depth_method')
                == 'pixel_center_two_sided'):
            raise ValueError('Depth method mismatch for ' + name)
        if (mm != rig['benchmark_profiles'][name]['depth_mm'] or len(mm) != 2 or
                not all(type(v) is int for v in mm) or not 0 < mm[0] < mm[1] <= 65535):
            raise ValueError('Depth configuration mismatch for ' + name)
    return config


def fixed_channels(value, allowed):
    if isinstance(value, str):
        value = [s.strip() for s in value.split(',')]
    if not isinstance(value, (tuple, list)) or not value or not all(isinstance(s, str) and s in allowed for s in value):
        raise ValueError('Choose a nonempty list of known sensor names')
    if len(set(value)) != len(value):
        raise ValueError('Duplicate sensor name')
    return tuple(value)


def geometry_for(config, name, geometry):
    profile = config['profiles'][name]
    if geometry in (None, 'auto'):
        geometry = profile['default_geometry']
    if geometry not in profile['geometry']:
        raise ValueError('Unavailable geometry for ' + name)
    return geometry


def touch_schema(config, name):
    p = config['profiles'][name]
    default = config['touch_formats'][p['default_touch']]
    return dict(default, shape=p['touch_shape'], payload_bytes=p['touch_bytes'])


def resolve(config, name, mode, geometry, tactile=None, fixed=None):
    if mode not in ('A', 'B', 'C', 'E'):
        raise ValueError('Unknown mode')
    profile = config['profiles'][name]
    geometry_for(config, name, geometry)
    if tactile in (None, 'auto'):
        tactile = profile['default_touch']
    if tactile not in profile['touch_formats']:
        raise ValueError('Tactile format unavailable for this profile or geometry')
    if fixed is not None and mode != 'B':
        raise ValueError('Use --fixed only in mode B')
    picked = ()
    if mode == 'B':
        picked = fixed_channels(profile['fixed_default'] if fixed is None else fixed, config['channels'])
    return tactile, picked


def enforce(request, pinned, allowed):
    """Validate before calling any action handler. Host selects formats at launch."""
    if 'resolution' in request:
        raise ValueError('Resolution is fixed before the session starts')
    if 'touch' in request or 'move_id' in request:
        raise ValueError('The benchmark reads the current interval in one preselected representation')
    if 'kit' in request:
        if pinned:
            raise ValueError('The host has already selected the fixed sensors')
        if not isinstance(request['kit'], list):
            raise ValueError('Expected a list of channel names')
        fixed_channels(request['kit'], allowed)
    if request.get('op') in ('move_to', 'set_grip'):
        raise ValueError('This interface accepts native action rows only')
    if request.get('op') == 'move' and (not isinstance(request.get('actions'), list) or len(request['actions']) != 1):
        raise ValueError('Use one native action per benchmark request')
    if 'observe_after' in request and (request.get('op') != 'move' or not isinstance(request['observe_after'], list)):
        raise ValueError('Use observe_after on a move with a list of sensors')
    if request.get('observe_after'):
        fixed_channels(request['observe_after'], allowed)
