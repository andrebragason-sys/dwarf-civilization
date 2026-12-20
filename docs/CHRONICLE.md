# Chronicle only: your fort, told as a story

You play Dwarf Fortress yourself; this watches your fort and tells its story, with a website: the diary of the
hold's leader, dispatches when news comes, grave tidings for sieges and beasts, pages written by the dwarves,
epitaphs, the season chapters and the year's chronicle, and pages for every dwarf (family, friends, posts, gods,
their life), the map, a turnable 3D view of the fort, friendships through the years, charts of the people and
the hold, the world around you, its artifacts and wars. Nothing in your game is changed, and the story only ever
tells what your dwarves know (a vampire stays hidden until they find out).

## What you need
- Windows, Dwarf Fortress (Steam) with DFHack installed.
- Python 3.11 or newer (python.org; tick "Add to PATH").
- To have the stories written: either the Claude app (a scheduled task writes them; best), or Ollama with a model
  on this computer (free, plainer), or both.
- To publish the site (optional): a free GitHub account and git on this computer.

## Start
1. Download or clone this repository.
2. Load your fort in Dwarf Fortress.
3. Run `Start Chronicle.cmd`. The first time it makes the Python environment and runs the setup wizard:
   where the game is, chronicle only or the full AI, who writes the stories, how many, and whether to publish.
4. Leave it running while you play. It picks up a new fort by itself. Run `setup_wizard.py` again any time,
   for example between forts, to change your answers.
5. If Claude writes the stories: make a scheduled task in the Claude app with the prompt in `STORYTELLER-TASK.md`.
   If the local model writes them, nothing more is needed.

The site is built in the `site` folder (open `site/Dwarf Civilization Blog.html`, or run `Open Blog.cmd`); with
publishing on, it goes to your GitHub Pages address too.

## How it works
`fortress_watch.py` looks at the game once a minute through DFHack, read only, and keeps the fort's record in
`forts/<fort>-progress/` (the dwarves, the story's moments, sieges, caravans, moods). It asks for stories in
`forts/<fort>-progress/story-queue/`; the writer writes them (`story_queue.py`); the site is rebuilt and the live-page
syncer (`fortress_live.py`) adds the maps, the 3D fort, the world and the charts. The parts that need the AI
playing (the council's plans and goals, the Moot's trials) are left off the site in chronicle-only mode.
