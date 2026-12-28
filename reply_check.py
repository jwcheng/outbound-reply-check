#!/usr/bin/env python3
"""Find people who already replied on LinkedIn (HeyReach) but are still in an Instantly campaign.

Read-only: it reports, it never changes a campaign or a lead. Python 3.9+, no packages needed.
"""
import argparse
import csv
import json
import os
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import unquote

INSTANTLY = "https://api.instantly.ai/api/v2/leads/list"
THEM = "CORRESPONDENT"  # how HeyReach labels a message the lead sent


def slug(url):
    """https://www.linkedin.com/in/Jane-Doe/?x=1 -> jane-doe"""
    m = re.search(r"/in/([^/?#]+)", unquote(str(url or "")))
    return m.group(1).lower() if m else None


def norm(*parts):
    return "".join(re.sub(r"\W", "", str(p or "").lower()) for p in parts)


def load_conversations(paths):
    """Merge one or more saved HeyReach conversation pages, dropping duplicates."""
    convs = {}
    for path in paths:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        items = data.get("items") if isinstance(data, dict) else data
        if not isinstance(items, list):
            raise ValueError(f"{path}: expected a list of conversations, or an object with an 'items' list")
        for c in items:
            convs[c["id"]] = c
    return list(convs.values())


def has_reply(conv):
    return conv.get("lastMessageSender") == THEM or any(m.get("sender") == THEM for m in conv.get("messages") or [])


def cut_short(conv):
    """The saved history is shorter than the real one, so an old reply could be missing."""
    return len(conv.get("messages") or []) < (conv.get("totalMessages") or 0)


def fetch_leads(campaign_id, api_key):
    leads, after = [], None
    while True:
        body = {"campaign": campaign_id, "limit": 100}
        if after:
            body["starting_after"] = after
        req = urllib.request.Request(
            INSTANTLY,
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "outbound-reply-check"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.load(r)
        items = page.get("items") or []
        leads += items
        after = page.get("next_starting_after")
        if not items or not after:
            return leads


def lead_slug(lead):
    """Instantly keeps the LinkedIn URL in a custom field, so look through all of them."""
    for value in (lead.get("payload") or {}).values():
        if isinstance(value, str) and slug(value):
            return slug(value)
    return None


def match(conv, lead):
    """How sure are we that this lead is the person who replied?"""
    p = conv.get("correspondentProfile") or {}
    if slug(p.get("profileUrl")) and slug(p.get("profileUrl")) == lead_slug(lead):
        return "linkedin"
    emails = {str(p.get(k) or "").strip().lower() for k in ("emailAddress", "enrichedEmailAddress", "customEmailAddress")} - {""}
    if str(lead.get("email") or "").strip().lower() in emails:
        return "email"
    if norm(p.get("firstName"), p.get("lastName")) and norm(p.get("firstName"), p.get("lastName")) == norm(lead.get("first_name"), lead.get("last_name")):
        same_company = norm(p.get("companyName")) and norm(p.get("companyName")) == norm(lead.get("company_name"))
        return "name and company" if same_company else "name only"
    return None


def find_overlap(convs, leads):
    rows = []
    for conv in filter(has_reply, convs):
        p = conv.get("correspondentProfile") or {}
        for lead in leads:
            how = match(conv, lead)
            if how:
                rows.append({
                    "name": f"{p.get('firstName', '')} {p.get('lastName', '')}".strip(),
                    "email": lead.get("email", ""),
                    "company": lead.get("company_name", ""),
                    "campaign": lead.get("campaign", ""),
                    "matched_by": how,
                    "last_message": (conv.get("lastMessageAt") or "")[:10],
                    "linkedin": p.get("profileUrl", ""),
                })
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--conversations", nargs="+", required=True, metavar="FILE", help="saved HeyReach conversations (JSON)")
    ap.add_argument("--campaign", action="append", default=[], metavar="ID", help="Instantly campaign ID, repeat for more than one")
    ap.add_argument("--leads", metavar="FILE", help="read leads from a JSON file instead of Instantly")
    ap.add_argument("--out", metavar="FILE", help="also write the matches to a CSV")
    args = ap.parse_args(argv)
    if bool(args.leads) == bool(args.campaign):
        ap.error("give either --campaign or --leads")

    try:
        convs = load_conversations(args.conversations)
        if args.leads:
            with open(args.leads, encoding="utf-8") as f:
                leads = json.load(f)
        else:
            key = os.environ.get("INSTANTLY_API_KEY")
            if not key:
                sys.exit("Set INSTANTLY_API_KEY first.")
            leads = [lead for c in args.campaign for lead in fetch_leads(c, key)]
    except urllib.error.HTTPError as e:
        sys.exit(f"Instantly returned HTTP {e.code}. Check the API key and campaign ID.")
    except (OSError, ValueError) as e:
        sys.exit(f"Could not read the data: {e}")

    rows = find_overlap(convs, leads)
    print(f"{len(convs)} conversations, {sum(map(has_reply, convs))} with a reply, {len(leads)} leads in Instantly")
    short = sum(map(cut_short, convs))
    if short:
        print(f"Warning: {short} conversations have cut-off histories, so an older reply could be missed.")
    if not rows:
        print("Nobody who replied is still in these campaigns.")
    for r in rows:
        check = "  <- check by hand" if r["matched_by"] == "name only" else ""
        print(f"- {r['name']} ({r['company']}) {r['email']} | matched by {r['matched_by']}{check}")
    if args.out:
        fields = ["name", "email", "company", "campaign", "matched_by", "last_message", "linkedin"]
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fields)
            w.writeheader()
            w.writerows(rows)
        print(f"Saved to {args.out}")
    return 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main())
