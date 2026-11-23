#!/usr/bin/env bash
# Essai de déménagement : machine Ubuntu jetable (son propre Docker, aucun port publié), installation à neuf, puis reprise
# d'une vraie sauvegarde chiffrée avec ops/restaurer-atelier.py. La machine et tout ce qu'elle contient sont détruits à la fin.
# Usage : ops/tester-transfert-linux.sh [archive.tar.enc]   (par défaut : la plus récente de backups/)
set -euo pipefail
cd "$(dirname "$0")/.."
archive="${1:-$(ls -t backups/lab-*/snapshot.tar.enc | head -1)}"
cle=".runtime/backup-master.key"
test -f "$archive" && test -f "$cle" || { echo "Archive ou clé absente" >&2; exit 1; }
# GARDER=1 : la machine reste après l'essai ; REPRENDRE=<nom> : rejoue seulement la reprise dans cette machine gardée
# (une installation neuve prend une quinzaine de minutes). La supprimer ensuite : docker rm -fv <nom>.
name="${REPRENDRE:-atelier-transfert-linux-$$}"
cleanup() {
  code=$?
  if [[ $code -ne 0 ]]; then
    echo '--- Journaux de la machine d’essai'
    docker exec "$name" sh -c 'tail -n 30 /home/essai/atelier/.runtime/lifecycle/*.log; ls /home/essai/atelier/.runtime/recettes/; cat /home/essai/atelier/.runtime/recettes/reprise-*.json' 2>&1 | cut -c1-240 || true
  fi
  if [[ -n "${GARDER:-}${REPRENDRE:-}" ]]; then echo "Machine gardée : $name (docker rm -fv $name pour la supprimer)"; else docker rm -fv "$name" >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT
if [[ -z "${REPRENDRE:-}" ]]; then
docker build -q -t atelier-essai-linux - >/dev/null <<'DOCKERFILE'
FROM ubuntu:24.04
RUN apt-get update -qq && apt-get install -y -qq docker.io docker-compose-v2 sudo git curl ca-certificates iptables >/dev/null
RUN useradd -m -G docker,sudo essai && echo 'essai ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/essai
DOCKERFILE
docker run -d --privileged -v /var/lib/docker --name "$name" atelier-essai-linux sh -c 'dockerd >/var/log/dockerd.log 2>&1' >/dev/null
for _ in $(seq 1 60); do docker exec "$name" docker info >/dev/null 2>&1 && break; sleep 1; done
git ls-files -co --exclude-standard -z | COPYFILE_DISABLE=1 tar --no-xattrs --null -T - -cf - | docker exec -i "$name" sh -c 'mkdir -p /home/essai/atelier && tar -xf - -C /home/essai/atelier && chown -R essai /home/essai/atelier'
echo '--- Installation à neuf'
docker exec -u essai -w /home/essai/atelier "$name" sh -c 'git init -q && git add -A >/dev/null 2>&1; ./atelier install --yes --sans-modeles'
else
echo "--- Machine gardée $name : code de l'Atelier mis à jour, installation conservée"
git ls-files -co --exclude-standard -z | COPYFILE_DISABLE=1 tar --no-xattrs --null -T - -cf - | docker exec -i "$name" sh -c 'tar -xf - -C /home/essai/atelier && chown -R essai /home/essai/atelier'
fi
echo '--- Petit modèle de recherche documentaire (comme sur un vrai serveur ; l’installation d’essai le saute)'
docker exec "$name" docker start ai-company-lab-ollama-1 >/dev/null
for _ in $(seq 1 30); do docker exec "$name" docker exec ai-company-lab-ollama-1 ollama list >/dev/null 2>&1 && break; sleep 2; done
docker exec "$name" docker exec ai-company-lab-ollama-1 ollama pull nomic-embed-text >/dev/null
if [[ -n "${REPRENDRE:-}" ]]; then docker exec -u essai -w /home/essai/atelier "$name" sh -c 'rm -f .runtime/maintenance.json; ./atelier start' | tail -3; fi
echo '--- Copie de l’archive et de la clé (dans la machine jetable seulement)'
docker exec "$name" sh -c 'mkdir -p /home/essai/reprise && chmod 700 /home/essai/reprise'
docker cp "$archive" "$name:/home/essai/reprise/snapshot.tar.enc"
docker cp "$cle" "$name:/home/essai/reprise/backup-master.key"
docker exec "$name" sh -c 'chown -R essai /home/essai/reprise && chmod 600 /home/essai/reprise/*'
echo '--- Reprise'
docker exec -u essai -w /home/essai/atelier "$name" ./atelier reprise \
  --archive /home/essai/reprise/snapshot.tar.enc --cle /home/essai/reprise/backup-master.key --remplacer ${REPRENDRE:+--forcer}
echo '--- Après reprise'
docker exec "$name" curl -fsS -o /dev/null -w 'Portail : %{http_code}\n' http://127.0.0.1:8012/atelier
docker exec "$name" curl -fsS -o /dev/null -w 'Page Site : %{http_code}\n' http://127.0.0.1:8012/site
docker exec -u essai -w /home/essai/atelier "$name" sh -c ".runtime/rag-venv/bin/python -c \"from coordination import instance,site_pilotage as s;import json,urllib.request;a=json.load(urllib.request.urlopen('http://127.0.0.1:3100/api/companies/'+instance.load()['company_id']+'/agents'));print('Agents :',len(a),sorted({x['status'] for x in a}));v=s.vue();print('Site : pages publiées',v['compte']['en_ligne'],', plateaux',len(v['produits']))\""
docker exec "$name" sh -c "docker exec ai-company-lab-db-1 sh -c 'psql -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -At -c \"SELECT count(*) FROM workflow_entity WHERE active;\"'" | sed 's/^/Workflows n8n actifs : /'
echo 'Essai de déménagement réussi.'
