"""Essai de la chaîne sans vraies photos : Blender photographie un objet virtuel texturé comme le demande le cahier des charges
(3 tours à 10-15°, 30° et 60° tous les 15°, puis le dessus), pour vérifier ensuite la reconstruction (scan3d/reconstruire.swift).

Usage : blender --background --python scan3d/essai_synthetique.py -- <dossier de sortie> [--video]
  --video : plateau tournant filmé à la place des photos, trois vidéos MP4 (tour bas, milieu, haut) de 5 s chacune,
            pour éprouver scan3d/video-vers-photos.swift.
"""
import math
import sys

import bpy

options = sys.argv[sys.argv.index('--') + 1:]
sortie = options[0]
video = '--video' in options
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items} else 'BLENDER_EEVEE'
scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 92

# Objet : une « tomate » bosselée, texturée par un bruit coloré (la photogrammétrie a besoin de motifs).
bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1)
objet = bpy.context.active_object
objet.scale = (1, 1, 0.82)
bpy.ops.object.shade_smooth()
deplacement = objet.modifiers.new('bosses', 'DISPLACE')
texture = bpy.data.textures.new('bosses', 'CLOUDS')
texture.noise_scale = 0.35
deplacement.texture, deplacement.strength = texture, 0.08
mat = bpy.data.materials.new('peau')
mat.use_nodes = True
noeuds, liens = mat.node_tree.nodes, mat.node_tree.links
bsdf = noeuds['Principled BSDF']
bruit = noeuds.new('ShaderNodeTexNoise')
bruit.inputs['Scale'].default_value = 18
bruit.inputs['Detail'].default_value = 8
rampe = noeuds.new('ShaderNodeValToRGB')
rampe.color_ramp.elements[0].color = (0.45, 0.04, 0.03, 1)
rampe.color_ramp.elements[1].color = (0.95, 0.55, 0.25, 1)
liens.new(bruit.outputs['Fac'], rampe.inputs['Fac'])
liens.new(rampe.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = 0.7
objet.data.materials.append(mat)

# Sol gris mat, lumière douce (deux grandes sources) et fond gris clair, comme dans le studio décrit.
bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, -0.85))
sol = bpy.data.materials.new('sol')
sol.use_nodes = True
sol.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.6, 0.6, 0.6, 1)
bpy.context.active_object.data.materials.append(sol)
for x in (-4, 4):
    bpy.ops.object.light_add(type='AREA', location=(x, -4, 4))
    lampe = bpy.context.active_object
    lampe.data.energy, lampe.data.size = 900, 4
    lampe.rotation_euler = (math.radians(45), 0, math.radians(-45 if x > 0 else 45))
monde = bpy.data.worlds.new('fond')
monde.use_nodes = True
monde.node_tree.nodes['Background'].inputs['Color'].default_value = (0.7, 0.7, 0.7, 1)
monde.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
scene.world = monde

bpy.ops.object.camera_add()
camera = bpy.context.active_object
camera.data.lens = 50
scene.camera = camera
cible = bpy.data.objects.new('cible', None)
scene.collection.objects.link(cible)
contrainte = camera.constraints.new('TRACK_TO')
contrainte.target, contrainte.track_axis, contrainte.up_axis = cible, 'TRACK_NEGATIVE_Z', 'UP_Y'

numero = 0
def photo(elevation, azimut, distance=5.5):
    global numero
    e, a = math.radians(elevation), math.radians(azimut)
    camera.location = (distance * math.cos(e) * math.sin(a), -distance * math.cos(e) * math.cos(a), distance * math.sin(e))
    numero += 1
    scene.render.filepath = f'{sortie}/IMG_{numero:04d}.jpg'
    bpy.ops.render.render(write_still=True)

if video:
    # Plateau tournant : la caméra reste fixe, l'objet fait un tour complet par vidéo.
    scene.render.resolution_x, scene.render.resolution_y = 1280, 960
    scene.render.fps, scene.frame_start, scene.frame_end = 30, 1, 150
    if hasattr(scene.render.image_settings, 'media_type'):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format, scene.render.ffmpeg.codec = 'MPEG4', 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    objet.rotation_euler = (0, 0, 0)
    objet.keyframe_insert('rotation_euler', index=2, frame=1)
    objet.rotation_euler = (0, 0, math.radians(360 * 149 / 150))
    objet.keyframe_insert('rotation_euler', index=2, frame=150)
    for courbe in (objet.animation_data.action.fcurves if hasattr(objet.animation_data.action, 'fcurves') else []):
        for point in courbe.keyframe_points:
            point.interpolation = 'LINEAR'
    for n, elevation in enumerate((12, 30, 60), start=1):
        e = math.radians(elevation)
        camera.location = (0, -5.5 * math.cos(e), 5.5 * math.sin(e))
        scene.render.filepath = f'{sortie}/tour{n}.mp4'
        bpy.ops.render.render(animation=True)
    print(f'3 vidéos écrites dans {sortie}')
    sys.exit(0)

for elevation in (12, 30, 60):                 # 3 tours, une photo tous les 15°
    for pas in range(24):
        photo(elevation, pas * 15)
for pas in range(10):                          # le dessus
    photo(85, pas * 36)
print(f'{numero} photos écrites dans {sortie}')
