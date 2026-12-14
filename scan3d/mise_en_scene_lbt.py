# Mise en scène d'un objet scanné, décors La Belle Table, avec éclairages et objets réels (Poly Haven, CC0).
# blender --background --python scan3d/mise_en_scene_lbt.py -- <modele.usdz> <sortie.png> <creme|yacht|riviera> [taille_cm] [rotation_hdri_deg] [trois-quarts|dessus|rasante|diagonale|gros-plan]
# Bibliothèque de décors (HDRI, textures, objets ; hors Git) : SCAN3D_BIBLIOTHEQUE, sinon Scans 3D/bibliotheque de La Belle Table.
# Variables : APERCU=1 (1050 × 750, 96 passes), HD=1 (3000 × 2140) ; sinon 1500 × 1070, 160 passes.
import bpy, sys, math, os
import numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:]
src, sortie, amb = a[0], a[1], a[2]
VAR = a[5] if len(a) > 5 else 'trois-quarts'  # trois-quarts | dessus | rasante | diagonale | gros-plan
B = os.environ.get('SCAN3D_BIBLIOTHEQUE') or os.path.join(os.environ.get('ATELIER_LBT') or os.path.expanduser('~/Documents/Travail/La Belle Table'), 'Scans 3D/bibliotheque')
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1,)
BRIQUE, NUIT, OR = lin('#B5341F'), lin('#0E2131'), lin('#C6A46C')

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.wm.usd_import(filepath=src)
plat = [o for o in sc.objects if o.type == 'MESH'][0]
bpy.context.view_layer.objects.active = plat; plat.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bb = [plat.matrix_world @ Vector(c) for c in plat.bound_box]
mn = Vector([min(p[i] for p in bb) for i in range(3)]); mx = Vector([max(p[i] for p in bb) for i in range(3)])
plat.location = Vector((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))
r = max(mx.x - mn.x, mx.y - mn.y) / 2; H = mx.z - mn.z
PLAT = H < 0.35 * 2 * r
HX, HY = (mx.x - mn.x) / 2, (mx.y - mn.y) / 2
if VAR == 'diagonale':
    plat.rotation_euler.z = math.radians(-32); HX = HY = r * 0.95
TAILLE_CM = float(a[3]) if len(a) > 3 else (38 if PLAT else 8)
cm = 2 * r / TAILLE_CM
ROT_HDRI = math.radians(float(a[4])) if len(a) > 4 else 0

# Netteté : masque flou sur la texture de couleur du scan (accentue le détail déjà présent, n'en invente pas).
for img in bpy.data.images:
    if 'tex' in img.name.lower() and img.size[0] >= 1024:
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4)
        rgb = px[:, :, :3]
        flou = (rgb + np.roll(rgb, 1, 0) + np.roll(rgb, -1, 0) + np.roll(rgb, 1, 1) + np.roll(rgb, -1, 1)) / 5
        flou = (flou + np.roll(flou, 1, 0) + np.roll(flou, -1, 0) + np.roll(flou, 1, 1) + np.roll(flou, -1, 1)) / 5
        px[:, :, :3] = np.clip(rgb + 0.9 * (rgb - flou), 0, 1)
        img.pixels.foreach_set(px.ravel()); img.update()
        print('netteté', img.name, w, h)

