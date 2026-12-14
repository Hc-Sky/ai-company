"""Prépare un modèle scanné pour le site : nettoyage, allègement, export GLB compressé (objectif : moins de 3 Mo).

Usage : blender --background --python scan3d/vers_web.py -- <modele.usdz|.obj|.glb> <sortie.glb> [--triangles 40000] [--texture 2048] [--usdz <sortie.usdz>]
- garde la plus grande pièce (retire les miettes flottantes laissées par la reconstruction) ;
- centre l'objet, le pose sur le sol (z = 0), le met à l'échelle réelle si --taille-cm est donné (plus grande dimension) ;
- réduit le nombre de triangles (décimation) sans toucher à la forme visible ;
- réduit les textures et les enregistre en JPEG dans le GLB ; maillage compressé (Draco) ;
- avec --usdz, exporte aussi le même modèle allégé en USDZ (réalité augmentée sur iPhone et iPad, quelques Mo).
"""
import argparse
import sys

import bmesh
import bpy
import mathutils

argv = sys.argv[sys.argv.index('--') + 1:]
p = argparse.ArgumentParser()
p.add_argument('entree')
p.add_argument('sortie')
p.add_argument('--triangles', type=int, default=40000)
p.add_argument('--texture', type=int, default=2048)
p.add_argument('--taille-cm', type=float, default=None)
p.add_argument('--usdz', default=None)
o = p.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = o.entree.lower().rsplit('.', 1)[-1]
if ext in ('usdz', 'usd', 'usdc', 'usda'):
    bpy.ops.wm.usd_import(filepath=o.entree)
elif ext == 'obj':
    bpy.ops.wm.obj_import(filepath=o.entree)
elif ext in ('glb', 'gltf'):
    bpy.ops.import_scene.gltf(filepath=o.entree)
else:
    sys.exit(f'Format non pris en charge : {ext}')

maillages = [ob for ob in bpy.context.scene.objects if ob.type == 'MESH']
if not maillages:
    sys.exit('Aucun maillage dans le fichier.')
for ob in bpy.context.scene.objects:
    ob.select_set(ob in maillages)
bpy.context.view_layer.objects.active = maillages[0]
if len(maillages) > 1:
    bpy.ops.object.join()
objet = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
avant = len(objet.data.polygons)

# Garder la plus grande pièce connectée.
bm = bmesh.new()
bm.from_mesh(objet.data)
bm.faces.ensure_lookup_table()
vues, pieces = set(), []
for f in bm.faces:
    if f.index in vues:
        continue
    pile, piece = [f], []
    vues.add(f.index)
    while pile:
        g = pile.pop()
        piece.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in vues:
                    vues.add(h.index)
                    pile.append(h)
    pieces.append(piece)
pieces.sort(key=len, reverse=True)
miettes = [f for piece in pieces[1:] for f in piece]
if miettes:
    bmesh.ops.delete(bm, geom=miettes, context='FACES')
bm.to_mesh(objet.data)
bm.free()

# Centrer, poser au sol, mettre à l'échelle.
coins = [objet.matrix_world @ mathutils.Vector(c) for c in objet.bound_box]
mn = mathutils.Vector([min(c[i] for c in coins) for i in range(3)])
mx = mathutils.Vector([max(c[i] for c in coins) for i in range(3)])
objet.location -= mathutils.Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
bpy.ops.object.transform_apply(location=True)
if o.taille_cm:
    facteur = (o.taille_cm / 100) / max(mx - mn)
    objet.scale = (facteur, facteur, facteur)
    bpy.ops.object.transform_apply(scale=True)
    mn, mx = mn * facteur, mx * facteur  # taille affichée : celle du fichier exporté

# Décimation.
tri = sum(len(poly.vertices) - 2 for poly in objet.data.polygons)
if tri > o.triangles:
    mod = objet.modifiers.new('allegement', 'DECIMATE')
    mod.ratio = o.triangles / tri
    bpy.ops.object.modifier_apply(modifier=mod.name)
apres = len(objet.data.polygons)

# Textures réduites.
for img in bpy.data.images:
    if img.size[0] > o.texture or img.size[1] > o.texture:
        k = o.texture / max(img.size)
        img.scale(max(1, int(img.size[0] * k)), max(1, int(img.size[1] * k)))

bpy.ops.export_scene.gltf(
    filepath=o.sortie, export_format='GLB', use_selection=False,
    export_image_format='JPEG', export_jpeg_quality=85,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_apply=True,
)
import os
if o.usdz:
    # Depuis le GLB : ses textures sont déjà réduites en JPEG (exporté depuis le scan, l'USDZ garderait des PNG de 40 Mo).
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=o.sortie)
    bpy.ops.wm.usd_export(filepath=o.usdz)
    print(f'USDZ {os.path.getsize(o.usdz) / 1e6:.2f} Mo')
print(f'WEB {avant} faces -> {apres} faces, miettes retirées : {len(miettes)}, '
      f'taille {tuple(round(v, 3) for v in (mx - mn))}, fichier {os.path.getsize(o.sortie) / 1e6:.2f} Mo')
