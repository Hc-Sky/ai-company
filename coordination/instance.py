"""Identifiants propres à une machine, hors Git. Sans fichier : le laboratoire historique."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'.runtime/instance.json'
HISTORIC={'company_id':'82309ef1-d0f8-4d02-9082-ee43d1aa8cda',
          'inbox_project_id':'fe1f617c-306e-41df-88f6-7e0b9f81a539',
          'campaign_project_id':'4c9d3ed5-9175-4921-be40-afe7f84dc883',
          'agents':{'CEO':'dba55db2-d652-4e3d-970e-d59936e95ff4','CMO':'88c6687d-11af-41d6-9c6b-5f8fc96d5f9b',
                    'WRITER':'64f7c1ab-f89b-4748-a2a5-5d246df58f0a','QA':'42f5d469-cb76-4cff-a9a3-7818b013d136',
                    'RESEARCH':'07319435-aafe-4088-bd96-f66035e1f03a'}}

def load():
    return json.loads(FILE.read_text()) if FILE.exists() else HISTORIC

def apply(cfg):
    """Une instance installée remplace les identifiants du laboratoire dans la configuration des missions."""
    if not FILE.exists():return cfg
    current=load()
    merged=dict(cfg,company_id=current['company_id'],inbox_project_id=current['inbox_project_id'])
    merged['specialists']={**cfg.get('specialists',{}),'RESEARCH':{**cfg.get('specialists',{}).get('RESEARCH',{}),'agent_id':current['agents']['RESEARCH']}}
    return merged
