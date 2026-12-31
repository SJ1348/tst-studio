"""Posts due reels to Instagram from GitHub, so no computer of ours has to be on. Reads queue.json; the key comes from the IG_TOKEN secret and is never printed.
Before posting it looks on Instagram for "Shri Artha Vidya #N", so a video can never go out twice. DRY=1 only shows what it would do."""
import datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

G, IG, TOK, DRY = os.environ["IG_GRAPH"], os.environ["IG_USER"], os.environ["IG_TOKEN"], os.environ.get("DRY") == "1"
AHEAD, LATE = dt.timedelta(minutes=35), dt.timedelta(hours=12)
now = lambda: dt.datetime.now(dt.timezone.utc)


def req(method, path, **p):
    body = urllib.parse.urlencode(p)
    r = urllib.request.Request(f"{G}/{path}" + (f"?{body}" if method == "GET" else ""), data=body.encode() if method == "POST" else None, method=method, headers={"Authorization": f"Bearer {TOK}"})
    try:
        with urllib.request.urlopen(r, timeout=120) as x: return json.loads(x.read())
    except urllib.error.HTTPError as e: raise RuntimeError(f"Instagram {e.code}: {e.read().decode()[:300].replace(TOK, '***')}")


def live():
    return {int(m[1]) for x in req("GET", f"{IG}/media", fields="caption", limit=50)["data"] if (m := re.search(r"Shri Artha Vidya\s*#(\d+)", x.get("caption") or "", re.I))}


def post(e, at):
    n = e["episode"]
    c = req("POST", f"{IG}/media", media_type="REELS", caption=e["caption"], share_to_feed="true", video_url=e["video_url"], cover_url=e["cover_url"])["id"]
    for _ in range(90):
        s = req("GET", c, fields="status_code,status")
        if s["status_code"] == "FINISHED": break
        if s["status_code"] in ("ERROR", "EXPIRED"): raise RuntimeError(f"processing failed: {s}")
        time.sleep(10)
    else: raise RuntimeError("processing timed out")
    time.sleep(max(0, (at - now()).total_seconds()))
    if n in live(): return print(f"#{n} is already live")
    req("POST", f"{IG}/media_publish", creation_id=c); print(f"#{n} posted {now():%H:%M} UTC")


bad = 0
done = live(); todo = []
for e in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "queue.json"))):
    at = dt.datetime.fromisoformat(e["at"])
    if e["episode"] not in done and -LATE <= at - now() <= AHEAD: todo.append((at, e))
print(f"live: {sorted(done)[-3:]}, due now: {[e['episode'] for _, e in sorted(todo, key=lambda x: x[0])]}")
for at, e in sorted(todo, key=lambda x: x[0]):
    if DRY: continue
    try:
        time.sleep(max(0, (at - now()).total_seconds() - 300)); post(e, at)
    except Exception as x: bad = 1; print(f"#{e['episode']} FAILED: {x}")
sys.exit(bad)
