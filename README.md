# NIGHTJAR

A simulated resistance-network intelligence mesh, built for SpyHack 2026.

Field cells in blackout Manchester observe checkpoints and pass signed reports by radio hops and couriers. Reports are graded and fused into assessments. Three nodes are turned (a liar, a tamperer and a sleeper), the mesh catches and ejects them, and the picture stays right when the backbone goes dark and when HQ itself dies. Everything is simulated and runs offline: no real networking, hardware or internet at runtime.

## Run

Python 3.11+. Dependencies: `fastapi`, `uvicorn[standard]`, `pynacl`, `pytest` (nothing else).

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh                 # starts http://localhost:8000 and opens the browser
```

`run.sh` works from any directory, uses `.venv` (or `../.venv`) if present, prints the URL, and skips opening a browser if `xdg-open`/`open` is missing. Set `PORT=9000` to change the port. If the port is taken it says so and exits. Without the script: `.venv/bin/python -m uvicorn server.app:app --port 8000`.

Open `http://localhost:8000/?live=1`. The server starts, and every RESET restarts, with the scripted scenario running, so a freshly loaded page shows the whole story with no button presses. It stops at t=540 and holds the final screen until RESTART DEMO. `?manual=1` is the manual sandbox: no scripted attackers, you drive it with the buttons.

Nothing needs the network. The server was tested from a fresh clone inside an empty network namespace (loopback only), and `web/` loads no external files.

Checks:

```
.venv/bin/pytest -q                       # simulation tests
.venv/bin/python server/smoke.py          # starts the server on a free port; checks 20 frames, every /cmd,
                                          # the manual sandbox, the full 540 s story at 6x and prints the scoreboard
.venv/bin/python server/smoke.py --full   # also replays recorded/golden.jsonl at 1x and 3x
curl localhost:8000/health                # {"ok","t","speed","mode":"live"|"replay","autoplay","hq":"up"|"down"}
```

## Demo flow (3 beats)

The scenario plays by itself; use the buttons to make a beat happen on cue.

1. **Going dark.** GO DARK (the scenario also does it): the city dims, the backbone dies, NO SIGNAL flashes. Clusters keep talking on radio and couriers carry reports to HQ. The scoreboard keeps delivery ratio and median delay.
2. **Trust in untrusted parts.** A tamperer, a liar and a sleeper are active. Forged and altered messages are rejected, the evidence names the proof, and each attacker is ejected by a leader quorum. The ON dial holds while the OFF dial drops. Use ATTACK (node and behaviour) or SPOOF to do it live.
3. **HQ dies.** KILL HQ: the mesh keeps fusing locally and a leader takes over assessments. Accuracy holds. NODE OFFLINE/ONLINE shows single-node loss. RESTART DEMO starts again.

## Controls

Buttons: GO DARK, RESTORE, KILL HQ, ATTACK (node and behaviour), SPOOF, NODE OFFLINE/ONLINE, RESTART DEMO.
Keys: `Space` pause, `G` god view (true behaviours), `F` fullscreen, `1` `3` `6` speed, `L` activity log, `M` sound.

## Scoreboard

Each tile answers one judging criterion:

| Tile | Criterion |
| --- | --- |
| Accuracy, trust ON vs OFF | Analytical value |
| Attackers caught, mean time-to-eject | Security (CC1) |
| False ejections (expected 0) | Robustness |
| Delivery ratio and median delay in blackout | Works when systems fail |
| Accuracy after HQ loss | Decentralisation |
| Reports graded, audit entries | Data handling and sourcing |
| Forged messages rejected | Security |
| Reports auto-processed vs flagged | Overload |

`python server/smoke.py` prints the same numbers from a real 540 s run, for the pitch.

## The ON/OFF idea

The server runs the same seeded world twice in lockstep: once with the trust system ON (signatures and hop chains checked, evidence gathered, weighted fusion, leaders eject liars by quorum) and once OFF (nothing verified, unweighted plurality). Both meshes face the same compromised nodes, so the two accuracy dials show directly what the trust machinery buys.

## Server API

`WS /ws` pushes a snapshot about 20 times per wall second (10 sim ticks per second at 1x), carrying every undelivered event with a `seq`. `POST /cmd` takes `{"cmd": ..., ...}`:

| cmd | args |
| --- | --- |
| `go_dark`, `restore` | none |
| `kill_hq` | none: HQ goes offline |
| `spoof` | optional `node`: inject a forged message |
| `offline` | `node`, `value` true (offline) or false |
| `turn` | `node`, `behaviour` (`liar`, `tamperer`, `sleeper`, `honest`) |
| `speed` | `value` 0.25, 0.5, 1, 3 or 6 |
| `view` | `value` `"on"` or `"off"` (which engine the map shows) |
| `pause` | optional `value` true/false (toggles if omitted) |
| `reset` | optional `seed`: restart with the scenario |
| `autoplay` | `value` true: restart with the scenario; false: restart as the manual sandbox |
| `replay` | `name`: stream `recorded/<name>.jsonl`; `live` returns to the live sim |

Bad arguments return 400 with a message. The scripted attackers, blackout and HQ loss live in `sim/scenario.py`.

## Record a golden run

```
.venv/bin/python -m sim.record --seed 7 --out recorded/golden.jsonl
```

One snapshot per sim second, scripted scenario included (`--manual` for none). The same seed gives the same file.

## Replay as the fallback

If the live sim misbehaves on stage, stream the recording. It plays at the live frame rate and speed (1x, 3x, 6x) with the activity log events intact:

```
curl -XPOST localhost:8000/cmd -H 'content-type: application/json' -d '{"cmd":"replay","name":"golden"}'
curl -XPOST localhost:8000/cmd -H 'content-type: application/json' -d '{"cmd":"replay","name":"live"}'   # back to the live sim
```

The recording holds on its last frame. `/health` shows `"mode":"replay"` while it plays. RESET also returns to the live sim.

## Known limits

Colluding majorities, Sybil nodes, compromised leader keys and a fully compromised HQ (as opposed to a dead one) are out of scope. Battery, metadata hiding, link loss and message splitting are limits, not features. Future work: more analysts, threshold keys, key rotation, proof of presence.
