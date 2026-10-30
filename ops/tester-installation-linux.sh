#!/usr/bin/env bash
# Essai d'installation à neuf dans une machine Ubuntu jetable : copie du dépôt, son propre Docker, aucun port publié.
# Seul le petit modèle d'embeddings est téléchargé. Aucune mission, aucun accès au laboratoire de cet ordinateur.
set -euo pipefail
cd "$(dirname "$0")/.."
name="atelier-essai-linux-$$"
cleanup() {
  code=$?
  if [[ $code -ne 0 ]]; then
    echo '--- Journaux de la machine d’essai'
    docker exec "$name" sh -c 'tail -n 25 /home/essai/atelier/.runtime/lifecycle/*.log; tail -n 8 /var/log/dockerd.log' 2>&1 | cut -c1-240 || true
  fi
  docker rm -fv "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker build -q -t atelier-essai-linux - >/dev/null <<'DOCKERFILE'
FROM ubuntu:24.04
RUN apt-get update -qq && apt-get install -y -qq docker.io docker-compose-v2 sudo git curl ca-certificates iptables >/dev/null
RUN useradd -m -G docker,sudo essai && echo 'essai ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/essai
DOCKERFILE
docker run -d --privileged -v /var/lib/docker --name "$name" atelier-essai-linux sh -c 'dockerd >/var/log/dockerd.log 2>&1' >/dev/null
for _ in $(seq 1 60); do docker exec "$name" docker info >/dev/null 2>&1 && break; sleep 1; done
git ls-files -co --exclude-standard -z | COPYFILE_DISABLE=1 tar --no-xattrs --null -T - -cf - | docker exec -i "$name" sh -c 'mkdir -p /home/essai/atelier && tar -xf - -C /home/essai/atelier && chown -R essai /home/essai/atelier'
docker exec -u essai -w /home/essai/atelier "$name" sh -c 'git init -q && git add -A >/dev/null 2>&1; ./atelier install --yes --sans-modeles'
echo '--- Relance : ne doit rien créer de plus'
docker exec -u essai -w /home/essai/atelier "$name" ./atelier install --yes --sans-modeles
echo '--- Tests dans la copie propre'
docker exec -u essai -w /home/essai/atelier "$name" ./atelier test
echo '--- Coordination n8n après 90 s'
sleep 90
docker exec "$name" sh -c "docker exec ai-company-lab-db-1 sh -c 'psql -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -At -c \"SELECT status,count(*) FROM execution_entity GROUP BY 1;\"'"
docker exec "$name" curl -fsS -o /dev/null -w 'Portail : %{http_code}\n' http://127.0.0.1:8012/atelier
docker exec -u essai -w /home/essai/atelier "$name" sh -c ".runtime/rag-venv/bin/python -c \"import json,urllib.request;i=json.load(open('.runtime/instance.json'));a=json.load(urllib.request.urlopen('http://127.0.0.1:3100/api/companies/'+i['company_id']+'/agents'));print('Agents :',sorted((x['name'],x['status']) for x in a))\""
echo '--- Modèle léger et indexation du corpus de référence'
docker exec "$name" docker exec ai-company-lab-ollama-1 ollama pull nomic-embed-text >/dev/null 2>&1
docker exec -u essai -w /home/essai/atelier "$name" .runtime/rag-venv/bin/python ops/indexer-contexte.py --context laboratoire
docker exec -u essai -w /home/essai/atelier "$name" .runtime/rag-venv/bin/python ops/indexer-contexte.py --context laboratoire
echo '--- Redémarrage complet d’une instance neuve'
docker exec -u essai -w /home/essai/atelier "$name" ./atelier restart
docker exec -u essai -w /home/essai/atelier "$name" ./atelier doctor | grep -E 'ok|ÉCHEC' || true
