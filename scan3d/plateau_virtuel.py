"""Compose un plateau de démonstration (38 × 28 × 5,5 cm) à partir d'un ingrédient scanné, puis l'exporte en GLB pour le site.

Prototype de la méthode « bibliothèque d'ingrédients → composition » : l'ingrédient scanné est copié (copies liées, un seul
maillage dans le fichier), les autres éléments sont des formes simples en attendant leurs scans.
Usage : blender --background --python scan3d/plateau_virtuel.py -- <ingredient.usdz|.glb> <sortie.glb>
"""
import math
import os
import random
import sys

import bpy
import mathutils

entree, sortie = sys.argv[sys.argv.index('--') + 1:][:2]
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)


def matiere(nom, couleur, rugosite=0.6):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*couleur, 1)
    bsdf.inputs['Roughness'].default_value = rugosite
    return m


def pave(nom, dims, centre, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centre)
    ob = bpy.context.active_object
    ob.name, ob.scale = nom, dims
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    return ob


# La boîte : fond et quatre parois en bois clair, papier kraft dedans.
L, P, H, e = 0.38, 0.28, 0.055, 0.008
bois, kraft = matiere('bois', (0.62, 0.45, 0.28), 0.75), matiere('kraft', (0.80, 0.68, 0.50), 0.9)
pave('fond', (L, P, e), (0, 0, e / 2), bois)
pave('papier', (L - 2 * e, P - 2 * e, 0.001), (0, 0, e + 0.0005), kraft)
for nom, dims, centre in [('paroi-avant', (L, e, H), (0, -P / 2 + e / 2, H / 2)), ('paroi-arriere', (L, e, H), (0, P / 2 - e / 2, H / 2)),
                          ('paroi-gauche', (e, P - 2 * e, H), (-L / 2 + e / 2, 0, H / 2)), ('paroi-droite', (e, P - 2 * e, H), (L / 2 - e / 2, 0, H / 2))]:
    pave(nom, dims, centre, bois)
sol = e + 0.001

# L'ingrédient scanné, ramené à 3 cm et posé sur le papier.
avant = set(bpy.data.objects)
if entree.lower().endswith(('.usdz', '.usd', '.usdc')):
    bpy.ops.wm.usd_import(filepath=entree)
else:
    bpy.ops.import_scene.gltf(filepath=entree)
scan = next(ob for ob in bpy.data.objects if ob not in avant and ob.type == 'MESH')
scan.parent = None
coins = [scan.matrix_world @ mathutils.Vector(c) for c in scan.bound_box]
taille = max(max(c[i] for c in coins) - min(c[i] for c in coins) for i in range(3))
scan.scale = [s * 0.03 / taille for s in scan.scale]
bpy.ops.object.select_all(action='DESELECT')
scan.select_set(True)
bpy.context.view_layer.objects.active = scan
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
coins = [mathutils.Vector(c) for c in scan.bound_box]
centre = sum(coins, mathutils.Vector()) / 8
bas = min(c.z for c in coins)
for ob in list(bpy.data.objects):
    if ob not in avant and ob is not scan:
        bpy.data.objects.remove(ob)


def poser(ob, x, y, z):
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, random.uniform(0, 2 * math.pi))


# Zone gauche : 12 « tomates » (copies liées du scan).
for i in range(4):
    for j in range(3):
        copie = scan if (i, j) == (0, 0) else scan.copy()
        if copie is not scan:
            bpy.context.scene.collection.objects.link(copie)
        poser(copie, -0.15 + i * 0.033 - centre.x + random.uniform(-0.003, 0.003), -0.075 + j * 0.075 - centre.y, sol - bas)

# Zone centrale : cubes de fromage. Zone droite : radis et feuilles.
fromage = matiere('fromage', (0.93, 0.78, 0.38), 0.5)
bpy.ops.mesh.primitive_cube_add(size=0.026)
cube = bpy.context.active_object
cube.data.materials.append(fromage)
for i in range(3):
    for j in range(3):
        c = cube if (i, j) == (0, 0) else cube.copy()
        if c is not cube:
            bpy.context.scene.collection.objects.link(c)
        poser(c, -0.005 + i * 0.034, -0.07 + j * 0.07, sol + 0.013)
rose, vert = matiere('radis', (0.78, 0.16, 0.30), 0.45), matiere('feuille', (0.25, 0.50, 0.18), 0.6)
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.013)
radis = bpy.context.active_object
radis.scale = (1, 1, 0.85)
bpy.ops.object.shade_smooth()
radis.data.materials.append(rose)
bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.02)
feuille = bpy.context.active_object
feuille.scale = (1, 0.45, 0.08)
feuille.data.materials.append(vert)
for i in range(2):
    for j in range(4):
        r = radis if (i, j) == (0, 0) else radis.copy()
        if r is not radis:
            bpy.context.scene.collection.objects.link(r)
        poser(r, 0.11 + i * 0.045, -0.09 + j * 0.06, sol + 0.011)
        f = feuille if (i, j) == (0, 0) else feuille.copy()
        if f is not feuille:
            bpy.context.scene.collection.objects.link(f)
        poser(f, 0.13 + i * 0.045 + random.uniform(-0.01, 0.01), -0.06 + j * 0.06, sol + 0.003)

bpy.ops.export_scene.gltf(filepath=sortie, export_format='GLB', export_image_format='JPEG', export_jpeg_quality=85,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6, export_apply=True)
print(f'PLATEAU {len(bpy.data.objects)} objets, fichier {os.path.getsize(sortie) / 1e6:.2f} Mo')
