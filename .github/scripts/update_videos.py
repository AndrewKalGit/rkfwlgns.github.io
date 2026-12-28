"""Refresh videos.json from the Kal Technology YouTube feeds.

YouTube's feeds can't be read from a visitor's browser, so a scheduled workflow
runs this and the site reads the saved list. Usage: update_videos.py videos.json
"""
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

CHANNEL = "C27iWWcvV3YH_7aDHksTEw"
FEEDS = [
    # Everything recent, Shorts included.
    f"https://www.youtube.com/feeds/videos.xml?channel_id=UC{CHANNEL}",
    # Full-length videos only, so a run of Shorts doesn't push them out.
    f"https://www.youtube.com/feeds/videos.xml?playlist_id=UULF{CHANNEL}",
]
MAX_LONG = 6
MAX_SHORTS = 12
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def fetch(url):
    """YouTube's feeds fail for short spells, so try a few times."""
    for attempt in range(4):
        if attempt:
            time.sleep(10 * attempt)
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                return response.read()
        except OSError as error:
            print(f"Attempt {attempt + 1} failed for {url}: {error}")
    return None


def parse(xml):
    videos = []
    for entry in ET.fromstring(xml).findall("a:entry", NS):
        video_id = entry.findtext("yt:videoId", "", NS)
        if not re.fullmatch(r"[\w-]{11}", video_id):
            continue
        link = entry.find("a:link[@rel='alternate']", NS)
        videos.append({
            "id": video_id,
            "title": entry.findtext("a:title", "", NS).strip(),
            "date": entry.findtext("a:published", "", NS)[:10],
            "short": link is not None and "/shorts/" in link.get("href", ""),
        })
    return videos


def pick(videos):
    unique = {}
    for video in videos:
        unique.setdefault(video["id"], video)
    newest = sorted(unique.values(), key=lambda v: v["date"], reverse=True)
    long_form = [v for v in newest if not v["short"]][:MAX_LONG]
    shorts = [v for v in newest if v["short"]][:MAX_SHORTS]
    return long_form + shorts


def main(path):
    found = []
    for url in FEEDS:
        xml = fetch(url)
        if xml is None:
            continue
        try:
            found += parse(xml)
        except ET.ParseError as error:
            print(f"Could not read {url}: {error}")
    if not found:
        print("::warning::YouTube returned no videos. Keeping the current list.")
        return
    with open(path, "w", encoding="utf-8") as out:
        json.dump({"videos": pick(found)}, out, ensure_ascii=False, indent=2)
        out.write("\n")
    print(f"Saved {len(pick(found))} videos.")


if __name__ == "__main__":
    main(sys.argv[1])
