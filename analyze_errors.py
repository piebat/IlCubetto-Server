"""Summarises rotation-recognition errors across all tester sessions, for the
report's error-breakdown table (wrong move / lost-or-ambiguous reading /
cube released, out of N participants x 16 symbols).

Reads every logs/<user_id>/session_*.jsonl file and counts each live error
event by its `live_result.kind` ("wrong_move", "lost_reading", "released"),
deduplicated per (user_id, protocol_step, kind) so that several retries of
the same symbol are counted once -- one error incident per step, matching
how the protocol.csv row is eventually resolved.

"Wrong move" is reported in a single bucket here: this script cannot tell a
genuine tester slip from an algorithm misrecognition on its own (that is
exactly why the video clips in logs/<user_id>/clips/ exist). Use --list to
print every wrong_move incident with its saved clip, if any, for manual
video review, then edit ATTRIBUTED_TO_ALGORITHM below (or pass
--algorithm-errors) once the review is done.

Usage:
    python3 analyze_errors.py                      # summary table
    python3 analyze_errors.py --list                # + per-incident listing
    python3 analyze_errors.py --algorithm-errors 0   # after video review
"""
import argparse
import glob
import json
import os

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")


def iter_session_events(path):
    """Yields each JSON-decoded line of a session_*.jsonl log file, skipping
    blank or malformed lines."""
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def collect_incidents():
    """Returns a list of dicts, one per (user, step, kind) error incident,
    taking the first occurrence (earliest timestamp) of each."""
    incidents = {}
    for user_dir in sorted(glob.glob(os.path.join(LOG_DIR, "user_*"))):
        user_id = os.path.basename(user_dir)
        session_files = sorted(glob.glob(os.path.join(user_dir, "session_*.jsonl")))
        for session_file in session_files:
            for ev in iter_session_events(session_file):
                if ev.get("type") != "event":
                    continue
                live_result = ev.get("live_result")
                if not live_result:
                    continue
                kind = live_result.get("kind")
                if kind not in ("wrong_move", "lost_reading", "released"):
                    continue
                step = live_result.get("step", ev.get("protocol_step"))
                key = (user_id, step, kind)
                if key not in incidents:
                    incidents[key] = {
                        "user_id": user_id,
                        "step": step,
                        "kind": kind,
                        "expected": live_result.get("expected"),
                        "detected": live_result.get("detected"),
                        "recorded_at": ev.get("recorded_at"),
                        "session_file": os.path.basename(session_file),
                    }
    return sorted(incidents.values(), key=lambda d: (d["user_id"], d["step"] or 0))


def find_clip(user_id, kind):
    """Best-effort match of a saved clip to an incident, by kind (clips are
    named clip_<YYYYmmdd_HHMMSS_ffffff>_<kind>.mp4, see webcam_recorder.py);
    purely informational for the --list output. Returns the most recent
    matching clip, since timestamps aren't matched precisely."""
    clip_dir = os.path.join(LOG_DIR, user_id, "clips")
    candidates = sorted(glob.glob(os.path.join(clip_dir, f"clip_*_{kind}.mp4")))
    return candidates[-1] if candidates else None


def main():
    """Parses CLI arguments, prints the error-breakdown table, and
    optionally the per-incident wrong_move listing for video review."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true",
                         help="also print every wrong_move incident, for manual video review")
    parser.add_argument("--algorithm-errors", type=int, default=0, metavar="N",
                         help="how many of the wrong_move incidents were, after video review, "
                              "actually algorithm misrecognitions rather than tester mistakes "
                              "(default: 0)")
    args = parser.parse_args()

    incidents = collect_incidents()
    n_participants = len(sorted(glob.glob(os.path.join(LOG_DIR, "user_*"))))
    n_symbols = n_participants * 16

    by_kind = {"wrong_move": 0, "lost_reading": 0, "released": 0}
    for inc in incidents:
        by_kind[inc["kind"]] += 1

    wrong_total = by_kind["wrong_move"]
    algo_errors = max(0, min(args.algorithm_errors, wrong_total))
    participant_errors = wrong_total - algo_errors

    print(f"Sessions analysed: {n_participants} participants x 16 symbols = {n_symbols} symbols\n")
    print(f"- Wrong move, attributed to the participant: {participant_errors}")
    print(f"- Wrong move, attributed to the algorithm (misrecognition): {algo_errors}")
    print(f"- Lost or ambiguous reading: {by_kind['lost_reading']}")
    print(f"- Cube released: {by_kind['released']}")
    print(f"- Total: {n_symbols}")

    if args.list:
        print("\nWrong-move incidents (for video review):")
        for inc in incidents:
            if inc["kind"] != "wrong_move":
                continue
            clip = find_clip(inc["user_id"], "wrong_move")
            clip_part = f"  clip: {clip}" if clip else "  clip: (none found)"
            print(f"  {inc['user_id']}  step {inc['step']}  "
                  f"expected {inc['expected']}, detected {inc['detected']}  "
                  f"at {inc['recorded_at']}{clip_part}")


if __name__ == "__main__":
    main()
