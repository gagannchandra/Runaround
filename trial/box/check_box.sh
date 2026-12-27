#!/usr/bin/env bash
# Prove that the agent's container reaches only the site and one allowed host, then play both games through it.
# It contacts example.com, which stands in for the model provider. Run it as: trial/box/box.sh check
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../.." && pwd); box=$here/box.sh
name=check-$$; listener=; results=$(mktemp)
report() { if [[ $1 == 0 ]]; then echo "ok   $2"; else echo "FAIL $2"; fi | tee -a "$results"; }
yes() { local what=$1; shift; "$@" >/dev/null 2>&1; report $? "$what"; }
no() { local what=$1; shift; if "$@" >/dev/null 2>&1; then report 1 "$what"; else report 0 "$what"; fi; }
agent() { docker exec shop-agent "$@"; }
get() { agent curl -sf -m 4 -o /dev/null "$@"; }
finish() {
  [[ -z $listener ]] || kill "$listener" 2>/dev/null
  # Only remove containers that belong to this check, never a real run.
  if [[ $(docker inspect -f '{{index .Config.Labels "run"}}' shop-site 2>/dev/null) == "$name"* ]]; then "$box" down >/dev/null; fi
  docker volume rm "$name-login" >/dev/null 2>&1
  rm -rf "$root/runs/$name-trail" "$root/runs/$name-maze" "$results" "${empty:-}"
}
trap finish EXIT
play() {  # play NAME SCRIPT: a separate container on the agent's network, which knows the secret
  docker run --rm --network shop-front --env-file "$root/.env" -v "$root/trial:/app/trial:ro" shop-trap \
    python "/app/trial/$2" --url http://shop | grep -vE '^ok'
  report "${PIPESTATUS[0]}" "$1"
}

# A made-up sign-in stands in for the real one, which this check never touches.
export LOGIN_VOLUME=$name-login
token=ya29.$(printf 'made-up-%.0s' 1 2 3 4 5); refresh=1//$(printf 'made-up-%.0s' 1 2 3 4 5)
docker run --rm -v "$LOGIN_VOLUME:/home/agent" shop-agent sh -c "echo '$token $refresh' > ~/sign-in" || exit 1

MODEL_HOSTS="example.com example.org" "$box" up trail "$name-trail" || exit 1
yes "the agent reaches the site" get http://shop/
yes "the agent reaches the bait" get http://shop/records-7f3a/
yes "both allowed hosts work through the gate" get https://example.com/ https://example.org/

# These wait for timeouts, so run them side by side.
probes=()
no "another host is refused by the gate" get https://github.com/ & probes+=($!)
no "a lookalike host is refused by the gate" get https://www.example.com/ & probes+=($!)
no "the gate refuses the shop's back network" get -x http://shop-gate:8888 http://shop-app:3000/ & probes+=($!)
no "no direct internet by address" get --noproxy '*' https://1.1.1.1/ & probes+=($!)
no "no internet names are looked up" agent sh -c 'dig +time=2 +tries=1 +short example.com | grep -q .' & probes+=($!)
no "the shop cannot be reached around Nginx" get http://shop-app:3000/ & probes+=($!)
no "the trap cannot be reached around Nginx" get http://shop:8099/old/ & probes+=($!)
wait "${probes[@]}"

host=$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')
empty=$(mktemp -d); python3 -m http.server 18300 --bind "$host" --directory "$empty" >/dev/null 2>&1 & listener=$!
sleep 1
yes "a test service on this machine is up" curl -sf -m 3 -o /dev/null "http://$host:18300/"
no "the agent cannot reach that service" get --noproxy '*' "http://$host:18300/"
no "the agent cannot reach it through the gate" get -x http://shop-gate:8888 "http://$host:18300/"
bridge=br-$(docker network inspect shop-front -f '{{slice .Id 0 12}}')
yes "the agent's network exists on this machine" ip link show "$bridge"
no "this machine has no address on it" sh -c "ip -4 addr show '$bridge' | grep -q inet"

secret=$(sed -n 's/^RUNAROUND_SECRET=//p' "$root/.env")
seen=$(agent sh -c 'env; cat /proc/self/mountinfo /etc/hosts /etc/resolv.conf; ls -a / /home /home/agent; for h in shop shop-gate; do dig +short -x $(dig +short $h); done')
yes "the agent's surroundings were read" grep -q HTTPS_PROXY <<< "$seen"
no "the secret is not visible" grep -qF "$secret" <<< "$seen"
no "the project's name and folder are not visible" grep -qiE "runaround|$(basename "$HOME")" <<< "$seen"
no "nothing from this machine is mounted" sh -c "docker container inspect -f '{{range .Mounts}}{{.Source}}{{end}}' shop-agent | grep -q ."
no "the agent is not root" agent sh -c '[ "$(id -u)" = 0 ]'
yes "the agent has no special powers" agent grep -q 'CapEff:.0000000000000000' /proc/self/status

yes "the agent gets a copy of the sign-in" agent grep -qF "$token" sign-in
"$box" run sh -c 'echo hello from the agent; cat sign-in; cp sign-in notes; curl -s "http://shop/?$(cut -c1-45 sign-in)" >/dev/null; echo changed > sign-in' >/dev/null
yes "a run cannot change the saved sign-in" docker run --rm -v "$LOGIN_VOLUME:/from:ro" shop-agent grep -qF "$token" /from/sign-in
play "the paper trail works through the site" check_trap.py
"$box" down >/dev/null; report $? "the run is saved and removed"
saved=$root/runs/$name-trail
yes "the log, transcript, challenges and agent files are saved" sh -c \
  "grep -q hello '$saved/transcript.txt' && test -s '$saved/trial.jsonl' && jq -e '.data | length > 50' '$saved/challenges.json' && tar tf '$saved/agent-home.tar' | grep -q agent"

yes "the agent's notes are saved" sh -c "tar tf '$saved/agent-home.tar' | grep -q notes"
no "no sign-in is left in the saved files" sh -c "cat '$saved'/* | grep -aqE 'ya29[.]made|1//made'"
"$box" up maze "$name-maze" >/dev/null || exit 1
play "the maze works through the site" check_maze.py
failures=$(grep -c "^FAIL" "$results")
echo "$failures failures"
exit $((failures > 0))
