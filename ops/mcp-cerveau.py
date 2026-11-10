"""Serveur MCP du cerveau SEO, en lecture seule, pour Claude Code (transport stdio). Détail : coordination/mcp_cerveau.py.

Enregistrement (une fois, portée utilisateur, hors Git) :
  claude mcp add --scope user cerveau-lbt -- /Users/…/ai-company/.runtime/rag-venv/bin/python /Users/…/ai-company/ops/mcp-cerveau.py
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import mcp_cerveau

mcp_cerveau.servir()
