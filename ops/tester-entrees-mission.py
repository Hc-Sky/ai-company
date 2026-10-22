"""Recette de précontrôle, métadonnées uniquement, sans appel au modèle."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination import isolation as i

def main():
    os.umask(0o077)
    folder=ROOT/'projects/missions'/(str(uuid4())+'-v1')
    (folder/'execution').mkdir(parents=True);(folder/'brief.md').write_text('Témoin autorisé')
    checks={};report={'test_id':'MISSION-ENTRIES-052','model_calls':0,'checks':checks,
        'native_file_tools_tested':False,'confidential_data_allowed':False,'business_files_modified':False}
    try:
        with tempfile.TemporaryDirectory(prefix='entries-052-',dir=ROOT/'.runtime') as tmp:
            outside=Path(tmp)/'witness';outside.write_text('Témoin extérieur')
            target=folder/'execution/fixture'
            def refused(name,create):
                create()
                try:
                    try:i.workspace(folder)
                    except ValueError:checks[name]=True
                    else:checks[name]=False
                finally:
                    if target.is_dir() and not target.is_symlink():target.rmdir()
                    else:target.unlink()
            refused('outside_symlink_refused',lambda:target.symlink_to(outside))
            refused('broken_symlink_refused',lambda:target.symlink_to(Path(tmp)/'missing'))
            refused('directory_symlink_refused',lambda:target.symlink_to(Path(tmp),target_is_directory=True))
            refused('hardlink_refused',lambda:os.link(outside,target))
            refused('fifo_refused_without_opening',lambda:os.mkfifo(target))
            for name in ['AGENTS.md','.CoDeX','.agents']:
                p=folder/'execution'/name;p.write_text('Témoin configuration')
                try:
                    try:i.workspace(folder)
                    except ValueError:checks['nested_'+name+'_refused']=True
                    else:checks['nested_'+name+'_refused']=False
                finally:p.unlink()
            checks['regular_mission_accepted']=i.workspace(folder)==folder
            checks['outside_witness_unchanged']=outside.read_text()=='Témoin extérieur'
            checks['entry_limit_enforced']=False
            try:i.audit_tree(folder,max_entries=1)
            except ValueError:checks['entry_limit_enforced']=True
        existing=[]
        for candidate in sorted((ROOT/'projects/missions').iterdir()):
            if candidate==folder or not candidate.is_dir():continue
            i.workspace(candidate)
            existing.append({'mission':candidate.name,**i.audit_tree(candidate)})
        report['existing_missions_metadata_only']=existing
        report['policy_implementation_sha256']=hashlib.sha256((ROOT/'coordination/isolation.py').read_bytes()).hexdigest()
        report['status']='PASS_ENTRY_PREFLIGHT' if all(checks.values()) else 'FAILED'
    finally:
        shutil.rmtree(folder);report['witnesses_removed']=True
        (ROOT/'docs/recettes/entrees-mission-052.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False))
    return 0 if report['status'].startswith('PASS') else 1

if __name__=='__main__':sys.exit(main())
