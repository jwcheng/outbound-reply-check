# Outbound reply check

Running LinkedIn in HeyReach and email in Instantly? This finds people who **already replied on LinkedIn but are still in an email campaign**, so nobody who said "no thanks" on Monday gets your cold email on Tuesday.

It only reads. It never changes a lead or a campaign.

```
$ python reply_check.py --conversations sample/conversations.json --leads sample/leads.json

4 conversations, 3 with a reply, 4 leads in Instantly
- Ada Example (Northwind Demo) ada@northwind.example | matched by linkedin
- Ben Sample (Contoso Demo) ben@contoso.example | matched by name and company
- Dev Testcase (New Company) dev@newco.example | matched by name only  <- check by hand
```

## Why you might need it

HeyReach can remove a lead from Instantly when they reply. It's still worth checking when:

- a HeyReach campaign is paused or was edited partway through
- leads were added to Instantly some other way
- you're about to launch an email campaign on an older list

## Use it

You need Python 3.9 or newer. There's nothing to install.

1. **Save your HeyReach conversations as JSON.** Use the output of HeyReach's `get_conversations_v2` MCP tool, filtered to your campaigns. It returns up to 100 at a time, so save as many pages as you need. Overlapping pages are fine.
2. **Set your Instantly API key:** `export INSTANTLY_API_KEY=...`
3. **Run it:**

```bash
python reply_check.py --conversations page1.json page2.json --campaign YOUR_CAMPAIGN_ID --out replied.csv
```

Repeat `--campaign` to check several at once.

## How it matches

In this order: LinkedIn URL, email, name plus company, then name only. Name-only matches are flagged so you can check them by hand, since people share names and change jobs.

If a saved conversation is missing part of its history, you'll get a warning, because an older reply could be hidden.

It exits with `1` when it finds someone and `0` when the list is clean, so you can use it as a check before a launch.

## Good to know

- It doesn't call the HeyReach API directly yet. You bring the conversations file.
- That file holds real names and messages. Keep it out of git. The `.gitignore` here skips `.json` and `.csv` files outside `sample/`.
- Everything in `sample/` is made up.

Run the tests with `python -m unittest`.

## Credits

Built by [JW Cheng](https://www.linkedin.com/in/jwcheng) at [Machine Pixel](https://machinepixel.com). Not affiliated with HeyReach or Instantly. MIT licensed.
