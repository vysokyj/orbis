#!/usr/bin/env python3
"""Janua reference scenes: DAZ Studio / Iray as the oracle for Janua's
needs-daz issues (vysokyj/janua), built here because ORBIS has the
headless DAZ tooling and the Iray queue.

  python3 scripts/dev/make-janua-ref-scenes.py [--rebuild] [--force] [<build>...]

Each build is one headless DAZ run (daz-build-janua-ref-scene.dsa on
calib/scenes/Calib-L-Distant-45): a figure, optionally posed, wearing one
item, optionally after DAZ's dForce simulation (default simulation
settings, the product's own surface settings), saved with the simulated
state. Here each build becomes one scene per camera view (and variant).

Cameras and light mirror Janua's scripts/hair_reference.py (and api.frame):
- hair views: 50 mm, the camera 75 cm in front of / behind the head joint and
  12 cm above it, level, 640 x 800; Blender's 36 mm sensor fits the longer
  side (the height), DAZ fits Frame Width to the height: Frame Width 36;
- Janua's sun (3 W/m2, Euler XYZ 0.9 / 0.1 / 0.6 in Blender) as a distant
  light along the same direction (DAZ = Blender x, z, -y), non-photometric
  at Janua's SUN_WATTS (1 / 10070 W/m2 per lumen; 1000 pi lm per Intensity):
  Intensity 9.616, white;
- Janua's world (uniform 0.35 / 0.38 / 0.42, strength 1) as a mapless dome
  (Dome and Scene), Environment Intensity 1 x map value 1, tinted (linear
  -> DAZ colour, gamma 2.2), drawn, no ground;
- tone mapper at EV 13.43 (Janua's EXPOSURE_AT_EV0: Blender Standard view
  at exposure 0 = Iray at this EV; f/8, ISO 100, Shutter 172.45), Burn
  Highlights 1, Crush Blacks 0 (as the base).
Kneeling (#179): no hair; side (from the figure's left, +x) and back,
level at the figure box's centre, 50 mm, the whole box with a 10 % margin.

A headless DAZ segfaults saving a Genesis 8 figure with its hair (as in
make-hair-set-scenes.py): JANUA_REF_GUI=1 builds with a DAZ window. The
dForce result is saved in the scene (simulation_data on the hair's dynamic
simulation modifier), so the queue renders it with no simulation step.

Store content: the scenes stay out of git (BUILD / SCENES below are in
~/Library/Caches/orbis/janua-refs), and so do their renders.
"""
import sys as _sys
if any(a in ('-h', '--help') for a in _sys.argv[1:]):
    print(__doc__)
    _sys.exit(0)
import copy, importlib.util, math, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import duf_camera, duf_io

_spec = importlib.util.spec_from_file_location('hairset', os.path.join(here, 'make-hair-set-scenes.py'))
hairset = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hairset)

