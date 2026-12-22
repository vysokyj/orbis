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
- Janua's world (uniform 0.35 / 0.38 / 0.42, strength 1) as a dome (Dome
  and Scene) mapped with our own constant HDR of that colour (WORLD_HDR,
  written into My Library's Runtime/Textures/ORBIS), Environment Intensity
  1 x map value 1, tint white, drawn, no ground. The scene's Environment
  Options instance carries DAZ's default map (DTHDR-RuinsB at map value 2)
  and overrides the node library: the first 13 references (2026-12-05) were
  lit by it (janua#258). chan() sets a channel in both places;
- tone mapper at EV 13.43 (Janua's EXPOSURE_AT_EV0: Blender Standard view
  at exposure 0 = Iray at this EV; f/8, ISO 100, Shutter 172.45), Burn
  Highlights 1, Crush Blacks 0 (as the base).
Kneeling (#179): no hair; side (from the figure's left, +x) and back,
level at the figure box's centre, 50 mm, the whole box with a 10 % margin.
Posed hair (janua#241): the pose is bone rotations in DAZ's own channels
(degrees, limits off, as Janua's probe sets them unclamped), reported back
in the .done file; `left` looks from the figure's left (+x), the `-wide`
views stand 150 cm away, 10 cm under the head joint, for hair that hangs.
A character's skin (janua#432): the character's own file as the figure,
600 x 900, `front` (the whole box) and `portrait` (25 cm over the head
joint to 45 cm under it), under this same sun and world - not a sun-sky:
Janua's Nishita sky has no calibrated Iray twin, and the question is a
ratio between two surfaces, so Janua renders its side under this light too.

A headless DAZ segfaults saving a Genesis 8 figure with its hair (as in
make-hair-set-scenes.py): JANUA_REF_GUI=1 builds with a DAZ window. The
dForce result is saved in the scene (simulation_data on the hair's dynamic
simulation modifier), so the queue renders it with no simulation step.

Rigidity groups on a character far from the base (janua#455): Mouse King
with two hairs and a hat, the wide views. A dual lobe hair at Line
Tessellation Sides 1 (janua#457, #459): the free G8F dForce Hair Mohawk, a
scene subset that carries its own Genesis 8 Female - loaded alone as the
figure (HAIR_SUBSETS: hair views), or as the item on Genesis 8.1, where the
build script fits the hair to the figure and removes the base the subset
brought. A scene's variant is settings by DZ__SPS_ channel label, or a
function of the scene (sides, no transmission, the tone mapper's Gamma:
janua#460).

A build whose figure or item is not installed in the content library is
skipped (Duchess dForce Hair for janua#243, 2026-12-07).

Store content: the scenes stay out of git (BUILD / SCENES below are in
~/Library/Caches/orbis/janua-refs), and so do their renders.
"""
import sys as _sys
if any(a in ('-h', '--help') for a in _sys.argv[1:]):
    print(__doc__)
    _sys.exit(0)
import copy, importlib.util, json, math, os, subprocess, sys, urllib.parse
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
CORPORATE = 'People/Genesis 8 Female/Hair/dForce Corporate Hair/dForce Corporate Hair G8F.duf'
DUCHESS = 'People/Genesis 8 Female/Hair/PhilW/Duchess dForce Hair/Duchess Hair G8F.duf'
ALEXA = 'People/Genesis 8 Female/Hair/dForce Alexa Hair/Alexa Hair.duf'
DAVIT = 'People/Genesis 8 Male/Characters/Redz Davit HD Genesis 8.1 Male.duf'
BRAIDS = 'People/Genesis 8 Female/Hair/Toyen/Cute Braids/Cute Braids.duf'
MOUSE_KING = 'People/Genesis 8 Male/Characters/Mouse King.duf'
MOHAWK = 'People/Genesis 8 Female/Hair/Strand-Based Hair Samples/G8F dForce Hair Mohawk.duf'
# Scene subsets that are a hair on its own figure: built as the figure,
# framed as hair.
HAIR_SUBSETS = {MOHAWK}
BRAID_POSES = 'People/Genesis 8 Female/Hair/Toyen/Cute Braids/Pose Presets/Cute Braids '
# janua#241's poses, bone: DAZ X / Y / Z rotation (degrees): bent forward
# 75 degrees over abdomen and chest; neck and head turned 70 degrees.
FWD = {'abdomenLower': (20, 0, 0), 'abdomenUpper': (20, 0, 0), 'chestLower': (20, 0, 0), 'chestUpper': (15, 0, 0)}
TURN = {'neckLower': (0, 25, 0), 'neckUpper': (0, 20, 0), 'head': (0, 25, 0)}
# janua#444: DAZ's default timeline stabilizes for 1 s after the pose's 1 s
# transition; 4 s tells hair at rest from hair still falling.
LONG = {'Stabilization Time': 4}
# build: (figure, item or None - or (item, the item's own pose preset) -,
# pose file or bone rotations or None, simulate: False, True or simulation
# settings by label)
BUILDS = {
    'alexa': (G81F, ALEXA, None, False),
    'alexa-sim': (G81F, ALEXA, None, True),
    'fringe': (G81F, 'People/Genesis 8.1 Female/Hair/dforce Fringe Benefits Hair/dforce Fringe Benefits Hair.duf', None, False),
    'pixie': (G81F, 'People/Genesis 8 Female/Hair/Messy Pixie Cut Hair/Messy Pixie Cut Hair.duf', None, False),
    'corporate': (G81F, CORPORATE, None, False),
    'corporate-sim': (G81F, CORPORATE, None, True),
    'duchess': (G81F, DUCHESS, None, False),
    'duchess-sim': (G81F, DUCHESS, None, True),
    'kneel': (G81F, None, 'People/Genesis 8 Female/Poses/Base Poses/Base Pose Kneeling A.duf', False),
    'alexa-fwd-sim': (G81F, ALEXA, FWD, True),
    'alexa-turn-sim': (G81F, ALEXA, TURN, True),
    'davit': (DAVIT, None, None, False),
    'alexa-sim-long': (G81F, ALEXA, None, LONG),
    'alexa-fwd-sim-long': (G81F, ALEXA, FWD, LONG),
    # janua#379: a hair with a bone chain per braid, as it loads and under
    # three of its own pose presets (unsimulated: where the bones put it).
    'braids': (G81F, BRAIDS, None, False),
    'braids-back': (G81F, (BRAIDS, BRAID_POSES + 'Braids Back.duf'), None, False),
    'braids-lback': (G81F, (BRAIDS, BRAID_POSES + 'LBraid Back.duf'), None, False),
    'braids-windfwd': (G81F, (BRAIDS, BRAID_POSES + 'WindFwd.duf'), None, False),
    # janua#455: what DAZ does with rigidity groups on a character far from
    # the base (locks with transform nodes, scale modes, a group without
    # weights).
    'mk-ardamir': (MOUSE_KING, 'People/Genesis 8 Male/Hair/Ardamir Hair/Ardamir Hair Genesis 8 Male.duf', None, False),
    'mk-ponytail': (MOUSE_KING, 'People/Genesis 8 Male/Hair/Daz Originals/HS Daniel Ponytail Hair/HS DP Hair G8M.duf', None, False),
    'mk-fedora': (MOUSE_KING, 'People/Genesis 8 Male/Accessories/Fun Mardi Gras Mix and Match/Fun Mardi Gras Male Fedora.duf', None, False),
    # janua#455, second round: DAZ left Ardamir G8M-shaped on Mouse King but
    # fitted the ponytail and the fedora. A large hair without rigidity
    # groups and a hair with per-lock groups tell which rule it is.
    'mk-marty': (MOUSE_KING, 'People/Genesis 8 Male/Hair/Marty Mane Hair/Marty Mane Hair Gen8 Male.duf', None, False),
    'mk-osher': (MOUSE_KING, 'People/Genesis 8 Male/Hair/Osher Hair/Osher Hair.duf', None, False),
    # janua#457: the subset as it ships (Render Line Tessellation Sides 1,
    # in the product's own file), on its own Genesis 8 Female;
    # janua#459: the same hair on Genesis 8.1.
    'mohawk': (MOHAWK, None, None, False),
    'mohawk-g81': (G81F, MOHAWK, None, False),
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
HAIR_VIEWS = {'front': ((0.0, 12.0, 75.0), 0.0), 'back': ((0.0, 12.0, -75.0), 180.0), 'left': ((75.0, 12.0, 0.0), 90.0),
              'front-wide': ((0.0, -10.0, 150.0), 0.0), 'left-wide': ((150.0, -10.0, 0.0), 90.0),
              'back-wide': ((0.0, -10.0, -150.0), 180.0)}
def notr(d):
    """No transmission on the dual lobe hair surfaces (janua#457)."""
    hits = 0
    for m in d['scene']['materials']:
        for e in m.get('extra', []):
            for c in e.get('channels') or []:
                if c['channel']['id'] in ('Root Transmission Color', 'Tip Transmission Color'):
                    c['channel']['current_value'] = [0.0, 0.0, 0.0]
                    hits += 1
    assert hits, 'no transmission colour on any surface'
    return hits


def gamma(g):
    """The tone mapper's Gamma (janua#460)."""
    def run(d):
        chan(hairset.lib_node(d, label='Tonemapper Options'), 'Gamma', g, d)
        return g
    return run


# scene: (build, variant - settings by DZ__SPS_ channel label, a function of
# the scene, or None -, views[, image size])
SCENE_LIST = {
    'Janua-i184-Alexa': ('alexa', None, ('front', 'back')),
    'Janua-i184-Alexa-sim': ('alexa-sim', None, ('front', 'back')),
    'Janua-i167-Fringe': ('fringe', None, ('front', 'back')),
    'Janua-i167-Fringe-hpg0': ('fringe', {'PR Hairs (Per Guide)': 0}, ('front', 'back')),
    'Janua-i167-Fringe-tipsep0': ('fringe', {'PR Hair Tip Separation': 0.0}, ('front',)),
    'Janua-i245-MessyPixie': ('pixie', None, ('front', 'back')),
    'Janua-i243-Corporate': ('corporate', None, ('front', 'back')),
    'Janua-i243-Corporate-sim': ('corporate-sim', None, ('front', 'back')),
    'Janua-i243-Duchess': ('duchess', None, ('front', 'back')),
    'Janua-i243-Duchess-sim': ('duchess-sim', None, ('front', 'back')),
    'Janua-i179-G81-KneelingA': ('kneel', None, ('side', 'back')),
    'Janua-i241-Alexa-sim': ('alexa-sim', None, ('front', 'left')),
    'Janua-i241-Alexa-fwd-sim': ('alexa-fwd-sim', None, ('front-wide', 'left-wide')),
    'Janua-i241-Alexa-turn-sim': ('alexa-turn-sim', None, ('front', 'left')),
    'Janua-i432-Davit': ('davit', None, ('front', 'portrait'), (600, 900)),
    'Janua-i444-Alexa-sim-long': ('alexa-sim-long', None, ('front', 'left')),
    'Janua-i444-Alexa-fwd-sim-long': ('alexa-fwd-sim-long', None, ('front-wide', 'left-wide')),
    'Janua-i379-Braids': ('braids', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i379-Braids-back': ('braids-back', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i379-Braids-lback': ('braids-lback', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i379-Braids-windfwd': ('braids-windfwd', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i455-MouseKing-Ardamir': ('mk-ardamir', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i455-MouseKing-Ponytail': ('mk-ponytail', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i455-MouseKing-Fedora': ('mk-fedora', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i455-MouseKing-Marty': ('mk-marty', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i455-MouseKing-Osher': ('mk-osher', None, ('front-wide', 'left-wide', 'back-wide')),
    'Janua-i457-Mohawk-T1': ('mohawk', None, ('front', 'left', 'back')),
    'Janua-i457-Mohawk-T2': ('mohawk', lambda d: hairset.sides(d, 2), ('front', 'left', 'back')),
    'Janua-i457-Mohawk-T1-notr': ('mohawk', notr, ('front', 'left', 'back')),
    'Janua-i459-Mohawk-G81': ('mohawk-g81', None, ('front', 'left', 'back')),
    'Janua-i460-Davit-g18': ('davit', gamma(1.8), ('front',), (600, 900)),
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
                    item_arg(item), pose_arg(pose),
                    sim_arg(sim), f'{SUN_PITCH:.4f}', f'{SUN_YAW:.4f}', out, '--'], env=env, check=False)
    log = open(done).read() if os.path.exists(done) else 'no .done'
    print(f'{name}: {log.strip()}')
    if not log.startswith('saved 0'):
        sys.exit(f'{name}: build failed')
    return out


def item_arg(item):
    """The item's path, <item>|<its pose preset>, or - for none."""
    if isinstance(item, tuple):
        return '|'.join(os.path.join(LIB, f) for f in item)
    return os.path.join(LIB, item) if item else '-'


def pose_arg(pose):
    """A pose file's path, or bone rotations as bones:<bone>=<x>/<y>/<z>,..."""
    if isinstance(pose, dict):
        return 'bones:' + ','.join(f'{b}={x}/{y}/{z}' for b, (x, y, z) in pose.items())
    return os.path.join(LIB, pose) if pose else '-'


def sim_arg(sim):
    """0, 1, or 1:<label>=<value>,... with simulation settings."""
    if isinstance(sim, dict):
        return '1:' + ','.join(f'{k}={v}' for k, v in sim.items())
    return '1' if sim else '0'


def report(path):
    out = {}
    for line in open(path + '.done'):
        k, _, v = line.strip().partition(' ')
        if k in ('light_dir', 'head', 'figure_box'):
            out[k] = [float(x) for x in v.split()]
    return out


LIBRARY = os.environ.get('ORBIS_LIBRARY', '/Volumes/Data/DAZ 3D/Studio/My Library')
WORLD_HDR = '/Runtime/Textures/ORBIS/janua-world.hdr'


def world_hdr():
    """A 64 x 32 Radiance RGBE of the constant WORLD colour (exponent -1:
    each channel = (m + 0.5) / 512, within 0.001 of WORLD)."""
    p = os.path.join(LIBRARY, WORLD_HDR.lstrip('/'))
    texel = bytes([round(c * 512 - 0.5) for c in WORLD] + [127])
    data = b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 32 +X 64\n' + texel * (64 * 32)
    if not os.path.exists(p) or open(p, 'rb').read() != data:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'wb').write(data)
    return p


def chan(n, cid, value, d=None, extra=None):
    """Set a node-library channel and, with the scene `d`, the same channel
    where a scene instance of that node overrides it (`extra`: more keys)."""
    hairset.node_channel(n, cid, value)
    if d is None:
        return
    for inst in d['scene']['nodes']:
        if inst.get('url', '').split('#')[-1] not in (n['id'], urllib.parse.quote(n['id'])):
            continue
        for e in inst.get('extra', []):
            for c in e.get('channels') or []:
                if c['channel']['id'] == cid:
                    c['channel']['current_value'] = value
                    c['channel'].update(extra or {})
    if extra:
        for e in n.get('extra', []):
            for c in e.get('channels') or []:
                if c['channel']['id'] == cid:
                    c['channel'].update(extra)


def setup(d, rep, size):
    """Light, dome, tone mapper and image size, the same in every scene."""
    got = rep['light_dir']
    assert sum(a * b for a, b in zip(got, SUN_DIR)) > 0.999, f'light direction {got}, wanted {SUN_DIR}'
    light = hairset.lib_node(d, kind='light')
    chan(light, 'Photometric Mode', False, d)
    chan(light, 'Intensity', SUN_INTENSITY, d)
    chan(light, 'Color', [1.0, 1.0, 1.0], d)
    tm = hairset.lib_node(d, label='Tonemapper Options')
    chan(tm, 'Exposure Value', EV, d)
    chan(tm, 'Aperture', 8.0, d)
    chan(tm, 'Film ISO', 100.0, d)
    chan(tm, 'Shutter Speed', 2 ** EV / 64, d)
    env = hairset.lib_node(d, label='Environment Options')
    chan(env, 'Environment Mode', 0, d)
    chan(env, 'Environment Intensity', 1.0, d)
    chan(env, 'Environment Map', 1.0, d, {'image_file': WORLD_HDR})
    chan(env, 'Environment Tint', [1.0, 1.0, 1.0], d)
    d['image_library'] = [i for i in d.get('image_library', []) if 'RuinsB' not in i['map'][0]['url'] and i['id'] != 'janua-world.hdr'] + [
        {'id': 'janua-world.hdr', 'name': 'janua-world.hdr', 'map_gamma': 1, 'map_type': 'LatLong', 'map': [{'url': WORLD_HDR, 'label': 'janua-world.hdr'}]}]
    chan(env, 'Draw Dome', True, d)
    chan(env, 'Draw Ground', False, d)
    ro = next(x for x in d['scene']['extra'] if x.get('type') == 'studio_render_settings')['render_options']
    ro['imageSize'] = list(size)
    ro['aspect_ratio'] = aspect(size)


def aspect(size):
    g = math.gcd(*size)
    return [size[0] // g, size[1] // g]


def camera(d, pos, yaw, size):
    cam = hairset.lib_node(d, kind='camera')
    hairset.transform(cam, pos, (0.0, yaw, 0.0))
    chan(cam, 'Focal Length', FOCAL, d)
    chan(cam, 'Frame Width', FRAME_WIDTH, d)
    chan(cam, 'DOF', False, d)
    chan(cam, 'Pixel Size', list(size), d)
    chan(cam, 'Aspect Ratio', aspect(size), d)
    chan(cam, 'Dimension Preset', 'Custom', d)


def view(rep, v, body, size):
    if not body:
        off, yaw = HAIR_VIEWS[v]
        h = rep['head']
        return [h[i] + off[i] for i in range(3)], yaw
    # Full body: level at the box's centre, the box (10 % margin) in frame.
    b = rep['figure_box']
    lo, hi = b[:3], b[3:]
    c = [(a + z) / 2 for a, z in zip(lo, hi)]
    tan_v = FRAME_WIDTH / 2 / FOCAL
    tan_w = tan_v * size[0] / size[1]
    height = hi[1] - lo[1]
    if v == 'portrait':  # head and chest, from the front
        h = rep['head']
        return [h[0], h[1] - 10.0, hi[2] + 35.0 / tan_v * 1.1], 0.0
    if v == 'side':  # from the figure's left (+x), looking along -x
        width, depth = hi[2] - lo[2], hi[0] - lo[0]
        dist = max(height / 2 / tan_v, width / 2 / tan_w) * 1.1 + depth / 2
        return [c[0] + dist, c[1], c[2]], 90.0
    width, depth = hi[0] - lo[0], hi[2] - lo[2]
    dist = max(height / 2 / tan_v, width / 2 / tan_w) * 1.1 + depth / 2
    if v == 'front':
        return [c[0], c[1], c[2] + dist], 0.0
    return [c[0], c[1], c[2] - dist], 180.0


def main():
    force, rebuild = '--force' in sys.argv, '--rebuild' in sys.argv
    picked = [a for a in sys.argv[1:] if not a.startswith('--')]
    os.makedirs(SCENES, exist_ok=True)
    world_hdr()
    bases = {}
    for scene, (b, settings, views, *rest) in SCENE_LIST.items():
        if picked and b not in picked and scene not in picked:
            continue
        size = rest[0] if rest else SIZE
        files = [BUILDS[b][0]] + list(BUILDS[b][1] if isinstance(BUILDS[b][1], tuple) else [BUILDS[b][1]])
        missing = [f for f in files if f and not os.path.exists(os.path.join(LIB, f))]
        if missing:
            print(f'skipped {scene}: {missing[0]} is not installed in {LIB}')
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
            setup(d, rep, size)
            if callable(settings):
                print(f'  {name}: variant {settings(d)}')
            elif settings:
                print(f'  {name}: {hairset.sps_set(d, {k: (lambda old, x=x: x) for k, x in settings.items()})} surface channels')
            pos, yaw = view(rep, v, BUILDS[b][1] is None and BUILDS[b][0] not in HAIR_SUBSETS, size)
            camera(d, pos, yaw, size)
            d['asset_info']['id'] = f'/Scenes/{name}.duf'
            duf_camera.ensure(d)
            duf_io.save(dst, d)
            print(f'wrote {dst}: camera {[round(x, 1) for x in pos]} yaw {yaw}')


if __name__ == '__main__':
    main()
