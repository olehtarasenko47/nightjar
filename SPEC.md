# NIGHTJAR: technical specification for build agents

Version 1, 12 Dec 2026. Audience: AI coding agents, with Oleh as reviewer.
Read this whole file before writing code. If something is ambiguous, pick the simplest reading, record it in `DECISIONS.md` (one line), and continue. Do not ask Oleh unless blocked for more than 10 minutes.

## 1. Goal

Demo app for a hackathon (SpyHack 2026) entered in three challenges at once:

- **CC1, build trust in a system made of untrusted parts:** a mesh where some nodes are compromised and the system still produces correct intelligence.
- **Going Dark:** a decentralised system that works with no internet, power or central server.
- **Intelligence Evolved:** a tool that supports each stage of the intelligence cycle.

Story: a resistance network of field cells in blackout Manchester. Cells observe checkpoints, pass signed reports by radio hops and couriers, HQ fuses them into assessments, while three nodes are turned (liar, tamperer, sleeper). The system detects and ejects them.

Everything is simulated. No real networking, hardware or internet at runtime. The finished demo must look striking and run reliably for a 3-minute talk.

## 2. Hard constraints

- Time: usable build in 6 hours. Milestone gates in section 12. Feature freeze at 16:30.
- Python 3.11+ for sim and server. Allowed deps: `fastapi`, `uvicorn[standard]`, `pynacl`, `pytest`. Nothing else.
- Frontend: one `web/index.html` plus `web/app.js` and `web/style.css`. Vanilla JS, Canvas 2D, no build step, no CDN, no external fonts or images (the demo runs offline). Use `ui-monospace, Menlo, Consolas, monospace`.
- Determinism: same seed gives the same run. No `random.*` module-level calls, no `time.time()` or wall clock inside `sim/`. Use `random.Random(f"{seed}:{subsystem}")` per subsystem.
- The `sim/` package imports nothing from `server/` or any web library.
- Files under 400 lines each. No clever abstractions. Plain dataclasses and functions.

## 3. Repository layout

```
nightjar/
  SPEC.md                 this file
  AGENTS.md               rules for agents (section 14)
  DECISIONS.md            one-line decisions log
  pyproject.toml / requirements.txt
  sim/
    config.py             all tunable constants (section 13)
    models.py             dataclasses: Node, Bundle, Hop, Report, Assessment, Event
    crypto.py             keys, sign, verify, hash
    world.py              map layout, checkpoints, ground truth
    mesh.py               contacts, couriers, store-and-forward, receipts
    behaviours.py         honest, liar, tamperer, sleeper
    intel.py              tasking, collection, analysis, grading, dissemination
    trust.py              evidence, scores, ejection quorum
    engine.py             Engine (one run) and SimPair (trust ON and OFF in lockstep)
    scenario.py           scripted timeline + manual commands
    snapshot.py           Engine -> JSON-able dict (section 5)
  server/app.py           FastAPI app, /ws, /cmd, serves web/
  web/index.html app.js style.css
  tests/                  pytest (section 11)
  recorded/               fallback run JSONL (generated)
```

Run: `uvicorn server.app:app --port 8000` then open `http://localhost:8000`.

## 4. Simulation model

### 4.1 Time and space

- 1 tick = 1 simulated second. Server runs 10 ticks per wall second at speed 1x, with speed 1x, 3x, 6x. Default scenario length 540 s (3 minutes wall at 3x).
- Map is 1000 x 700 abstract units. Real-world feel only comes from the drawn backdrop.

### 4.2 Nodes (15 total)

| Id | Role | Notes |
| --- | --- | --- |
| `HQ` | analyst, tasking authority | centre of map, (500, 350) |
| `A1`..`A4` | cells of cluster A (north-west) | `A1` is the leader and has a backbone link |
| `B1`..`B4` | cluster B (north-east) | `B1` leader |
| `C1`..`C4` | cluster C (south) | `C1` leader |
| `K1`, `K2` | couriers | mobile, loop A1 -> HQ -> B1 -> HQ -> C1 -> HQ, K2 reversed and offset |

That is 1 + 12 + 2 = 15 nodes. Cluster members sit within radio range of each other (R = 170). Clusters are more than 300 units apart so they are only connected via the backbone, HQ and couriers.

