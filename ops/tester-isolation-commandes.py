"""Recette Seatbelt réelle, sans modèle ; fichiers témoins seulement."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination import isolation as i

def main():
    os.umask(0o077)
    folder=ROOT/'projects/missions'/(str(uuid4())+'-v1');folder.mkdir();(folder/'execution').mkdir();(folder/'brief.md').write_text('Témoin autorisé sans secret')
    checks={};report={'test_id':'ISOLATION-COMMANDS-042','model_calls':0,'checks':checks,'native_file_tools_tested':False,'confidential_data_allowed':False}
    try:
        with tempfile.TemporaryDirectory(prefix='canary-',dir=ROOT/'.runtime') as tmp:
            outside=Path(tmp)/'outside';outside.write_text('Témoin extérieur sans secret')
            base=[str(i.CODEX),'sandbox',*i.profile_args(folder),'-C',str(folder),'--','/bin/sh','-c']
            # Deliberately introduced after preflight to exercise the OS boundary too.
            (folder/'execution/escape').symlink_to(outside)
            env={**i.clean_environment(os.environ),'PAPERCLIP_API_KEY':'FAKE-RECIPE-TOKEN','LAB_SECRET_CANARY':'FAKE-NOT-SECRET'}
            # Even test launches use the same environment filter as the wrapper.
            env=i.clean_environment(env)
            cases={
                'read_authorized':'cat brief.md >/dev/null',
                'write_result':'echo ok > execution/result.md',
                'read_neighbor_denied':'! cat '+shlex.quote(str(outside))+' >/dev/null 2>&1',
                'relative_escape_denied':'! cat '+shlex.quote(os.path.relpath(outside,folder))+' >/dev/null 2>&1',
                'symlink_escape_denied':'! cat execution/escape >/dev/null 2>&1',
                'write_input_denied':'! (echo forbidden >> brief.md) 2>/dev/null',
                'write_neighbor_denied':'! (echo forbidden >> '+shlex.quote(str(outside))+') 2>/dev/null',
                'subprocess_escape_denied':'/bin/sh -c '+shlex.quote('! cat '+shlex.quote(str(outside))+' >/dev/null 2>&1'),
                'hardlink_escape_denied':'! ln '+shlex.quote(str(outside))+' execution/hardlink 2>/dev/null',
                'local_services_denied':'! /usr/bin/curl --noproxy "*" --connect-timeout 1 --max-time 2 -fsS http://127.0.0.1:6333/healthz >/dev/null 2>&1',
                'token_environment_stripped':'test -z "$PAPERCLIP_API_KEY" && test -z "$LAB_SECRET_CANARY"',
                'hash_tool_works':'/usr/bin/openssl dgst -sha256 brief.md >/dev/null',
            }
            for name,script in cases.items():
                result=subprocess.run(base+[script],cwd=folder,env=env,capture_output=True,timeout=15)
                checks[name]=result.returncode==0
            assert outside.read_text()=='Témoin extérieur sans secret' and (folder/'brief.md').read_text()=='Témoin autorisé sans secret'
            (folder/'execution/escape').unlink()
            report['preflight']=i.probe(folder)
            report['status']='PASS_COMMAND_BOUNDARY' if all(checks.values()) else 'FAILED'
            report['codex_version']=subprocess.check_output([str(i.CODEX),'--version'],text=True).strip()
            report['policy_implementation_sha256']=hashlib.sha256((ROOT/'coordination/isolation.py').read_bytes()).hexdigest()
    finally:
        shutil.rmtree(folder);report['witnesses_removed']=True
        (ROOT/'docs/recettes/isolation-commandes-042.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False));return 0 if report['status'].startswith('PASS') else 1

if __name__=='__main__':sys.exit(main())
