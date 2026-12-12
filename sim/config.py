"""All tunable constants (SPEC section 13). Tune here before touching logic."""

SEED = 7
TICK_HZ_AT_1X = 10
RADIO_RANGE = 170
OBS_RANGE = 240
BACKBONE_BW = 6
RADIO_BW = 3
TRANSIT_TICKS = 2
BUNDLE_TTL = 240
COURIER_SPEED = 20
COURIER_PAUSE = 5
TASK_EVERY = 36
ANALYSIS_MAX_WAIT = 120
OBS_ACCURACY = 0.99
A_CAP = 8
LIE_PENALTY = 4
TAMPER_PENALTY = 8
DROP_PENALTY = 2
DECAY = 0.99          # applied every 10 s
DECAY_EVERY = 10
EJECT_T = 0.35
COSIGN_T = 0.45
MIN_EVIDENCE = 9
AUTHOR_SHARE_CAP = 0.4
CLUSTER_WEIGHT_CAP = 1.0

# Added beyond section 13 (needed by the spec's rules, kept here so they are tunable)
SCENARIO_LEN = 540
ACK_EVERY = 10          # doubles as the authority heartbeat; narrated every ACK_NARRATE seconds
DROP_CHECK_AFTER = 90
TAMPER_DROP_P = 0.4
MAX_REV = 3
STATE_OK = 0.6
STATE_DOUBT = 0.35
MAP_W = 1000
MAP_H = 700
TASK_FIRST = 3        # first tasking at this tick, then every TASK_EVERY
REVISE_GAP = 10       # minimum seconds between assessment revisions
INIT_A = 2.0          # starting trust prior [a, b] = [2, 1], so strangers start "ok" (SPEC says [1, 1])
INIT_B = 1.0
QUORUM_CONF = 0.6     # minimum recomputed confidence before a node judges reports (SPEC 8.3)
TASK_CP_OFFSET = 1  # rotation starts at CP2 so CP3 is tasked at t=255 (forced-CONVOY window) and attackers get enough tasks
TRUTH_WEIGHTS = (1, 4, 5)   # relative odds of CLEAR, PATROL, CONVOY at a checkpoint
ACK_NARRATE = 30
HQ_SILENCE = 30       # seconds without a word from the assessor before the lowest live leader takes over
SCRIPT_DARK = (200, 320)   # scripted go dark / restore ticks
SCRIPT_KILL_HQ = 330          # right after the blackout, so the takeover has time to finish assessments
SCRIPT_CELL_OFFLINE = (260, 290)  # scripted: cell A2 drops off the mesh, then rejoins
SCRIPT_KILL_LEADER = 500          # scripted: the takeover leader A1 dies, B1 takes over
COURIER_DETOUR = False  # stretch: couriers avoid checkpoints a trusted CONVOY assessment flags
DETOUR_R = 150          # keep this far from a flagged checkpoint
DETOUR_TTL = 200        # an assessment only counts for this many seconds
DETOUR_CONF = 0.6
LOCAL_MIN_REPORTS = 3   # reports a node must hold on a task before it fuses locally (SPEC section 20)
LOCAL_EVERY = 5         # ticks between local fusion passes
SCRIPT_SPOOF = 60      # scripted forged ASSESSMENT claiming to be HQ
EVIDENCE_CAP = 5       # evidence rows kept per assessment in the snapshot (frame size)
