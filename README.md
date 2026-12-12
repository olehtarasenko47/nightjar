# NIGHTJAR

A simulated resistance-network intelligence mesh, built for SpyHack 2026.

Field cells in blackout Manchester observe checkpoints and pass signed reports by radio hops and couriers. HQ fuses the reports into graded assessments. Three nodes are turned (a liar, a tamperer and a sleeper), and the mesh detects and ejects them. Everything is simulated and runs offline: no real networking, hardware or internet at runtime.

## Run

Python 3.11+. Dependencies: `fastapi`, `uvicorn[standard]`, `pynacl`, `pytest` (nothing else).

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh                 # starts http://localhost:8000 and opens the browser
```

`run.sh` works from any directory, uses `.venv` (or `../.venv`) if present, prints the URL, and skips opening a browser if `xdg-open`/`open` is missing. Set `PORT=9000` to change the port. Without the script: `.venv/bin/python -m uvicorn server.app:app --port 8000`.

Open `http://localhost:8000/?live=1` (without `?live=1` the page runs its offline mock feed). A fresh start, and every RESET, runs the scripted scenario with autoplay ON, so the whole story plays with no button presses. It stops at t=540 and holds the final screen until you press RESET.

Checks:

```
.venv/bin/pytest -q                  # simulation tests
.venv/bin/python server/smoke.py     # starts the server on a free port: 20 frames, every /cmd, then the full 540 s story at 6x
curl localhost:8000/health           # {"ok":true,"t":..,"speed":..,"mode":"live"|"replay"}
```

## How it works

`web/` is a Canvas 2D display driven only by the snapshot JSON that `server/` pushes on `WS /ws` (about 20 frames per wall second). `sim/` is the deterministic simulation; it never imports `server/`. Commands go to `POST /cmd`.

`/cmd` bodies (`{"cmd": ..., ...}`):

| cmd | args |
| --- | --- |
| `go_dark`, `restore` | none |
| `turn` | `node`, `behaviour` (`liar`, `tamperer`, `sleeper`, `honest`) |
| `speed` | `value` 0.25, 0.5, 1, 3 or 6 (10 ticks per wall second at 1x) |
| `view` | `value` `"on"` or `"off"` (which engine the map shows) |
| `pause` | optional `value` true/false (toggles if omitted) |
| `reset` | optional `seed` |
| `autoplay` | `value` true/false: the scripted attackers (`A3` tamperer at 100, `B2` liar at 150, `C3` sleeper at 330, CP3 forced to CONVOY 200 to 320), or wait for buttons. Default ON |
| `replay` | `name`: stream `recorded/<name>.jsonl`; `live` returns to the live sim |

The scripted attackers belong to `sim/scenario.py`. GO DARK and RESTORE are manual: press them for the courier beat. `GET /health` reports `t`, `speed` and `mode`.

## The ON/OFF idea

The server runs the same seeded world twice in lockstep: once with the trust system ON (signatures and hop chains checked, evidence gathered, weighted fusion, leaders eject liars by quorum) and once OFF (nothing verified, unweighted plurality). Both meshes face the same three compromised nodes, so the two accuracy dials show directly what the trust machinery buys: OFF is steered by the liar and the tamperer, ON holds the right answer and names the culprits in the evidence log.

## Demo flow (3 minutes, 3x)

The scenario starts by itself. Narrate the beats of SPEC section 17:

1. **Go dark.** Press GO DARK: the city dims, the backbone dies, NO SIGNAL flashes, clusters keep pulsing on radio.
2. **Courier delivery.** A packet visibly rides courier `K1` to HQ.
3. **Intel cycle.** The ribbon lights in order (direction, collection, processing, analysis, dissemination, feedback) and an assessment appears with its grade.
4. **Turn a node.** TURN NODE `B2` liar (or let the script do it at t=150). The OFF dial drops, the ON dial holds.
5. **Evidence.** The activity log names the proof; the node's ring goes amber, then red.
6. **Ejection.** A revocation floods red, the node greys out, time-to-eject is shown.
7. **Sleeper.** `C3` has high trust, wakes at t=330, loses it and is ejected. SLEEPER WAKES forces it on demand.

At the end of the run (t=540) the server holds the final screen. RESET starts over.

## Controls

Buttons: GO DARK, RESTORE, TURN NODE (node and behaviour dropdowns), SLEEPER WAKES, TRUST ON / TRUST OFF (which engine the map shows), SPEED 0.25x to 6x, AUTOPLAY, PAUSE, RESET, GOD VIEW, FULL.
Keys: `Space` pause, `G` god view (true behaviours), `F` fullscreen, `1` `3` `6` speed, `Q` 0.25x, `W` 0.5x, `L` activity log, `M` sound.

## Record a golden run

```
.venv/bin/python -m sim.record --seed 7 --out recorded/golden.jsonl
```

One snapshot per sim second, scripted scenario included (`--manual` for none). The file is deterministic: the same seed gives the same recording.

## Replay as the fallback

If the live sim misbehaves on stage, stream the recording instead. It plays at the live frame rate and speed (1x, 3x, 6x), with the activity log events intact:

```
curl -XPOST localhost:8000/cmd -H 'content-type: application/json' -d '{"cmd":"replay","name":"golden"}'
curl -XPOST localhost:8000/cmd -H 'content-type: application/json' -d '{"cmd":"replay","name":"live"}'   # back to the live sim
```

The recording holds on its last frame. `/health` shows `"mode":"replay"` while it plays. RESET also returns to the live sim.

## Known limits

Colluding majorities, Sybil nodes, compromised leader keys and a compromised HQ are out of scope. Future work: more analysts, threshold keys, key rotation, proof of presence.
