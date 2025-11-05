import requests, time, csv, json
from pathlib import Path

API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "TemplateDownloader/1.0 (research; contact: your-email@example.com)"}

TEMPLATE_NAME = "AI-generated inline"  # exact template name without the 'Template:' prefix
NAMESPACE = 0                   # 0 = articles only
SAVE_WIKITEXT = False           # set True if you need full wikitext (slower & heavier)

def list_pages_with_template(template_name, namespace=0, limit=None):
    params = {
        "action": "query",
        "format": "json",
        "list": "embeddedin",
        "eititle": f"Template:{template_name}",
        "einamespace": namespace if namespace is not None else "",
        "eilimit": "max",
    }
    pages = []
    session = requests.Session()
    while True:
        r = session.get(API, params=params, headers=HEADERS, timeout=60)
        r.raise_for_status()
        data = r.json()
        pages.extend(data.get("query", {}).get("embeddedin", []))
        if limit and len(pages) >= limit:
            pages = pages[:limit]
            break
        if "continue" in data:
            params.update(data["continue"])
            time.sleep(0.1)
        else:
            break
    return pages

def fetch_wikitext_for_pageids(pageids):
    out = {}
    session = requests.Session()
    for i in range(0, len(pageids), 50):
        chunk = pageids[i:i+50]
        params = {
            "action": "query",
            "format": "json",
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "formatversion": "2",
            "pageids": "|".join(str(pid) for pid in chunk),
        }
        r = session.get(API, params=params, headers=HEADERS, timeout=60)
        r.raise_for_status()
        data = r.json()
        for page in data.get("query", {}).get("pages", []):
            pid = page.get("pageid")
            title = page.get("title")
            wikitext = None
            revs = page.get("revisions")
            if revs:
                wikitext = revs[0].get("slots", {}).get("main", {}).get("content")
            out[pid] = {"title": title, "wikitext": wikitext}
        time.sleep(0.1)
    return out

def main():
    out_dir = Path("ai_generated_template")
    out_dir.mkdir(exist_ok=True)

    pages = list_pages_with_template(TEMPLATE_NAME, namespace=NAMESPACE)
    print(f"Found {len(pages)} English Wikipedia articles using Template:{TEMPLATE_NAME} in namespace {NAMESPACE}.")

    # Save a simple CSV of titles + pageids
    csv_path = out_dir / "pages.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pageid", "title", "ns"])
        for p in pages:
            w.writerow([p["pageid"], p["title"], p["ns"]])

    # Optionally save JSONL with wikitext
    if SAVE_WIKITEXT and pages:
        meta = fetch_wikitext_for_pageids([p["pageid"] for p in pages])
        jsonl_path = out_dir / "pages.jsonl"
        with jsonl_path.open("w", encoding="utf-8") as f:
            for p in pages:
                pid = p["pageid"]
                rec = {
                    "pageid": pid,
                    "title": p["title"],
                    "ns": p["ns"],
                    "wikitext": meta.get(pid, {}).get("wikitext"),
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Saved: {csv_path.resolve()}")
    if SAVE_WIKITEXT:
        print(f"Saved: {jsonl_path.resolve()}")

if __name__ == "__main__":
    main()
