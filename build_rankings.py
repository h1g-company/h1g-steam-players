"""Build Steam player-count rankings from already collected JSON (no API calls)."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = Path("data")
OUTPUT = Path("rankings/latest.json")
PERIODS = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
MAX_AGE = timedelta(hours=8)
MAX_REFERENCE_GAP = timedelta(hours=6)


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def nearest_reference(history, target):
    matches = [(abs(t - target), players) for t, players in history if abs(t - target) <= MAX_REFERENCE_GAP]
    return min(matches, key=lambda item: item[0])[1] if matches else None


def main():
    games = json.loads(Path("games.json").read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    current = []
    changes = {period: [] for period in PERIODS}
    seen = set()
    for game in games:
        appid = int(game["appid"])
        if appid in seen:
            continue
        seen.add(appid)
        path = DATA / f"{appid}.json"
        if not path.exists():
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
            history = sorted((parse_time(r["timestamp"]), int(r["players"])) for r in rows)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            continue
        if not history:
            continue
        observed_at, players = history[-1]
        if now - observed_at > MAX_AGE or observed_at > now + timedelta(minutes=5):
            continue
        base = {"appid": appid, "wiki": game["wiki"], "players": players,
                "observed_at": observed_at.isoformat(timespec="seconds")}
        current.append(base)
        for label, duration in PERIODS.items():
            before = nearest_reference(history, observed_at - duration)
            if before is None:
                continue
            delta = players - before
            changes[label].append({**base, "previous_players": before, "change": delta,
                                   "change_percent": round(delta * 100 / before, 2) if before > 0 else None})

    current.sort(key=lambda r: (-r["players"], r["appid"]))
    rankings = {"current": current[:100]}
    for label, rows in changes.items():
        rows.sort(key=lambda r: (-r["change"], r["appid"]))
        rankings[label] = rows[:100]
    result = {"generated_at": now.isoformat(timespec="seconds"),
              "source": "H1G Steam concurrent-player snapshots",
              "scope": "Registered games with a snapshot no older than 8 hours",
              "reference_tolerance_hours": 6,
              "eligible_current": len(current),
              "eligible_changes": {k: len(v) for k, v in changes.items()},
              "rankings": rankings}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Rankings generated: {len(current)} current, " +
          ", ".join(f"{k}={len(v)}" for k, v in changes.items()))


if __name__ == "__main__":
    main()
