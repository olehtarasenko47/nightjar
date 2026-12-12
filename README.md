# NIGHTJAR

Built for SpyHack 2026, aimed at **From Manchester with Love** (CC1, the NCSC problem-book item: *build trust in a system made of untrusted parts*), with Intelligence Evolved and Going Dark as supporting fits.

**Problem (draft one-sentence statement, for Oleh to edit):** a field network cannot tell a compromised member from an honest one, so one liar, one tamperer or one dead HQ quietly poisons the picture; NIGHTJAR shows a mesh that verifies every report, ejects bad nodes by leader quorum, and keeps the right answer with no internet and no HQ.

Field cells in blackout Manchester observe checkpoints and pass signed reports by radio hops and couriers. Reports are graded and fused into assessments. Three nodes are turned (a liar, a tamperer and a sleeper), the mesh catches and ejects them, and the picture stays right when the backbone goes dark and when HQ itself dies. Everything is simulated and runs offline: no real networking, hardware or internet at runtime.

## Run

Python 3.11+. Dependencies: `fastapi`, `uvicorn[standard]`, `pynacl`, `pytest` (nothing else).

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh                 # starts http://localhost:8000 and opens the browser
```

`run.sh` works from any directory, uses `.venv` (or `../.venv`) if present, prints the URL, and skips opening a browser if `xdg-open`/`open` is missing. Set `PORT=9000` to change the port. If the port is taken it says so and exits. Without the script: `.venv/bin/python -m uvicorn server.app:app --port 8000`.

Open `http://localhost:8000/?live=1`. The server starts, and every RESET restarts, with the scripted scenario running **at 6x**, so a freshly loaded page shows the whole story with no button presses. It stops at t=540 and holds the final screen until RESTART DEMO. `?manual=1` is the manual sandbox (the page posts `autoplay false` once): no scripted attackers, you drive it with the buttons.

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

1. **Going dark.** The scripted blackout (about t=200 to 320) or GO DARK: the city dims, the backbone dies, NO SIGNAL flashes. Clusters keep talking on radio and couriers carry reports to HQ. Delivery ratio and median delay stay in the report.
2. **Trust in untrusted parts.** A tamperer, a liar and a sleeper turn at scripted times. Forged and altered messages are rejected, the evidence names the proof, and each attacker is ejected by a leader quorum. The ON dial holds while the OFF dial drops. Use ATTACK (node and behaviour) or SPOOF to do it live.
3. **HQ dies.** The scenario kills HQ at about t=380, or press KILL HQ: the lowest-id live leader takes over assessments and accuracy holds. NODE OFFLINE/ONLINE shows single-node loss. RESTART DEMO starts again.

## Controls

Buttons: GO DARK, RESTORE, KILL HQ, a node picker with ATTACK (node and behaviour), SPOOF and NODE OFFLINE/ONLINE, the speed buttons, RESTART DEMO.
Keys: `Space` pause, `G` god view (true behaviours), `F` fullscreen, `1` `3` `6` speed, `L` activity log, `M` sound.

The live view keeps the map, three hero numbers, HQ and blackout status, the story caption, the audit trail, threats and defences, and the controls. Everything else lives in the final report (SPEC section 20).

## Scoreboard and judging criteria

Each number answers one criterion. From Manchester with Love, in judging order:

| Criterion | What answers it |
| --- | --- |
| Technical execution | A deterministic simulation (same seed, same run), ed25519-signed bundles with per-hop hash chains, a 176-test suite, a smoke script that runs the full 540 s story |
| Problem understanding | A focused slice of CC1: trust in untrusted parts, in a field network with no internet and a mortal HQ |
| Security and robustness | Attackers caught and mean time-to-eject; forged messages rejected; false ejections (expected 0); accuracy after HQ loss |
| Innovation | Any node re-verifies HQ's analysis; leaders eject by quorum; the lowest-id live leader takes over when HQ is silent |
| Presentation | One map, three hero numbers, a story caption, trust ON vs OFF side by side |
| Impact and feasibility | Honest limits below; the sim shows the mechanism, not a fielded product |

Supporting tiles: delivery ratio and median delay in blackout (Going Dark: works when systems fail); reports graded and audit entries (Intelligence Evolved: data handling and sourcing); reports auto-processed vs flagged (overload).

`python server/smoke.py` prints these numbers from a real 540 s run at 6x, for the pitch.

## The ON/OFF idea

The server runs the same seeded world twice in lockstep: once with the trust system ON (signatures and hop chains checked, evidence gathered, weighted fusion, leaders eject liars by quorum) and once OFF (nothing verified, unweighted plurality). Both meshes face the same compromised nodes, so the two accuracy dials show directly what the trust machinery buys.

## Server API

`WS /ws` pushes a snapshot about 20 times per wall second (10 sim ticks per second at 1x), holding events back rather than letting a frame pass 28 KB, carrying every undelivered event with a `seq`. `POST /cmd` takes `{"cmd": ..., ...}`:

| cmd | args |
| --- | --- |
| `go_dark`, `restore` | none |
| `kill_hq` | none: HQ goes offline |
| `spoof` | optional `kind` `"ASSESSMENT"` (default) or `"TASKING"`: an outsider claims to be HQ and injects a forgery at a leader. No `node` argument (400). Calls `SimPair.spoof(kind)` |
| `offline` | `node`, `value` true (take offline, `SimPair.node_offline`) or false (back online, `SimPair.node_online`). `HQ` is refused: use `kill_hq`. Reply has `changed` |
| `turn` | `node` (not `HQ`), `behaviour` (`liar`, `tamperer`, `sleeper`, `honest`) |
| `speed` | `value` 0.25, 0.5, 1, 3 or 6 (default 6) |
| `view` | `value` `"on"` or `"off"` (which engine the map shows) |
| `pause` | optional `value` true/false (toggles if omitted) |
| `reset` | optional `seed`: restart with the scenario, at 6x |
| `autoplay` | `value` true: restart with the scenario; false: restart as the manual sandbox |
| `replay` | `name`: stream `recorded/<name>.jsonl` at 6x; `live` returns to the live sim |

Bad input of any kind (malformed JSON, wrong types, unknown nodes or commands, bodies over 16 KB) gets a 4xx with a message and never stops the server. Commands run on the event loop, so they cannot race the simulation. The scripted attackers, blackout and HQ loss live in `sim/scenario.py`.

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