def pbr(nom, dossier, echelle_cm, teinte=None, rugo_mult=1.0, unie=None):
    m = bpy.data.materials.new(nom); m.use_nodes = True; n = m.node_tree.nodes; L = m.node_tree.links
    b = n['Principled BSDF']
    tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping'); s = 1 / (echelle_cm * cm)
    mp.inputs['Scale'].default_value = (s, s, s); L.new(tc.outputs['Object'], mp.inputs['Vector'])
    def carte(f, col):
        t = n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{B}/textures/{dossier}/{f}.jpg')
        if not col: t.image.colorspace_settings.name = 'Non-Color'
        L.new(mp.outputs['Vector'], t.inputs['Vector']); return t
    d = carte('Diffuse', True)
    if unie:
        b.inputs['Base Color'].default_value = unie
    elif teinte:
        mix = n.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1
        L.new(d.outputs['Color'], mix.inputs['A']); mix.inputs['B'].default_value = teinte; L.new(mix.outputs['Result'], b.inputs['Base Color'])
    else:
        L.new(d.outputs['Color'], b.inputs['Base Color'])
    rg = carte('Rough', False); mt = n.new('ShaderNodeMath'); mt.operation = 'MULTIPLY'; mt.inputs[1].default_value = rugo_mult
    L.new(rg.outputs['Color'], mt.inputs[0]); L.new(mt.outputs['Value'], b.inputs['Roughness'])
    nm = carte('nor_gl', False); nn = n.new('ShaderNodeNormalMap'); L.new(nm.outputs['Color'], nn.inputs['Color']); L.new(nn.outputs['Normal'], b.inputs['Normal'])
    return m

def plan(taille, loc, rot=(0, 0, 0), m=None):
    bpy.ops.mesh.primitive_plane_add(size=taille, location=loc, rotation=rot); o = bpy.context.object
    if m: o.data.materials.append(m)
    return o

EMPRISES = []  # (centre, rayon) des objets posés sur la table
def objet(nom, pos, rot_deg=0, garder=None, echelle=1.0, z0=0.0, libre=True):
    """Importe un modèle Poly Haven (en mètres) à l'échelle réelle, posé sur la table en pos."""
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f'{B}/modeles/{nom}/{nom}.gltf')
    neufs = [o for o in bpy.data.objects if o not in avant]
    if garder is not None:
        mesh = sorted([o for o in neufs if o.type == 'MESH'], key=lambda o: o.name)
        for i, o in enumerate(mesh):
            if i not in garder: bpy.data.objects.remove(o)
        neufs = [o for o in bpy.data.objects if o not in avant]
    racine = bpy.data.objects.new(nom + '_racine', None); sc.collection.objects.link(racine)
    for o in neufs:
        if o.parent is None: o.parent = racine
    racine.scale = (100 * cm * echelle,) * 3; racine.rotation_euler.z = math.radians(rot_deg)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in neufs if o.type == 'MESH' for c in o.bound_box]
    zmin = min(p.z for p in pts); cx = sum(p.x for p in pts) / len(pts); cy = sum(p.y for p in pts) / len(pts)
    ro = max(max(p.x for p in pts) - min(p.x for p in pts), max(p.y for p in pts) - min(p.y for p in pts)) / 2
    cible = Vector((pos.x, pos.y, 0))
    if libre:  # écarter de l'emprise du plateau et des autres objets, avec 2 cm de marge
        marge = 2 * cm
        for _ in range(60):
            bouge = False
            hx, hy = HX + ro + marge, HY + ro + marge
            if abs(cible.x) < hx and abs(cible.y) < hy:
                dirv = Vector((cible.x, cible.y, 0)).normalized() if cible.length > 1e-6 else Vector((0, -1, 0))
                cible += dirv * 1.5 * cm; bouge = True
            for c0, r0 in EMPRISES:
                ecart = Vector((cible.x - c0.x, cible.y - c0.y, 0))
                if ecart.length < ro + r0 + marge:
                    cible += (ecart.normalized() if ecart.length > 1e-6 else Vector((1, 0, 0))) * 1.5 * cm; bouge = True
            if not bouge: break
        EMPRISES.append((cible.copy(), ro))
    racine.location = Vector((cible.x - cx, cible.y - cy, -zmin + z0 * cm))
    return racine

def lampe(nom, pos, energie, couleur, taille, typ='AREA', viser=Vector((0, 0, 0))):
    l = bpy.data.lights.new(nom, typ); l.energy = energie; l.color = couleur[:3]
    if typ == 'AREA': l.size = taille
    elif typ == 'SPOT': l.spot_size = taille; l.spot_blend = 0.8
    else: l.shadow_soft_size = taille
    o = bpy.data.objects.new(nom, l); sc.collection.objects.link(o); o.location = pos
    o.rotation_euler = (viser - o.location).to_track_quat('-Z', 'Y').to_euler(); return o