repo = os.path.dirname(os.path.dirname(here))
CALIB = os.path.join(repo, 'calib', 'scenes')
LIB = os.environ.get('ORBIS_CONTENT', '/Volumes/Data/DAZ 3D/Studio/My DAZ 3D Library')
ROOT = os.path.expanduser('~/Library/Caches/orbis/janua-refs')
BUILD = os.path.join(ROOT, 'build')
SCENES = os.path.join(ROOT, 'scenes')
G81F = 'People/Genesis 8 Female/Genesis 8.1 Basic Female.duf'
# build: (figure, item or None, pose or None, simulate)
BUILDS = {
    'alexa': (G81F, 'People/Genesis 8 Female/Hair/dForce Alexa Hair/Alexa Hair.duf', None, False),
    'alexa-sim': (G81F, 'People/Genesis 8 Female/Hair/dForce Alexa Hair/Alexa Hair.duf', None, True),
    'fringe': (G81F, 'People/Genesis 8.1 Female/Hair/dforce Fringe Benefits Hair/dforce Fringe Benefits Hair.duf', None, False),
    'pixie': (G81F, 'People/Genesis 8 Female/Hair/Messy Pixie Cut Hair/Messy Pixie Cut Hair.duf', None, False),
    'kneel': (G81F, None, 'People/Genesis 8 Female/Poses/Base Poses/Base Pose Kneeling A.duf', False),
}
# Janua's sun: Blender Euler XYZ (0.9, 0.1, 0.6), shining along its -Z;
# in DAZ axes (-0.4935, -0.6185, -0.6115): pitch / yaw of the light's -Z.
SUN_DIR = (-0.49351786, -0.61850451, -0.61146733)
SUN_PITCH = math.degrees(math.asin(SUN_DIR[1]))
SUN_YAW = math.degrees(math.atan2(-SUN_DIR[0], -SUN_DIR[2]))
SUN_INTENSITY = 3.0 * 10070.0 / (1000.0 * math.pi)
WORLD = (0.35, 0.38, 0.42)
EV = 13.43
FOCAL, FRAME_WIDTH = 50.0, 36.0
SIZE = (640, 800)
HAIR_VIEWS = {'front': ((0.0, 12.0, 75.0), 0.0), 'back': ((0.0, 12.0, -75.0), 180.0)}
# scene: (build, variant settings by DZ__SPS_ channel label or None, views)
SCENE_LIST = {
    'Janua-i184-Alexa': ('alexa', None, ('front', 'back')),
    'Janua-i184-Alexa-sim': ('alexa-sim', None, ('front', 'back')),
    'Janua-i167-Fringe': ('fringe', None, ('front', 'back')),
    'Janua-i167-Fringe-hpg0': ('fringe', {'PR Hairs (Per Guide)': 0}, ('front', 'back')),
    'Janua-i167-Fringe-tipsep0': ('fringe', {'PR Hair Tip Separation': 0.0}, ('front',)),
    'Janua-i245-MessyPixie': ('pixie', None, ('front', 'back')),
    'Janua-i179-G81-KneelingA': ('kneel', None, ('side', 'back')),
}


def build(name):
    figure, item, pose, sim = BUILDS[name]
    os.makedirs(BUILD, exist_ok=True)
    out = os.path.join(BUILD, f'{name}.duf')
    done = out + '.done'
    if os.path.exists(done):
        os.remove(done)
    env = dict(os.environ, DONE_FILE=done)
    if os.environ.get('JANUA_REF_GUI'):
        env['HEADLESS'] = '0'
    subprocess.run([os.path.join(here, 'daz-script.sh'), os.path.join(here, 'daz-build-janua-ref-scene.dsa'),
                    os.path.join(CALIB, 'Calib-L-Distant-45.duf'), os.path.join(LIB, figure),
                    os.path.join(LIB, item) if item else '-', os.path.join(LIB, pose) if pose else '-',
                    '1' if sim else '0', f'{SUN_PITCH:.4f}', f'{SUN_YAW:.4f}', out, '--'], env=env, check=False)
    log = open(done).read() if os.path.exists(done) else 'no .done'
    print(f'{name}: {log.strip()}')
    if not log.startswith('saved 0'):
        sys.exit(f'{name}: build failed')
    return out


def report(path):
    out = {}
    for line in open(path + '.done'):
        k, _, v = line.strip().partition(' ')
        if k in ('light_dir', 'head', 'figure_box'):
            out[k] = [float(x) for x in v.split()]
    return out


def chan(n, cid, value):
    hairset.node_channel(n, cid, value)


