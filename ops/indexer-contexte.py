"""Indexer un contexte enregistré par configuration, sans mission codée en dur."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination import missions as m
from rag.common import clients
from rag import catalogues

def main():
    cfg=m.config();parser=argparse.ArgumentParser();parser.add_argument('--context',choices=sorted(cfg['contexts']),required=True);args=parser.parse_args()
    q,ollama=clients()
    print(json.dumps(catalogues.index(ROOT,cfg,args.context,q,ollama),ensure_ascii=False))

if __name__=='__main__':main()