def ciel(fichier, force, visible=True, rot=0):
    w = bpy.data.worlds.new('w'); w.use_nodes = True; sc.world = w; n = w.node_tree.nodes; L = w.node_tree.links
    env = n.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(f'{B}/hdri/{fichier}.hdr')
    tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value[2] = rot
    L.new(tc.outputs['Generated'], mp.inputs['Vector']); L.new(mp.outputs['Vector'], env.inputs['Vector'])
    bg = n['Background']; L.new(env.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = force
    if not visible:  # éclaire la scène sans apparaître derrière
        lp = n.new('ShaderNodeLightPath'); mx = n.new('ShaderNodeMixShader'); fond = n.new('ShaderNodeBackground')
        fond.inputs['Color'].default_value = (0, 0, 0, 1)
        out = n['World Output']; L.new(lp.outputs['Is Camera Ray'], mx.inputs['Fac']); L.new(bg.outputs['Background'], mx.inputs[1]); L.new(fond.outputs['Background'], mx.inputs[2]); L.new(mx.outputs['Shader'], out.inputs['Surface'])

# Position des accessoires, relative à la caméra : derrière, à côté.
AZ = {'creme': 20, 'yacht': -38, 'riviera': 12}[amb]
z = math.radians(AZ)
arriere = Vector((-math.sin(z), math.cos(z), 0)); cote = Vector((math.cos(z), math.sin(z), 0))

if amb == 'creme':
    nappe = bpy.data.materials.new('nappe'); nappe.use_nodes = True; nb = nappe.node_tree.nodes['Principled BSDF']
    nb.inputs['Base Color'].default_value = lin('#EDE4D6'); nb.inputs['Roughness'].default_value = 0.85
    tx = nappe.node_tree.nodes.new('ShaderNodeTexNoise'); tx.inputs['Scale'].default_value = 3000; bp = nappe.node_tree.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.05
    nappe.node_tree.links.new(tx.outputs['Fac'], bp.inputs['Height']); nappe.node_tree.links.new(bp.outputs['Normal'], nb.inputs['Normal'])
    plan(800 * cm, (0, 0, 0), m=nappe)
    plan(800 * cm, (0, r + 60 * cm, 200 * cm), (math.radians(90), 0, 0), pbr('mur', 'beige_wall_002', 150, teinte=(0.78, 0.2, 0.12, 1)))
    ciel('brown_photostudio_02', 0.5, visible=False)
    lampe('fenetre', Vector((-r * 2.4, -r * 0.6, r * 1.6)), 2600 * cm * cm, (1, 0.93, 0.84, 1), r * 1.6, viser=Vector((0, 0, H)))
    objet('wine_bottles_01', arriere * (r * 1.0) - cote * (r * 0.75), 10, garder=[0])
    objet('wine_bottles_01', arriere * (r * 1.15) - cote * (r * 0.4), 60, garder=[1])
    objet('ceramic_vase_01', arriere * (r * 1.35) + cote * (r * 0.15), 0, echelle=0.7)
    objet('wooden_bowl_01', arriere * (r * 1.0) + cote * (r * 0.75), 0)
    bc = EMPRISES[-1][0]
    objet('lemon', bc - cote * 3 * cm, 30, z0=3, libre=False)
    objet('lemon', bc + cote * 3.5 * cm + arriere * 2 * cm, 110, z0=3, libre=False)
    objet('food_lime_01', bc - arriere * 3.5 * cm + cote * 1 * cm, 0, z0=3, libre=False)
    objet('food_pomegranate_01', arriere * (r * 0.2) + cote * (r * 1.1), 0)
    objet('lemon', arriere * (r * 0.05) + cote * (r * 1.0), 200)
    objet('food_apple_01', arriere * (r * 0.55) - cote * (r * 1.05), 0)
elif amb == 'riviera':  # Côte d'Azur à midi : mur chaulé, volet bleu, soleil filtré par un feuillage
    plan(800 * cm, (0, 0, 0), m=pbr('pierre claire', 'beige_wall_002', 120, unie=lin('#EFE7DA'), rugo_mult=0.9))
    plan(800 * cm, (0, r + 45 * cm, 200 * cm), (math.radians(90), 0, 0), pbr('chaux', 'beige_wall_002', 120, unie=lin('#F6F2EA')))
    volet = plan(1, (-r * 0.55, r + 44 * cm, 60 * cm), (math.radians(90), 0, 0), pbr('volet', 'blue_painted_planks', 60, rugo_mult=0.9))
    volet.scale = (70 * cm, 110 * cm, 1)
    ciel('illovo_beach_balcony', 0.35, visible=False, rot=math.radians(90))
    soleil = lampe('soleil', Vector((-r * 3, -r * 1.2, r * 4)), 6.0, (1, 0.93, 0.82, 1), math.radians(0.8), 'SUN')
    # feuillage entre le soleil et la table : un plan percé (motif Voronoi) qui projette des ombres de feuilles
    fe = plan(1, (-r * 0.9, -r * 0.2, r * 1.5)); fe.scale = (r * 4, r * 4, 1); fe.rotation_euler = (math.radians(20), math.radians(-30), 0)
    mf = bpy.data.materials.new('feuillage'); mf.use_nodes = True; n = mf.node_tree.nodes; L = mf.node_tree.links
    tc2 = n.new('ShaderNodeTexCoord'); mp2 = n.new('ShaderNodeMapping'); mp2.inputs['Scale'].default_value = (1, 3.2, 1); mp2.inputs['Rotation'].default_value[2] = 0.6
    L.new(tc2.outputs['Generated'], mp2.inputs['Vector'])
    vo = n.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 7; vo.inputs['Randomness'].default_value = 1; L.new(mp2.outputs['Vector'], vo.inputs['Vector']); no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 14; no.inputs['Detail'].default_value = 6
    ad = n.new('ShaderNodeMath'); ad.operation = 'ADD'; L.new(vo.outputs['Distance'], ad.inputs[0]); L.new(no.outputs['Fac'], ad.inputs[1])
    gt = n.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.56; L.new(ad.outputs['Value'], gt.inputs[0])
    tr = n.new('ShaderNodeBsdfTransparent'); df = n.new('ShaderNodeBsdfDiffuse'); df.inputs['Color'].default_value = (0.05, 0.08, 0.03, 1)
    mx_ = n.new('ShaderNodeMixShader'); L.new(gt.outputs['Value'], mx_.inputs['Fac']); L.new(df.outputs['BSDF'], mx_.inputs[1]); L.new(tr.outputs['BSDF'], mx_.inputs[2])
    L.new(mx_.outputs['Shader'], n['Material Output'].inputs['Surface']); n.remove(n['Principled BSDF'])
    fe.data.materials.append(mf); fe.visible_camera = False
    lampe('rebond', -arriere * r * 2.5 + Vector((0, 0, r)), 700 * cm * cm, (1, 1, 1, 1), r * 2.5, viser=Vector((0, 0, 0)))
    objet('potted_plant_01', arriere * (r * 1.5) + cote * (r * 0.9), 0, echelle=0.45)
    objet('wine_bottles_01', arriere * (r * 1.0) - cote * (r * 0.55), 20, garder=[0])
    objet('wooden_bowl_01', arriere * (r * 0.95) + cote * (r * 0.25), 0)
    bc = EMPRISES[-1][0]
    objet('lemon', bc - cote * 3 * cm, 30, z0=3, libre=False)
    objet('lemon', bc + cote * 3.5 * cm, 110, z0=3, libre=False)
    objet('lemon', bc + arriere * 3.5 * cm, 250, z0=3, libre=False)
    objet('lemon', arriere * (r * 0.45) + cote * (r * 1.0), 60)
    objet('food_lime_01', arriere * (r * 0.15) + cote * (r * 1.0), 0)
    objet('lemon', arriere * (r * 0.45) - cote * (r * 1.0), 140)
else:  # yacht
    plan(300 * cm, (0, 0, 0), m=pbr('pont', 'brown_planks_09', 90, rugo_mult=0.8))
    ciel('illovo_beach_balcony', 0.75, visible=True, rot=ROT_HDRI)
    lampe('soleil bas', -cote * r * 2.6 - arriere * r * 0.6 + Vector((0, 0, r * 1.5)), 4200 * cm * cm, (1, 0.88, 0.72, 1), r * 0.9, viser=Vector((0, 0, H * 0.5)))
    lampe('rebond', -arriere * r * 2.5 + Vector((0, 0, r * 1.2)), 900 * cm * cm, (1, 0.96, 0.9, 1), r * 2, viser=Vector((0, 0, 0)))
    objet('wine_bottles_01', arriere * (r * 1.0) - cote * (r * 0.6), 0, garder=[0])
    objet('wine_bottles_01', arriere * (r * 1.15) - cote * (r * 0.25), 50, garder=[2])
    objet('Lantern_01', arriere * (r * 1.1) + cote * (r * 0.75), 20, echelle=0.8)
    objet('wooden_bowl_01', arriere * (r * 0.75) + cote * (r * 0.95), 0)
    bc = EMPRISES[-1][0]
    objet('lemon', bc - cote * 3 * cm, 30, z0=3, libre=False)
    objet('food_lime_01', bc + cote * 3.5 * cm, 110, z0=3, libre=False)
    objet('lemon', bc + arriere * 3.5 * cm, 250, z0=3, libre=False)
    objet('lemon', arriere * (r * 0.05) + cote * (r * 1.0), 70)
    objet('food_lime_01', arriere * (r * 0.3) - cote * (r * 1.0), 0)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.samples = 160; sc.cycles.use_denoising = True
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices()
    for d in pr.devices: d.use = True
except Exception as e: print('gpu', e)
sc.render.resolution_x, sc.render.resolution_y = (1050, 750) if os.environ.get('APERCU') else ((3000, 2140) if os.environ.get('HD') else (1500, 1070))
if os.environ.get('APERCU'): sc.cycles.samples = 96
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = {'creme': 52, 'yacht': 46, 'riviera': 50}[amb]; cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 3.2
EL = {'creme': 24, 'yacht': 18, 'riviera': 15}[amb] if PLAT else {'creme': 14, 'yacht': 12, 'riviera': 10}[amb]
d = r * ((5.4 if amb != 'creme' else 5.6) if PLAT else 7)
e = math.radians(EL)
vise = Vector((0, 0, H * (0.9 if PLAT else 0.45)))
if amb in ('creme', 'riviera'): vise = vise + arriere * r * 0.25
if amb == 'yacht': vise = vise + arriere * r * 0.2 + Vector((0, 0, r * 0.1))
FOCUS = Vector((0, 0, H * 0.5))
if VAR == 'dessus':
    cam.data.lens = 38; cam.data.dof.use_dof = False; e = math.radians(86); d = r * 5.2; vise = Vector((0, 0, 0)) + arriere * r * 0.3
elif VAR == 'rasante':
    cam.data.lens = 70; cam.data.dof.aperture_fstop = 2.0; e = math.radians(6); d = r * 4.2; vise = Vector((0, 0, H * 1.1)) + arriere * r * 0.6
    FOCUS = -arriere * r * 0.4 + Vector((0, 0, H * 0.5))
elif VAR == 'diagonale':
    cam.data.lens = 45; e = math.radians(34); d = r * 5.0; vise = Vector((0, 0, H * 0.5)) + arriere * r * 0.35
elif VAR == 'gros-plan':
    cam.data.lens = 100; cam.data.dof.aperture_fstop = 1.8; e = math.radians(28); d = r * 2.6
    vise = Vector((0, 0, H * 0.8)) - cote * r * 0.25 - arriere * r * 0.05; FOCUS = vise
cam.location = vise + Vector((d * math.cos(e) * math.sin(z), -d * math.cos(e) * math.cos(z), d * math.sin(e)))
cam.rotation_euler = (vise - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.dof.focus_distance = (FOCUS - cam.location).length
sc.render.filepath = sortie
bpy.ops.render.render(write_still=True)
