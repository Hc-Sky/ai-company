"""Import local, depuis le checkout amont épinglé ; aucune exécution du projet tiers."""
from pathlib import Path
import json,shutil,subprocess
ROOT=Path(__file__).resolve().parents[1]
src=ROOT/'.runtime/pixel-agents-source';dst=ROOT/'vendor/pixel-agents';ui=ROOT/'interface/pixel'
assert subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True).strip()=='b1bafd02896d90d83457266575a1e8e5011ce997', 'Révision amont inattendue'
asset=src/'webview-ui/public/assets';catalog=[]
keys=['orientation','state','backgroundTiles','canPlaceOnSurfaces','canPlaceOnWalls','mirrorSide','rotationScheme','category']
for folder in (asset/'furniture').iterdir():
 if not folder.is_dir():continue
 root=json.loads((folder/'manifest.json').read_text())
 def walk(n,inherit):
  props={**inherit,**{k:n[k] for k in keys if k in n}}
  if n.get('type')=='asset':
   e={**props,**{k:n[k] for k in ['id','width','height','footprintW','footprintH']},'label':root['name'],'groupId':root['id'],'isDesk':root['category']=='desks','file':'furniture/'+n['id']+'.png'}
   if 'frame' in n:e.update(animationGroup=root['id']+'_'+props.get('orientation',''),frame=n['frame'])
   catalog.append(e);out=ui/e['file'];out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(folder/n.get('file',n['id']+'.png'),out)
  else:
   for child in n.get('members',[]):walk(child,props)
 walk(root,{})
for kind in ['characters','floors','walls']:shutil.copytree(asset/kind,ui/kind,dirs_exist_ok=True)
(ui/'catalog.json').write_text(json.dumps(catalog,separators=(',',':')))
sha=subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True).strip()
notice=f'''Pixel Agents — MIT, Copyright (c) 2026 Pablo De Lucca
https://github.com/pixel-agents-hq/pixel-agents
Pinned upstream commit: {sha}

Moteur Canvas, navigation et personnages intégrés au portail L’Atelier.
Adaptateur Paperclip et disposition du bureau développés dans ce projet.
Les terminaux, hooks Claude, serveurs et comptes Pixel Agents ne sont pas installés.
Personnages basés sur JIK-A-4, Metro City : https://jik-a-4.itch.io/metrocity-free-topdown-character-pack
Le code tiers conservé sous vendor/pixel-agents porte sa licence MIT.
'''
(ui/'NOTICE.txt').write_text(notice);shutil.copy2(src/'LICENSE',ui/'LICENSE.txt');(dst/'UPSTREAM.txt').write_text(notice)