def setup(d, rep):
    """Light, dome, tone mapper and image size, the same in every scene."""
    got = rep['light_dir']
    assert sum(a * b for a, b in zip(got, SUN_DIR)) > 0.999, f'light direction {got}, wanted {SUN_DIR}'
    light = hairset.lib_node(d, kind='light')
    chan(light, 'Photometric Mode', False)
    chan(light, 'Intensity', SUN_INTENSITY)
    chan(light, 'Color', [1.0, 1.0, 1.0])
    tm = hairset.lib_node(d, label='Tonemapper Options')
    chan(tm, 'Exposure Value', EV)
    chan(tm, 'Aperture', 8.0)
    chan(tm, 'Film ISO', 100.0)
    chan(tm, 'Shutter Speed', 2 ** EV / 64)
    env = hairset.lib_node(d, label='Environment Options')
    chan(env, 'Environment Mode', 0)
    chan(env, 'Environment Intensity', 1.0)
    chan(env, 'Environment Map', 1.0)
    chan(env, 'Environment Tint', [c ** (1 / 2.2) for c in WORLD])
    chan(env, 'Draw Dome', True)
    chan(env, 'Draw Ground', False)
    ro = next(x for x in d['scene']['extra'] if x.get('type') == 'studio_render_settings')['render_options']
    ro['imageSize'] = list(SIZE)
    ro['aspect_ratio'] = [4, 5]


def camera(d, pos, yaw):
    cam = hairset.lib_node(d, kind='camera')
    hairset.transform(cam, pos, (0.0, yaw, 0.0))
    chan(cam, 'Focal Length', FOCAL)
    chan(cam, 'Frame Width', FRAME_WIDTH)
    chan(cam, 'DOF', False)
    chan(cam, 'Pixel Size', list(SIZE))
    chan(cam, 'Aspect Ratio', [4, 5])
    chan(cam, 'Dimension Preset', 'Custom')


def view(rep, v, body):
    if not body:
        off, yaw = HAIR_VIEWS[v]
        h = rep['head']
        return [h[i] + off[i] for i in range(3)], yaw
    # Full body: level at the box's centre, the box (10 % margin) in frame.
    b = rep['figure_box']
    lo, hi = b[:3], b[3:]
    c = [(a + z) / 2 for a, z in zip(lo, hi)]
    tan_v = FRAME_WIDTH / 2 / FOCAL
    tan_w = tan_v * SIZE[0] / SIZE[1]
    height = hi[1] - lo[1]
    if v == 'side':  # from the figure's left (+x), looking along -x
        width, depth = hi[2] - lo[2], hi[0] - lo[0]
        dist = max(height / 2 / tan_v, width / 2 / tan_w) * 1.1 + depth / 2
        return [c[0] + dist, c[1], c[2]], 90.0
    width, depth = hi[0] - lo[0], hi[2] - lo[2]
    dist = max(height / 2 / tan_v, width / 2 / tan_w) * 1.1 + depth / 2
    return [c[0], c[1], c[2] - dist], 180.0


def main():
    force, rebuild = '--force' in sys.argv, '--rebuild' in sys.argv
    picked = [a for a in sys.argv[1:] if not a.startswith('--')]
    os.makedirs(SCENES, exist_ok=True)
    bases = {}
    for scene, (b, settings, views) in SCENE_LIST.items():
        if picked and b not in picked:
            continue
        if b not in bases:
            path = os.path.join(BUILD, f'{b}.duf')
            if rebuild or not os.path.exists(path):
                path = build(b)
            bases[b] = (duf_io.load(path), report(path))
        d0, rep = bases[b]
        for v in views:
            name = f'{scene}-{v}'
            dst = os.path.join(SCENES, name + '.duf')
            if os.path.exists(dst) and not force:
                print(f'kept {dst}')
                continue
            d = copy.deepcopy(d0)
            setup(d, rep)
            if settings:
                print(f'  {name}: {hairset.sps_set(d, {k: (lambda old, x=x: x) for k, x in settings.items()})} surface channels')
            pos, yaw = view(rep, v, BUILDS[b][1] is None)
            camera(d, pos, yaw)
            d['asset_info']['id'] = f'/Scenes/{name}.duf'
            duf_camera.ensure(d)
            duf_io.save(dst, d)
            print(f'wrote {dst}: camera {[round(x, 1) for x in pos]} yaw {yaw}')


if __name__ == '__main__':
    main()
