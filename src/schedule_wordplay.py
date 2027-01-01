import datetime as dt
import json
import os
import random
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

TZ_PACIFIC = ZoneInfo("America/Los_Angeles")
BUTTONDOWN_URL = "https://api.buttondown.email/v1/emails"
LOW_QUEUE_THRESHOLD = 7


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def extract_jokes(document):
    jokes = document if isinstance(document, list) else document.get("jokes") if isinstance(document, dict) else None
    if not isinstance(jokes, list):
        raise ValueError("Expected a joke list or an object containing a joke list")
    seen = set()
    for joke in jokes:
        if not isinstance(joke, dict) or not isinstance(joke.get("id"), str) or not joke["id"] or joke["id"] in seen:
            raise ValueError("Invalid or duplicate joke ID")
        if not isinstance(joke.get("text"), str) or not joke["text"].strip():
            raise ValueError("Missing joke text")
        if not isinstance(joke.get("approved"), bool):
            raise ValueError("Invalid approval flag")
        count = joke.get("send_count", 0)
        if type(count) is not int or count < 0:
            raise ValueError("Invalid send count")
        seen.add(joke["id"])
    return jokes


def next_7am_pacific(now_utc: dt.datetime) -> dt.datetime:
    now_pac = now_utc.astimezone(TZ_PACIFIC)
    target = now_pac.replace(hour=7, minute=0, second=0, microsecond=0)
    if target <= now_pac:
        target += dt.timedelta(days=1)
    return target


def pick_joke(jokes: list[dict], state: dict) -> tuple[dict | None, bool]:
    approved = [j for j in jokes if j.get("approved")]
    if not approved:
        return None, False

    cycle_sent = set(state.get("current_cycle_sent_ids", []))
    unsent = [j for j in approved if j["id"] not in cycle_sent]
    reshuffled = False

    if not unsent:
        state["cycle_number"] = state.get("cycle_number", 0) + 1
        state["current_cycle_sent_ids"] = []
        unsent = approved
        reshuffled = True

    new_unsent = [j for j in unsent if j.get("send_count", 0) == 0]
    pool = new_unsent if new_unsent else unsent
    pool.sort(key=lambda j: (j.get("last_sent_date") or "", random.random()))
    return pool[0], reshuffled


def schedule_buttondown(api_key: str, subject: str, body: str, publish_at: dt.datetime, dry_run: bool) -> str:
    if dry_run:
        return f"dry-run-{int(publish_at.timestamp())}"

    payload = json.dumps({
        "subject": subject,
        "body": body,
        "publish_date": publish_at.isoformat(),
        "status": "scheduled",
    }).encode("utf-8")

    # A POST may have succeeded even if its response was lost. Never retry blindly.
    req = urllib.request.Request(
        BUTTONDOWN_URL, data=payload, method="POST",
        headers={"Authorization": f"Token {api_key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            email_id = data.get("id")
            if not email_id:
                raise ValueError("Missing email ID")
            return str(email_id)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError("Buttondown creation not confirmed; reconcile remote schedule before retrying") from exc


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    jokes_path = repo_root / "data" / "jokes.json"
    state_path = repo_root / "data" / "rotation-state.json"

    now_utc = dt.datetime.now(dt.timezone.utc)
    target_pac = next_7am_pacific(now_utc)
    send_date_str = target_pac.date().isoformat()
    test_mode = os.environ.get("WORDPLAY_TEST_MODE", "").lower() in ("1", "true", "yes")
    api_key = os.environ.get("BUTTONDOWN_API_KEY", "").strip()

    jokes_doc = load_json(jokes_path, {"jokes": []})
    state = load_json(state_path, {
        "cycle_number": 1,
        "current_cycle_sent_ids": [],
        "scheduled_by_date": {},
        "last_low_queue_alert_count": None,
    })

    if not test_mode and send_date_str in state.get("scheduled_by_date", {}):
        print(f"Already scheduled for {send_date_str}; skipping.")
        return

    jokes = extract_jokes(jokes_doc)
    if not test_mode and not api_key:
        raise RuntimeError("BUTTONDOWN_API_KEY is required outside test mode")
    chosen, _ = pick_joke(jokes, state)
    if not chosen:
        state["status_alert"] = "EMPTY_QUEUE"
        if not test_mode:
            save_json(state_path, state)
        print("ALERT: No approved jokes available; skipped sending.")
        return

    subject = "WordPlay"
    body = f"{chosen['text']}\n\nSubscribe or forward: https://kchorst.github.io/wordplay/"
    email_id = schedule_buttondown(api_key, subject, body, target_pac, dry_run=test_mode)

    if test_mode:
        print(f"TEST MODE ({os.environ.get('ADMIN_EMAIL', 'owner')}): would send '{chosen['text']}' at {target_pac.isoformat()}")
        return

    chosen["send_count"] = chosen.get("send_count", 0) + 1
    chosen["last_sent_date"] = send_date_str
    state.setdefault("current_cycle_sent_ids", []).append(chosen["id"])
    state.setdefault("scheduled_by_date", {})[send_date_str] = {
        "joke_id": chosen["id"],
        "buttondown_id": email_id,
        "scheduled_for": target_pac.isoformat(),
    }
    state["status_alert"] = None

    remaining = len([j for j in jokes if j.get("approved") and j["id"] not in set(state["current_cycle_sent_ids"])])
    if remaining <= LOW_QUEUE_THRESHOLD and state.get("last_low_queue_alert_count") != remaining:
        state["last_low_queue_alert_count"] = remaining
        print(f"ALERT ({os.environ.get('ADMIN_EMAIL', 'admin')}): Only {remaining} fresh jokes left in cycle.")
    elif remaining > LOW_QUEUE_THRESHOLD:
        state["last_low_queue_alert_count"] = None

    save_json(jokes_path, jokes_doc)
    save_json(state_path, state)
    print(f"Scheduled joke {chosen['id']} for {send_date_str} 07:00 America/Los_Angeles (id={email_id}).")


if __name__ == "__main__":
    main()
