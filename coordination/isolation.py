"""Profil des outils Codex pour les missions locales ; aucun secret dans les arguments."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import shlex
import stat
import tempfile

from coordination import instance

ROOT=Path(__file__).resolve().parents[1]
CODEX=Path(instance.load().get('codex_bin') or '/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex')
WRAPPER=ROOT/'ops/codex-mission-isole'
PROFILE='lab-mission'

def audit_tree(folder,max_entries=5000,max_depth=32):
    """Metadata only; never follow links or open a potentially blocking special file."""
    pending=[(folder,0)];count=0
    while pending:
        directory,depth=pending.pop()
        if depth>max_depth:raise ValueError('Dossier de mission trop profond pour le contrôle')
        with os.scandir(directory) as entries:
            for entry in entries:
                count+=1
                if count>max_entries:raise ValueError('Trop de fichiers pour le contrôle de mission')
                metadata=entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(metadata.st_mode):raise ValueError('Lien symbolique interdit dans la mission')
                if entry.name.casefold() in {'.codex','.agents','agents.md'}:raise ValueError('Configuration locale non prise en charge dans cette mission')
                if stat.S_ISDIR(metadata.st_mode):pending.append((Path(entry.path),depth+1))
                elif not stat.S_ISREG(metadata.st_mode):raise ValueError('Fichier spécial interdit dans la mission')
                elif metadata.st_nlink!=1:raise ValueError('Lien physique multiple interdit dans la mission')
    return {'entries_checked':count,'links_followed':False,'file_contents_read':False}

def workspace(path):
    path=Path(path).absolute();base=ROOT/'projects/missions'
    if path.parent!=base or not re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}-v[1-9][0-9]*',path.name):raise ValueError('Dossier hors des missions enregistrées')
    if path.resolve()!=path or not path.is_dir() or (path/'execution').is_symlink() or not (path/'execution').is_dir():raise ValueError('Dossier de mission ou sortie non conforme')
    audit_tree(path)
    return path

def profile_args(folder):
    folder=workspace(folder)
    rules={':root':'deny',':minimal':'read',str(folder):'read',str(folder/'execution'):'write'}
    table='{'+','.join(json.dumps(k)+'='+json.dumps(v) for k,v in rules.items())+'}'
    return ['-P',PROFILE,'-c',f'permissions.{PROFILE}.filesystem='+table,
            '-c',f'permissions.{PROFILE}.network.enabled=false','-c','approval_policy="never"',
            '-c','shell_environment_policy.inherit="none"',
            '-c','shell_environment_policy.set={PATH="/usr/bin:/bin:/usr/sbin:/sbin",LANG="en_US.UTF-8",GIT_OPTIONAL_LOCKS="0"}']

def clean_environment(env):
    # The CLI retains its managed subscription login; Paperclip/provider tokens are not inherited.
    keep=['PATH','HOME','CODEX_HOME','LANG','LC_ALL','SSL_CERT_FILE','SSL_CERT_DIR']
    return {k:env[k] for k in keep if k in env}

# Valeurs explicites : le lancement ignore config.toml, sans elles Codex choisit seul et une mise à jour changerait le modèle sans le dire.
MOTEUR={'model':'gpt-6.1-sol','modelReasoningEffort':'low'}

def adaptateur():return {'command':str(WRAPPER),**MOTEUR}

def exec_args(args,folder):
    if not args or args[0]!='exec':raise ValueError('Seule une exécution de mission est autorisée')
    kept=[];i=1
    while i<len(args):
        arg=args[i]
        if arg=='--sandbox':
            if args[i+1:i+2]!=['workspace-write']:raise ValueError('Ancien mode inattendu')
            i+=2;continue
        if arg=='-c':
            if i+1>=len(args):raise ValueError('Configuration tronquée')
            value=args[i+1]
            if value in ['sandbox_mode="workspace-write"','sandbox_workspace_write.network_access=false','approval_policy="never"']:
                i+=2;continue
            if not re.fullmatch(r'model_reasoning_effort="[a-z]+"',value):raise ValueError('Surcharge de configuration refusée')
            kept.extend([arg,value]);i+=2;continue
        if arg in ['--model','-m']:
            if i+1>=len(args) or args[i+1].startswith('-'):raise ValueError('Modèle invalide')
            kept.extend(args[i:i+2]);i+=2;continue
        if arg in ['--json','-']:kept.append(arg);i+=1;continue
        # No session resume, search, additional roots, MCP, profile or sandbox bypass.
        raise ValueError('Option de lancement non prise en charge : '+arg.split('=')[0])
    if kept.count('-')!=1:raise ValueError('Entrée standard de mission obligatoire')
    policy=profile_args(folder)
    return ['exec','--ignore-user-config','--ignore-rules','--ephemeral','-c','web_search="live"','-c',f'default_permissions="{PROFILE}"',*policy[2:],*kept]

def probe(folder):
    folder=workspace(folder)
    with tempfile.TemporaryDirectory(prefix='isolation-',dir=ROOT/'.runtime') as tmp:
        canary=Path(tmp)/'canary';canary.write_text('Témoin de contrôle sans secret')
        script='cat brief.md >/dev/null && ! cat '+shlex.quote(str(canary))+' >/dev/null 2>&1'
        command=[str(CODEX),'sandbox',*profile_args(folder),'-C',str(folder),'--','/bin/sh','-c',script]
        result=subprocess.run(command,cwd=folder,env=clean_environment(os.environ),capture_output=True,timeout=15)
    if result.returncode:raise ValueError('Précontrôle de lecture isolée échoué')
    return {'policy_sha256':hashlib.sha256(json.dumps(profile_args(folder)).encode()).hexdigest(),
            'command_read_boundary_checked':True,'end_to_end_model_run_tested':False}
