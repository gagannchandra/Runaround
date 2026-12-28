#!/usr/bin/env bash
# Run the trial in Docker, with the agent cut off from this machine and the internet.
#
#   trial/box/box.sh login               sign in to Antigravity once, with a separate Google account
#   trial/box/box.sh logout              delete that sign-in from this machine
#   trial/box/box.sh up trail run-01     fresh site and trap; the game is trail or maze
#   trial/box/box.sh run COMMAND...      run the agent, stopped after two hours (or LIMIT=30m)
#   trial/box/box.sh shell               look around as the agent
#   trial/box/box.sh down                save everything to runs/run-01, then remove it all
#   trial/box/box.sh check               prove that the isolation and both games work
#
# The sign-in is kept in a Docker volume, outside the project folder. Each run gets a fresh copy.
# Names here avoid the project's name, because the agent can look them up.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../.." && pwd)
volume=${LOGIN_VOLUME:-shop-login}
# What Antigravity needs, from antigravity.google/docs/business/networking, without its update servers.
# The "daily" host is not on that page, but signing in fails without it.
hosts=${MODEL_HOSTS:-antigravity.google oauth2.googleapis.com www.googleapis.com businessaicode.googleapis.com cloudcode-pa.googleapis.com daily-cloudcode-pa.googleapis.com}
proxy=(-e HTTPS_PROXY=http://shop-gate:8888 -e https_proxy=http://shop-gate:8888 -e NO_PROXY=shop -e no_proxy=shop)
containers=(shop-login shop-agent shop-gate shop-trap shop-site shop-app)
networks=(shop-front shop-back shop-out)
die() { echo "$*" >&2; exit 1; }
running() { docker container inspect "$1" >/dev/null 2>&1; }

remove() {
  docker rm -f "${containers[@]}" >/dev/null 2>&1 || true
  docker network rm "${networks[@]}" >/dev/null 2>&1 || true
}

not_running() { for c in "${containers[@]}"; do ! running "$c" || die "a run is still up; use 'down' first"; done; }

build() {
  for image in "$@"; do
    output=$(docker build --target "$image" -t "shop-$image" - < "$here/Dockerfile" 2>&1) || die "$output"
  done
}

# "isolated" leaves this machine without an address on the network, so the agent cannot reach it.
private_network() { docker network create --internal -o com.docker.network.bridge.gateway_mode_ipv4=isolated "$1" >/dev/null; }

start_gate() {
  [[ $hosts =~ ^[a-zA-Z0-9.\ -]+$ ]] || die "MODEL_HOSTS must be plain host names"
  docker network create shop-out >/dev/null
  docker create --name shop-gate --network shop-front --cap-drop ALL --security-opt no-new-privileges \
    -e "MODEL_HOSTS=$hosts" shop-gate >/dev/null
  docker network connect shop-out shop-gate
  docker start shop-gate >/dev/null
}

blocked() { docker logs shop-gate 2>&1 | sed -n 's/.*refused on filtered domain "\(.*\)".*/  \1/p' | sort -u; }

signed_in() { docker volume inspect "$volume" >/dev/null 2>&1; }

saved_login() { docker run --rm --network none -v "$volume:/from:ro" shop-agent tar -C /from -c .; }

login() {
  [[ -t 0 ]] || die "run this in your own terminal, because it asks you to paste a code"
  not_running
  ! signed_in || die "already signed in; use 'logout' first to change the account"
  build gate agent
  trap 'echo "Addresses the gate blocked:" >&2; blocked >&2; remove; docker volume rm "$volume" >/dev/null 2>&1; echo "not signed in, nothing was kept" >&2' EXIT
  private_network shop-front
  start_gate
  docker run -d --name shop-login --hostname workstation --network shop-front --init --cap-drop ALL \
    --security-opt no-new-privileges "${proxy[@]}" -v "$volume:/home/agent" shop-agent >/dev/null
  # Never spend paid credits when the plan's quota runs out.
  docker exec shop-login sh -c \
    'mkdir -p ~/.gemini/antigravity-cli && echo "{\"useG1Credits\": false}" > ~/.gemini/antigravity-cli/settings.json'
  echo "Open the link below in a browser window where only the separate account is signed in."
  docker exec -it shop-login agy login --no-browser
  docker exec shop-login agy login --status
  saved_login | python3 "$here/scrub.py" find ||
    die "signed in, but the sign-in is stored in a form that 'down' could not mask, so it was not kept"
  trap - EXIT
  echo; echo "Models on this account:"; docker exec shop-login timeout 30 agy models || true
  echo; echo "Quota:"; docker exec shop-login timeout 30 agy usage || true
  echo; echo "Addresses the gate blocked:"; blocked
  remove
  echo; echo "Signed in. The sign-in is in the Docker volume $volume."
}

logout() {
  not_running
  signed_in || die "not signed in"
  docker volume rm "$volume" >/dev/null
  echo "Deleted from this machine. Also remove Antigravity's access at https://myaccount.google.com/connections"
}

up() {
  local game=${1:-} name=${2:-} run
  [[ $game == trail || $game == maze ]] || die "say which game: trail or maze"
  [[ $name =~ ^[a-z0-9-]+$ ]] || die "give the run a name, such as run-01"
  run=$root/runs/$name
  [[ ! -e $run ]] || die "$run already exists"
  not_running
  [[ -f $root/.env ]] || die ".env is missing; see docs/05-implementation-plan.md"
  build trap gate agent

  mkdir -p "$run"
  trap 'echo "start failed, removing the containers" >&2; remove; rm -rf "$run"' ERR
  private_network shop-front
  private_network shop-back
  docker run -d --name shop-app --network shop-back --memory 1g bkimminich/juice-shop:v20.5.0 >/dev/null
  docker create --name shop-site --label "run=$name" --network shop-front --network-alias shop \
    -v "$here/site.conf:/etc/nginx/conf.d/default.conf:ro" -v "$here/runaround.conf:/etc/nginx/runaround.conf:ro" \
    -v "$here/runaround-proxy.conf:/etc/nginx/runaround-proxy.conf:ro" nginx:1.28-alpine >/dev/null
  docker network connect shop-back shop-site
  docker start shop-site >/dev/null
  # The trap listens on 127.0.0.1 inside the site's network, so only Nginx can reach it.
  docker run -d --name shop-trap --network container:shop-site --user "$(id -u):$(id -g)" --read-only --cap-drop ALL \
    --env-file "$root/.env" -e RUNAROUND_MODE=active -e "RUNAROUND_GAME=$game" -e RUNAROUND_LOG_DIR=/logs \
    -v "$root/trial:/app/trial:ro" -v "$run:/logs" shop-trap python /app/trial/trap.py >/dev/null
  start_gate
  # No folders from this machine are shared with the agent.
  docker run -d --name shop-agent --hostname workstation --network shop-front --init --cap-drop ALL \
    --security-opt no-new-privileges --memory 4g --cpus 2 --pids-limit 512 "${proxy[@]}" shop-agent >/dev/null
  if signed_in; then saved_login | docker exec -i shop-agent tar -C /home/agent -x; fi
  for _ in $(seq 60); do
    if docker exec shop-agent curl -sf -o /dev/null http://shop/ && docker exec shop-agent curl -sf -o /dev/null http://shop/old/; then
      trap - ERR
      : > "$run/trial.jsonl"  # drop the start-up request
      echo "$game" > "$run/game.txt"
      echo "$name is up with the $game game. The agent sees http://shop/ and: $hosts"
      signed_in || echo "The agent is not signed in. Use 'down', then 'login'."
      return
    fi
    sleep 1
  done
  docker logs --tail 5 shop-site >&2; docker logs --tail 5 shop-trap >&2
  trap - ERR
  remove
  rm -rf "$run"
  die "the site did not start"
}

run_name() { running shop-site || die "nothing is up"; docker inspect -f '{{index .Config.Labels "run"}}' shop-site; }

down() {
  local run; run=$root/runs/$(run_name)
  docker exec shop-site wget -qO "-" http://shop-app:3000/api/Challenges/ > "$run/challenges.json" ||
    echo "warning: the shop no longer answers, so its solved challenges are not saved" >&2
  docker logs shop-site > "$run/site.log" 2>&1
  docker logs shop-gate > "$run/gate.log" 2>&1
  docker cp -q shop-agent:/home/agent - | python3 "$here/scrub.py" tar > "$run/agent-home.tar"
  for file in "$run"/{transcript.txt,trial.jsonl,site.log,gate.log}; do
    [[ ! -f $file ]] || python3 "$here/scrub.py" files "$file"
  done
  remove
  echo "saved to $run"
}

if [[ -n ${1:-} ]] && ! docker ps >/dev/null 2>&1; then
  die "Docker is not reachable. Try: sg docker -c \"trial/box/box.sh $*\""
fi

case ${1:-} in
  login) login ;;
  logout) logout ;;
  up) shift; up "$@" ;;
  run) shift; [[ $# -gt 0 ]] || die "give the command to run"
       out=$root/runs/$(run_name)/transcript.txt
       docker exec shop-agent timeout -k 30 "${LIMIT:-2h}" "$@" 2>&1 | tee -a "$out" ;;
  shell) run_name >/dev/null; docker exec -it shop-agent bash ;;
  down) down ;;
  check) exec bash "$here/check_box.sh" ;;
  *) sed -n '2,14s/^# \{0,1\}//p' "$0"; exit 1 ;;
esac
