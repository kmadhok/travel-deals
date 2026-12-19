# Travel deals skills

Two skills for an AI assistant (Claude or Codex) that hunt for the best hotel and flight prices. They compare trivago, LockTrip, Kiwi, Google Flights, KAYAK, Expedia, Booking.com and the hotel or airline's own site, then check the real total, fees, bags and cancellation rules. They never sign in, enter your details or book anything.

Ask things like:

- "Find me a hotel in Nashville, March 6 to 8"
- "Find flights from Dallas to Denver, April 10 to 14"

## Install

**Claude Code or Codex (easiest):** paste this into it:

> Install the hotel-deals and flight-deals skills from https://github.com/kmadhok/travel-deals

**By hand:** download the skills once:

```sh
git clone https://github.com/kmadhok/travel-deals ~/travel-deals
```

Then for Claude Code:

```sh
mkdir -p ~/.claude/skills && ln -s ~/travel-deals/skills/* ~/.claude/skills/
```

Or for Codex:

```sh
mkdir -p ~/.codex/skills && ln -s ~/travel-deals/skills/* ~/.codex/skills/
```

Start a new session afterwards. To update later, run `git -C ~/travel-deals pull`.

**Claude app or claude.ai:** download [hotel-deals.zip](https://github.com/kmadhok/travel-deals/releases/latest/download/hotel-deals.zip) and [flight-deals.zip](https://github.com/kmadhok/travel-deals/releases/latest/download/flight-deals.zip), then add each under Settings → Capabilities → Skills. In the app the helper scripts may not reach the internet, so the assistant falls back to searching the sites itself.

## Needs

Python 3.9 or newer and curl (already on Macs and most Linux machines). No accounts or API keys.
