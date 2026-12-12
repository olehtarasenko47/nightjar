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

Checks:

```
.venv/bin/pytest -q                  # simulation tests
.venv/bin/python server/smoke.py     # starts the server, checks /ws and every /cmd; non-zero exit on failure
```

## How it works

`web/` is a Canvas 2D display driven only by the snapshot JSON that `server/` pushes on `WS /ws` (about 20 frames per wall second). `sim/` is the deterministic simulation; it never imports `server/`. Commands go to `POST /cmd`.

`/cmd` bodies (`{"cmd": ..., ...}`):

| cmd | args |
| --- | --- |
| `go_dark`, `restore` | none |
| `turn` | `node`, `behaviour` (`liar`, `tamperer`, `sleeper`, `honest`) |
| `speed` | `value` 0.25, 0.5, 1, 3 or 6 |
| `view` | `value` `"on"` or `"off"` (which engine the map shows) |
| `pause` | optional `value` true/false (toggles if omitted) |
| `reset` | optional `seed` |
| `autoplay` | `value` true/false: run the scripted scenario, or wait for buttons |
| `replay` | `name`: stream `recorded/<name>.jsonl`; `live` returns to the live sim |

Autoplay script (sim seconds): go dark at 40, `A3` tamperer at 100, `B2` liar at 150, restore at 250, `C3` sleeper at 330.

## The ON/OFF idea

The server runs the same seeded world twice in lockstep: once with the trust system ON (signatures and hop chains checked, evidence gathered, weighted fusion, leaders eject liars by quorum) and once OFF (nothing verified, unweighted plurality). Both meshes face the same three compromised nodes, so the two accuracy dials show directly what the trust machinery buys: OFF is steered by the liar and the tamperer, ON holds the right answer and names the culprits in the evidence log.

## Demo flow (3 minutes)

1. **Go dark.** Press GO DARK: the city dims, the backbone dies, NO SIGNAL flashes, clusters keep pulsing on radio.
2. **Courier delivery.** A packet visibly rides courier `K1` to HQ.
3. **Intel cycle.** The ribbon lights in order (direction, collection, processing, analysis, dissemination, feedback) and an assessment appears with its grade.
4. **Turn a node.** TURN NODE: `B2` liar. The OFF dial drops, the ON dial holds.
5. **Evidence.** The log names the proof; the node's ring goes amber, then red.
6. **Ejection.** A revocation floods red, the node greys out, time-to-eject is shown.
7. **Sleeper.** SLEEPER WAKES: the trust bar of `C3` is high, then falls, and it is ejected within about 4 sim minutes.

Or press AUTOPLAY and let the script do it at 3x.

## Controls

Buttons: GO DARK, RESTORE, TURN NODE (dropdown), SLEEPER WAKES, TRUST ON/OFF view toggle, SPEED, RESET, AUTOPLAY.
Keys: `G` god view (true behaviours), `Space` pause, `1` `3` `6` speed, `F` fullscreen, `L` toggle the activity log.

## Fallback recording

`python -m sim.record --seed 7 --out recorded/golden.jsonl` writes one snapshot per sim second. POST `{"cmd":"replay","name":"golden"}` streams it at the live frame rate with events intact; `{"cmd":"replay","name":"live"}` goes back.

## Known limits

Colluding majorities, Sybil nodes, compromised leader keys and a compromised HQ are out of scope. Future work: more analysts, threshold keys, key rotation, proof of presence.
