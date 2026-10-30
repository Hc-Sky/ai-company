"""Identités de processus et fenêtre de maintenance, sans permissions de mission."""
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
MAINTENANCE=ROOT/'.runtime/maintenance.json'

def local_token():
    # Un jeton absent refuse tous les appels : l'instance n'est pas encore installée.
    try:return (ROOT/'.runtime/n8n-chain/token').read_text().strip()
    except FileNotFoundError:return ''

def maintenance():
    return MAINTENANCE.exists()  # Un fichier invalide reste fermé par sécurité.

def process_identity(pid):
    if type(pid) is not int or pid<=1:return None
    started=subprocess.run(['ps','-p',str(pid),'-o','lstart='],capture_output=True,text=True)
    command=subprocess.run(['ps','-p',str(pid),'-o','args='],capture_output=True,text=True)
    cwd=subprocess.run(['lsof','-a','-p',str(pid),'-d','cwd','-Fn'],capture_output=True,text=True)
    if started.returncode or command.returncode:return None
    directory=next((line[1:] for line in cwd.stdout.splitlines() if line.startswith('n')),None)
    return {'pid':pid,'started_at':started.stdout.strip(),'command':command.stdout.strip(),'cwd':directory}

def same_process(expected):
    return bool(expected and process_identity(expected['pid'])==expected)