Each node holds: ed25519 keypair (seeded), bundle store `{bundle_id: Bundle}`, `seen` set, trust table `{peer_id: [a, b]}`, `revoked` set, behaviour object, `cluster`, `is_leader`.

### 4.3 Links

- Radio link: two nodes in contact when distance ≤ R = 170 and neither is revoked by the other.
- Backbone links: `HQ-A1`, `HQ-B1`, `HQ-C1`, always on, bandwidth 6 bundles per tick, until Go Dark. After Go Dark they are off. Restore re-enables them.
- Radio links carry 3 bundles per tick per direction. Transit time 2 ticks (for animation).
- Blackout also marks `blackout=true` in the snapshot; this is a visual flag only.

### 4.4 Bundle format

```python
@dataclass
class Hop:
    node: str            # forwarder id
    body_hash: str       # sha256 hex of body bytes as this node sent them
    sig: str             # hex ed25519 over f"{bundle_id}|{body_hash}|{node}"

@dataclass
class Bundle:
    id: str              # sha256 hex of canonical(author, type, body, created)[:16]
    type: str            # TASKING | REPORT | ASSESSMENT | RECEIPT | ACK | REVOCATION
    author: str
    created: int         # sim second
    ttl: int             # seconds of validity (default 240)
    body: dict           # JSON-able, canonical dump with sort_keys
    sig: str             # author's ed25519 over canonical(id, type, author, created, body)
    hops: list[Hop]      # appended by each forwarder
```

Body shapes:

- `TASKING`: `{task_id, checkpoint}`. Author `HQ`.
- `REPORT`: `{task_id, checkpoint, value, grid}` with `value` in `{CLEAR, PATROL, CONVOY}`.
- `ASSESSMENT`: `{task_id, checkpoint, value, confidence, grade, rev, reports: [full REPORT bundles as dicts]}`. Author `HQ`. Includes the reports so any node can re-verify (section 8.3).
- `ACK`: `{ids: [report_id, ...]}`. Author `HQ`, issued every 30 s.
- `RECEIPT`: not flooded. Returned directly to the sender on accept. `{bundle_id, custodian}` signed by the custodian.
- `REVOCATION`: `{target, reason, signers: [{leader, sig}]}`. Needs at least 2 valid leader signatures (`A1`, `B1`, `C1`), excluding the target if the target is a leader.

### 4.5 Store-and-forward

Every tick, for each contact pair (u, v) with remaining bandwidth:

1. u and v exchange summaries (set of bundle ids not expired).
2. For each id one has and the other lacks (oldest first, up to bandwidth): the sender appends its `Hop`, the receiver runs `receive()`:
   - skip if sender is revoked by receiver;
   - ON mode: verify author signature; verify hop chain (section 8.1); on failure drop and emit evidence; on success store and return a `RECEIPT`;
   - OFF mode: store without checks.
3. Expired bundles (age > ttl) are deleted from stores.

Couriers move at 20 units per second along their waypoint loop and pause 5 s at each stop. They are ordinary nodes otherwise; they are not trusted more.

## 5. Intelligence cycle

All five stages emit `Event`s (section 6) so the UI ribbon can light up.

1. **Direction:** `HQ` issues a `TASKING` every 45 s, rotating through checkpoints `CP1`..`CP6`, each located inside observation range of 3 to 5 cells across clusters.
2. **Collection:** a cell that holds a `TASKING` and is within 220 units of the checkpoint creates one signed `REPORT` per task. Honest cells report the true state with probability 0.9, else a random wrong value (noise). Reports are authored once and flooded like any bundle.
3. **Processing:** HQ validates signatures, rejects duplicates, grades each report (section 5.1).
4. **Analysis:** for each `task_id`, HQ publishes an `ASSESSMENT` when it holds at least 4 reports or the task is 120 s old with at least 1 report. Late reports may trigger revision `rev` 2 and 3 (maximum).
5. **Dissemination:** `ASSESSMENT` is flooded to all nodes. Cells can show it as "briefing received".
6. **Feedback:** every receiving node re-verifies the assessment (section 8.3) and updates its own trust tables; HQ tasking prefers checkpoints with low-confidence assessments.

### 5.1 Grading and fusion

