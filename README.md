# EDMC Construction Tracker

An [EDMarketConnector](https://github.com/EDCD/EDMarketConnector) plugin for Elite Dangerous
colonisation. It adds one small row to the EDMC window: a **Construction Tracker** button and
a one-line summary (site, % complete, tonnes left). The button opens a pop-out window with one
tab per construction site. The window also pops out by itself when you dock at a construction
site (switchable in settings).

## What the window shows
Per site: required, delivered, remaining, in your hold, still to buy, and load count for your
cargo capacity. Open the Commodity Market at any station and goods the site needs that the
station sells are highlighted:

* green: needed and for sale here (with stock and price)
* blue: covered by your hold
* grey: done

The window follows EDMC's theme (default, dark, transparent).

## Install
1. Download the latest zip from [Releases](../../releases/latest).
2. Unzip it straight into `%LOCALAPPDATA%\EDMarketConnector\plugins\` ("Extract here").
   The zip already contains the `ConTracker` folder, so do **not** unzip into a new folder.
3. Check that `plugins\ConTracker\load.py` exists. If the path has an extra folder in the
   middle, EDMC reports "Broken Plugins": move `ConTracker` up one level.
4. Restart EDMC.

Settings are under *File > Settings > Plugins > Construction Tracker* (auto pop-out, cargo per load).

## Notes
* EDMC and Elite must run on the same PC (the plugin reads the journal folder EDMC uses).
* It only reads game data; it never writes to the journal folder.
* `elite_tracker.py` is the same engine as the stand-alone tracker.

## License
GPL-2.0-or-later, the same as EDMarketConnector. See `LICENSE`.