Admiralty-style grade per report: reliability letter from HQ's trust in the author: `A ≥ .85`, `B ≥ .70`, `C ≥ .50`, `D ≥ .35`, `E ≥ .20`, else `F`. Credibility digit from corroboration: `1` three or more agreeing independent sources, `2` two, `3` one, `4` uncorroborated, `5` contradicted by a higher-trust source, `6` cannot judge.

Fusion (ON mode): `w_i = T(author_i)^2`. Independence: reports from the same cluster have their weights scaled so the cluster's total weight is at most 1.0. Per-author share cap: no single report exceeds 40% of total weight (clip, renormalise once). Verdict = value with the greatest summed weight. `confidence = winning_weight / total_weight * min(1, n_clusters_supporting / 2)`.

Fusion (OFF mode): `w_i = 1`, simple plurality, no caps, no signature verification.

## 6. Adversary behaviours (`behaviours.py`)

| Name | Behaviour | Detection (ON mode) |
| --- | --- | --- |
| honest | normal | n/a |
| liar | on tasking reports the most harmful wrong value: `CLEAR` if truth is `PATROL` or `CONVOY`, else `CONVOY` | contradicted by independent trusted sources (8.3) |
| tamperer | on forwarding a `REPORT`, rewrites `body.value` (`CONVOY` becomes `CLEAR`, `CLEAR` becomes `CONVOY`) and keeps the old author signature; also drops 40% of bundles it should forward | signature check fails; hop chain blames it. Drops are caught by the missing ACK rule (8.2) |
| sleeper | honest until its flip time, then becomes liar | contradiction evidence, fast loss of trust |

Scenario: `A3` is the tamperer (active from t=100), `B2` is the liar (from t=150), `C3` is the sleeper (flips at t=330). Checkpoint `CP3` is forced to `CONVOY` from t=200 to t=320 so the liar's `CLEAR` is dangerous. All times and ids live in `scenario.py` and are overridable by commands.

## 7. Trust engine (`trust.py`)

Each node `i` keeps `[a, b]` for every other node `j`, initial `[1, 1]`. `T_ij = a / (a + b)`.

Evidence updates (values in `config.py`):

| Evidence | Update to target |
| --- | --- |
| report corroborated by 2+ independent trusted sources | `a += 1`, with `a` capped at `A_CAP = 8` |
| report contradicted by a quorum verdict | `b += LIE_PENALTY = 6` |
| signature or hop-hash failure blaming a node | `b += TAMPER_PENALTY = 8` |
| unacked custody (drop evidence) | `b += 2` per event, only counted if the same custodian is blamed for 2 or more of my reports |

Every 10 s, decay: `a = 1 + (a - 1) * 0.99`, `b = 1 + (b - 1) * 0.99`.

Effective trust used in fusion at HQ: `T_eff = 0.7 * T_own + 0.3 * mean(T_peer_j for peers with T_own > 0.6 that report on j)`. Peer recommendations are carried as an optional `trust_digest` in each node's own `REPORT` bodies; **cut this term (use `T_eff = T_own`) if behind schedule**.

Trust ON/OFF: OFF mode skips verification, evidence, ejection and uses unweighted plurality.

### 7.1 Ejection

Each leader (`A1`, `B1`, `C1`) checks every 10 s. If `T_leader(target) < EJECT_T = 0.35` and `(a + b - 2) ≥ MIN_EVIDENCE = 6`, it proposes a `REVOCATION`, signing it. Other leaders co-sign if their own `T(target) < 0.45`. With 2 valid leader signatures (accused leader excluded), the bundle floods the mesh. Receivers verify the leader signatures against known leader keys, add the target to `revoked`, stop exchanging with it and drop its stored bundles. Ejected nodes show as grey on the map.

An ejected node can still emit bundles; honest nodes ignore it.

## 8. Detection rules in detail

### 8.1 Hop chain verification

On receive of bundle `B` from sender `s`:

1. Compute `h_now = sha256(canonical(B.body))`.
2. Verify author signature. If valid and `B.hops` all verify, accept.
3. If invalid: find culprit. Walk the hops: `prev = hash_at_author` (computed at creation, stored in `Bundle.id`'s derivation); the first hop whose `body_hash != prev` is the culprit. If every hop's hash equals `h_now` and the author signature fails, the culprit is the hop that first declared `h_now` (the one that changed it). If there are no hops, blame `s`.
4. Emit `Event(kind="evidence", type="tamper", target=culprit)` and apply `TAMPER_PENALTY` to `T_i(culprit)`.

### 8.2 Drop detection

Authors remember `{bundle_id: first_custodian}` from receipts. HQ publishes `ACK` listing report ids it holds every 30 s. At `created + 90 s`, if a report is not in any seen ACK, blame its first custodian (counted per 2 or more misses, see section 7).

### 8.3 Verifiable analysis (decentralised lie detection)

`evaluate_assessment(node, assessment)` runs on every node that receives an assessment:

1. Verify each embedded report's author signature. Drop invalid ones (tamper evidence applies).
2. Recompute the verdict using the node's own trust table and the same fusion function.
3. If the recomputed verdict agrees with at least 2 independent clusters and confidence ≥ 0.6: for each embedded report whose value disagrees, author gets `LIE_PENALTY`; for each agreeing report, author gets corroboration `a += 1`.
4. If the node's recomputed verdict differs from HQ's, emit `Event(kind="dispute")` (shows as a flashing warning; optional).

This keeps HQ from being a trust authority: any node can check HQ's work.

## 9. Snapshot schema (the contract between sim and web)

The server sends one JSON object per frame on `/ws`. The frontend must tolerate missing optional keys. Version field `v: 1`.

```json
{
  "v": 1,
  "t": 214,
  "speed": 3,
  "blackout": true,
  "mode": "pair",
  "world": {
    "w": 1000, "h": 700,
    "checkpoints": [{"id": "CP3", "x": 640, "y": 210, "truth": "CONVOY"}]
  },
  "nodes": [
    {"id": "B2", "x": 700, "y": 150, "role": "cell", "cluster": "B",
     "leader": false, "state": "ok|doubt|hostile|ejected",
     "truth_behaviour": "liar", "trust_hq": 0.12, "trust_consensus": 0.18,
     "ejected": false, "store": 7}
  ],
  "links": [{"a": "A1", "b": "A2", "kind": "radio|backbone", "active": true}],
  "packets": [{"id": "p91", "from": "A2", "to": "A1", "type": "REPORT",
               "sent": 212, "arrive": 214, "tampered": false}],
  "events": [{"t": 213, "kind": "evidence", "stage": "analysis",
              "text": "A3 altered report r_2f in transit (hash mismatch at hop 2)",
              "node": "A3", "severity": "alert"}],
  "cycle": {"stage": "analysis", "counts": {"direction": 4, "collection": 11,
            "processing": 11, "analysis": 4, "dissemination": 4, "feedback": 9}},
  "assessments": [{"task_id": "T5", "checkpoint": "CP3", "value": "CONVOY",
                   "confidence": 0.91, "grade": "A1", "correct": true, "rev": 1,
                   "mode_on": {"value": "CONVOY", "correct": true},
                   "mode_off": {"value": "CLEAR", "correct": false}}],
  "metrics": {
    "on":  {"accuracy_rolling": 0.92, "accuracy_total": 0.88, "delivery_ratio": 0.81,
            "median_delay_s": 24, "ejected": ["B2"], "time_to_eject": {"B2": 38}},
    "off": {"accuracy_rolling": 0.5,  "accuracy_total": 0.55, "delivery_ratio": 0.80,
            "median_delay_s": 25, "ejected": [], "time_to_eject": {}}
  }
}
```

Rules:

- `truth_behaviour` is shown only in the "god view" toggle (key `G`); the normal view shows `state` (derived from `trust_consensus`: `ok ≥ .6`, `doubt ≥ .35`, `hostile` below, `ejected` if revoked).
- `mode: "pair"` means the server runs trust ON and OFF in lockstep from the same seed; `nodes`/`links`/`packets` describe the one being viewed (`view` command), `metrics` always has both.
- Packets with `tampered: true` get a distinct red flicker.
- Snapshot size should stay under 30 KB; cap `assessments` to the latest 8.
- **Amendment 1 (approved by Oleh, 12 Dec):** each event gets an optional integer `seq` (monotonic per run, starting at 1). `events` carries every event not yet delivered to the client, up to 60 per frame, instead of the latest 12. Event shape is otherwise unchanged. WEB dedups by `seq`. The UI shows a full scrollable activity log (section 19).

## 10. Server (`server/app.py`)

- `GET /` serves `web/index.html`; static files under `/static`.
- `WS /ws`: server pushes a snapshot every frame (about 20 per wall second; the sim steps `speed * 10 / 20` ticks per frame, interpolated by `t` fractional in the UI). Also pushes events.
- `POST /cmd` with JSON `{cmd, ...}`:

| cmd | args | effect |
| --- | --- | --- |
| `go_dark` | none | disable backbone, set `blackout` |
| `restore` | none | re-enable backbone |
| `turn` | `node`, `behaviour` | set behaviour now (`liar`, `tamperer`, `sleeper`, `honest`) |
| `speed` | `value` 1, 3, 6 | change sim speed |
| `view` | `"on"` or `"off"` | which engine the map shows |
| `reset` | `seed` (optional) | restart run |
| `autoplay` | `true/false` | run the scripted scenario or wait for buttons |
| `replay` | `name` | stream `recorded/<name>.jsonl` instead of live sim (fallback) |

- Recording: `python -m sim.record --seed 7 --out recorded/golden.jsonl` writes one snapshot per sim second. `replay` serves it at the same frame rate.

## 11. Tests (`tests/`, pytest)

Agents must keep these green; run `pytest -q` before every commit.

1. `test_crypto`: sign/verify roundtrip, tampered body fails.
2. `test_determinism`: same seed gives identical snapshot hash at t=200 across two runs.
3. `test_mesh_partition`: after `go_dark`, a report authored in cluster A reaches HQ via a courier within 120 s.
4. `test_tamper_detected`: with `A3` tamperer, within 90 s of its first alteration, some honest node's `T(A3)` < 0.35 and the evidence event names `A3` (not the author).
5. `test_liar_ejected`: `B2` liar is revoked network-wide within 120 s of turning, with at least 2 leader signatures.
6. `test_sleeper_ejected`: `C3` is ejected within 240 s of flipping, and its trust before flip was above 0.7.
7. `test_no_false_ejection`: over 20 seeds with no attackers, zero honest nodes ejected.
8. `test_on_beats_off`: with all three attackers, accuracy_total ON ≥ 0.8 and OFF ≤ 0.65 at t=540 on the demo seed; on at least 15 of 20 seeds ON exceeds OFF by 0.15.
9. `test_snapshot_schema`: snapshot validates against the keys in section 9.

If a threshold in a test fails, tune constants in `config.py` first, not the test.

## 12. Milestones and definition of done

| Gate | Time | Done means |
| --- | --- | --- |
| M0 Skeleton | 12:15 | `uvicorn` runs, `/ws` streams a fake-then-real snapshot, canvas draws map and 15 glowing nodes |
| M1 Mesh | 13:30 | Tests 1, 2, 3 pass; packets animate; Go Dark dims the city and clusters survive via couriers |
| M2 Intel | 15:15 | Reports signed and flooded, assessments appear with grades, cycle ribbon lights up in order |
| M3 Adversaries | 16:30 | Tests 4 to 9 pass; ejection visible; ON/OFF dials working |
| M4 Demo | 17:30 | Scenario buttons, evidence log, golden recording, README with run steps, 2 minute backup video |

Run the app and look at it at every gate; passing tests is not enough. A milestone is not done if the demo path from the previous gate is broken.

## 13. Config (`sim/config.py`) starting values

```python
SEED = 7
TICK_HZ_AT_1X = 10
RADIO_RANGE = 170
OBS_RANGE = 220
BACKBONE_BW = 6
RADIO_BW = 3
BUNDLE_TTL = 240
COURIER_SPEED = 20
TASK_EVERY = 45
ANALYSIS_MAX_WAIT = 120
OBS_ACCURACY = 0.9
A_CAP = 8
LIE_PENALTY = 6
TAMPER_PENALTY = 8
DROP_PENALTY = 2
DECAY = 0.99          # applied every 10 s
EJECT_T = 0.35
COSIGN_T = 0.45
MIN_EVIDENCE = 6
AUTHOR_SHARE_CAP = 0.4
CLUSTER_WEIGHT_CAP = 1.0
```

## 14. Visual specification (`web/`)

Goal: a judge walking past sees something cinematic. This is a priority, not polish.

- **Palette:** background `#05080d`; map lines `#10202e`; canals and river `#0b2a3d`; trusted `#39ff88`; doubtful `#ffb020`; hostile `#ff3355`; ejected `#5b6672`; courier `#4cc9ff`; assessment gold `#ffd166`; text `#cfe8ff`.
- **Layers (draw in order):** backdrop map (hand-drawn paths: rail lines, a canal, river Irwell, a few block outlines for Manchester feel, drawn once to an offscreen canvas) → faint grid → links (dim lines, backbone thicker with dashed glow) → packet trails → nodes → labels → checkpoint markers (diamonds) → scanline overlay (CSS repeating gradient, 6% opacity) → vignette.
- **Nodes:** ring with inner dot, glow via `shadowBlur`, colour by `state`. Size: HQ largest, leaders larger. Pulse animation on events. Ejected nodes get a strike-through ring and fade to grey. A tiny arc around each node shows `trust_consensus` as a gauge.
- **Packets:** bright short streak that eases from `from` to `to` using sim time; colour by type (REPORT cyan, TASKING white, ASSESSMENT gold, REVOCATION red). Tampered packets flicker red and emit a small spark.
- **Go Dark:** over 1.5 s, global brightness drops to 35%, backbone links flicker and die, a "NO SIGNAL" banner flashes, radio links in clusters stay bright. Restore reverses it.
- **Intel ribbon (top):** six chips DIRECTION → COLLECTION → PROCESSING → ANALYSIS → DISSEMINATION → FEEDBACK with live counts; a chip glows when an event of that stage fires.
- **Right panel:** assessments list (checkpoint, value, confidence, grade) each with two badges showing what trust ON and OFF concluded, and a green tick or red cross against truth.
- **Left panel:** trust bars for all non-courier nodes sorted by trust, with sparkline history of the last 60 s.
- **Bottom:** teletype evidence log, 12 lines, typewriter effect, severity colours, e.g. `[T+214] A3 altered report r_2f in transit (hash mismatch, hop 2)`.
- **Top right:** two big dials, "ACCURACY, TRUST ON" and "ACCURACY, TRUST OFF", animated needle, with the delta shown.
- **Controls:** buttons GO DARK, RESTORE, TURN NODE (dropdown), SLEEPER WAKES, TRUST ON/OFF view toggle, SPEED, RESET, AUTOPLAY. Keyboard: `G` god view (shows true behaviours), `Space` pause, `1/3/6` speed, `F` fullscreen.
- **Resolution:** designed for 1920x1080 projector, scales with `devicePixelRatio`, readable down to 1366x768.
- **Performance:** 60 fps target with 15 nodes and under 60 live packets. Use `requestAnimationFrame`, interpolate between snapshots, avoid per-frame allocations.
- Optional if time allows: typed intro title card, subtle WebAudio blips on report/assessment/ejection, mute by default.

## 15. Agent roles and working rules

Run agents in parallel from M0. Contract first: section 9 is frozen at the start; any change to it is recorded in `DECISIONS.md` and announced in the other agent's session.

| Agent | Owns | Must not touch |
| --- | --- | --- |
| **SIM** | `sim/`, `tests/`, `recorded/` | `web/` |
| **WEB** | `web/`, mock snapshot generator `web/mock.js` (a scripted fake feed so WEB works before SIM does) | `sim/` |
| **GLUE** | `server/`, `README.md`, record/replay tooling, packaging | `sim/` internals, `web/` internals |

GLUE can be the same session as SIM after M0.

Rules for all agents (`AGENTS.md` copies this):

1. Read `SPEC.md` first. Smallest change that satisfies the spec. No new dependencies.
2. Commit every 30 minutes, small commits, message format `M1: courier movement`. Tag each milestone `m0`..`m4`.
3. Run `pytest -q` before committing sim changes; keep green.
4. No unrequested refactors. No new abstractions. No placeholder TODOs in committed code.
5. If a spec rule is infeasible in time, implement the simpler version listed under "cut" and note it in `DECISIONS.md`.
6. Before finishing a milestone, actually run the app, take a screenshot or short recording if you can, and describe what is visible.
7. Never leave the main branch broken at a milestone tag; fix or revert.
8. Tuning order when a demo metric looks wrong: `config.py` constants first, then logic.

### 15.1 Kickoff prompts

**SIM agent**
> Read `SPEC.md`. Implement the `sim/` package and `tests/` following section 4 to 8 and 11. Order: models, crypto, world, mesh with contacts and store-and-forward (test 1 to 3), behaviours, intel cycle, trust engine and ejection (tests 4 to 9). Produce snapshots exactly per section 9 through `snapshot.py`. Keep `sim/` free of web imports and wall-clock time. Report after each milestone gate with test results and the one metric that is weakest.

**WEB agent**
> Read `SPEC.md` sections 9 and 14. Build `web/index.html`, `app.js`, `style.css` as a cinematic Canvas 2D display driven only by the snapshot schema. First build `mock.js` that emits plausible snapshots (including a blackout, a tampered packet, an ejection, assessments with ON and OFF badges) so you can work without the sim. Switch to the real `/ws` when GLUE reports it is live. Check visually at 1920x1080 and 1366x768; deliver screenshots.

**GLUE agent**
> Read `SPEC.md` sections 3 and 10. Build `server/app.py` with `/ws`, `/cmd`, static serving, record and replay. Until SIM is ready, serve a stub engine that returns the schema with static data. Write `README.md` with run steps. Add a `make demo` or `run.sh` that starts the server and opens the browser.

## 16. Review checklist for Oleh

At each gate, check in this order (about 5 minutes):

1. `pytest -q` is green; see the failing test names if not.
2. Start the app, press AUTOPLAY, watch 3 minutes at 3x. Does the story from the demo script happen with no manual help?
3. Trust ON vs OFF dials diverge after the attackers turn.
4. Evidence log lines name the right node for the right reason (tamper blames the tamperer, not the author).
5. No honest node ejected in the golden run.
6. Looks: glow, motion and Go Dark effect read clearly from 3 metres away.
7. `DECISIONS.md` has nothing alarming.

## 17. Demo script hooks

| Beat | Trigger | Required visible result |
| --- | --- | --- |
| Go dark | button `GO DARK` | city dims, backbone dies, NO SIGNAL, clusters still pulse |
| Courier delivery | automatic | a packet visibly rides courier `K1` to HQ |
| Intel cycle | automatic | ribbon lights in order, assessment appears with grade |
| Turn a node | button `TURN NODE` B2 liar | OFF dial drops, ON dial holds |
| Evidence | automatic | log line naming the proof, node ring turns amber then red |
| Ejection | automatic | revocation packet floods red, node greys out, time-to-eject shown |
| Sleeper | button `SLEEPER WAKES` | trust bar of C3 high then falls, ejected within about 4 minutes sim time |

## 18. Known limits (say them in the pitch)

Colluding majorities, Sybil nodes, compromised leader keys and a compromised HQ are out of scope. Mitigations noted for "future work": more analysts, threshold keys, key rotation, proof of presence.

## 19. Activity log (Amendment 1)

Goal: Oleh can see and understand what the system is doing at any moment, in plain English.

- **SIM** emits an `Event` for every meaningful action, with a human sentence in `text`, the stage in `stage`, the acting node in `node`, and `severity` of `info|ok|warn|alert`. Cover: tasking issued; report created (checkpoint, value); bundle handed over at a courier pickup or delivery; first delivery of a bundle to HQ; signature or hop check pass or fail with the blamed node; drop suspected; ACK issued; assessment published (value, confidence, grade, number of reports, why: weights and clipping); trust change with reason; ejection proposed, co-signed and completed; go dark and restore; behaviour turns. Do not log every radio hop (too noisy); log one line per bundle per first arrival at a new cluster or at HQ.
- **GLUE** sends all undelivered events (max 60) per frame, assigns `seq` if the engine does not, and keeps replay compatible.
- **WEB** shows a log panel: newest at bottom, auto-scroll with pause on hover or key `L` toggle expand, severity colours, stage tag, `T+` timestamp, filter by stage chips and by node (click a node), and a "why" detail line where present. Replaces the 12-line teletype for detail; the teletype stays as a short strip.

**Layout amendment (Oleh, 12 Dec):** the activity log is a full-height side window on the right, chat-style (newest at the bottom, auto-scroll, filters in its header), about 25% of the width. The map must fit completely in the remaining area at any browser size (no cropping, no scrollbars, letterbox if needed). The bottom teletype strip is dropped in favour of this panel. Other section 14 panels (ribbon, trust bars, assessments, dials, controls) are arranged by WEB around the map so nothing overlaps it; if space is tight, assessments go into a tab or section of the side window.

## 20. Judging focus and final scope (Amendment 2, Oleh, 12 Dec)

Context: judging 18:00, 3 minutes per team including questions (SpyHack 2026 guide). Targets: **From Manchester with Love (lead; CC1 is the NCSC problem-book item, 'build trust in a system made of untrusted parts')**, with Intelligence Evolved and Going Dark as supporting fits. From Manchester with Love criteria, in order: technical execution; problem understanding (a focused part of the problem, why it matters, who has it); security and robustness; innovation; presentation; impact and feasibility (route to real use, cost, scale, data). Prepare a one-sentence problem statement and be honest about what is left. Everything on screen must earn marks against a judged criterion, or be hidden.

**Optional HQ.** HQ is a convenience, not a dependency. A KILL HQ command takes it offline. Every node fuses locally from the reports it holds. If HQ is silent for 30 s, the lowest-id live leader takes over tasking and assessments; others keep re-verifying it. Accuracy must hold after HQ dies.

**Scoreboard** (top strip, each tile tagged with its criterion): accuracy ON vs OFF (Analytical value); attackers caught and mean time-to-eject (Security, CC1); false ejections, expected 0 (Robustness); delivery ratio and median delay in blackout (Works when systems fail); accuracy after HQ loss (Decentralisation); reports graded and audit entries (Data handling and sourcing); forged messages rejected (Security); reports auto-processed vs flagged (Overload).

**UI scope.** Keep: map, nodes, links labelled with real technology, packets, scoreboard, dials, stage tag, assessments with evidence drawer, audit trail (downloadable), controls: GO DARK, RESTORE, KILL HQ, ATTACK (node + behaviour), SPOOF, NODE OFFLINE/ONLINE, RESTART DEMO. The demo starts with the scripted scenario running; a manual sandbox is `?manual=1`. Cut from the UI: trust sparklines, stage and node log filters, ON/OFF map view toggle, 0.25x/0.5x speeds, the autoplay toggle, store counts, extra panels. Code may stay; screen may not.

**Schema, Amendment 2 (optional keys only):** `authority: {hq: up|down, assessor: id}`; `assessments[].evidence` ([{author, value, weight, grade, note}]); `packets[].encrypted`; `nodes[].online`; `links[].tech`; `metrics.on.{forged_rejected, graded, audit, overload:{processed, flagged}, accuracy_post_hq_loss}`. No existing key changes. WEB tolerates absence.

**Cuts:** courier routing is stretch only; battery, metadata hiding, link loss and message splitting are limits, not features.

**Schedule:** deadlines and freezes are set by Oleh only. Agents and the orchestrator do not invent them. If something cannot be done or is not passing tests, report it and Oleh decides whether to keep or drop it.

**Live view vs final report (Oleh, 12 Dec).** Live view keeps only: map, three hero numbers (accuracy ON vs OFF; attackers caught with false ejections; accuracy after HQ loss), HQ and blackout status, story caption, audit trail, threats and defences tab, controls. Delivery ratio and delay, reports graded, audit entry count, auto-processed vs flagged, forged-rejected count, per-attacker times, trust bars and node details move into the final report. The report (shown at end of run, and any time via REPORT or key R) is built client-side from snapshots, accumulated events and assessments, with no schema change: verdict headline; timeline strip of attacks, detection, ejection, blackout, HQ kill and spoof; accuracy per task ON vs OFF with the cost of each wrong OFF answer; per-attacker cards (behaviour, who caught it, proof line, time to detect and eject, bad reports accepted before ejection); resilience (blackout delivery and delay vs normal, HQ takeover time, post-loss accuracy); integrity (forged rejected, false ejections, graded, audit entries, overload); each number tagged with its judging criterion; honest limits. Downloadable (JSON and printable page).
