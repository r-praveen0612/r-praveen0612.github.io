# How to update my website (without Claude)
Version 2.0 · 21 Dec 2026 · site https://r-praveen0612.github.io · repository `r-praveen0612/r-praveen0612.github.io`

v1.1 → v2.0: rewritten for the finished site. The site is plain HTML made from one file, `content/site.toml`, by `tools/build_site.py`; one command, `tools/update.ps1`, checks, rebuilds and uploads. Section numbers 2.1–2.11 keep their old meaning; new: 2.12 videos, 2.13 small text fixes.

**This guide is public** (it is in the public repository). Keep private plans out of it, and out of `site.toml`.

You need: the laptop (Windows, Git for Windows, Python 3.11 or newer), a text editor (Notepad is enough; VS Code is nicer), and your GitHub sign-in (Git Credential Manager remembers it).

---

## 0. The basics (read once)

### 0.1 How the site works
- **Every word and picture on the site comes from one file: `content/site.toml`.** You change that file, nothing else.
- `tools/build_site.py` reads `site.toml`, checks it, and writes the HTML pages (`index.html`, `projects/…`, `about/…` and so on). If it finds a mistake, it prints `ERROR` lines and writes nothing.
- The finished pages are stored in the repository. GitHub Pages shows them exactly as they are; GitHub does **not** build anything.
- So: **editing `site.toml` on github.com does not change the site.** Always change it on the laptop and run `tools\update.ps1`. (If you did edit on github.com, run `update.ps1 -Apply` on the laptop afterwards: it downloads your edit, builds the pages and uploads them.)
- Never edit the generated pages (`index.html`, `projects\…\index.html` …), `assets\css`, `assets\js`, `templates\` or `assets\vendor\` by hand. The next build overwrites hand edits.

### 0.2 The update command
`tools\update.ps1` does everything in order:
1. checks that the folder is on the branch `main` (it refuses any other branch);
2. downloads the newest copy from GitHub (`git pull`);
3. checks `site.toml` and rebuilds the pages;
4. lists the changed files and warns about files that are too big;
5. only with `-Apply`: saves a commit and uploads the branch `main` to GitHub (it also uploads commits that were saved earlier but not uploaded yet; the preview lists them as "saved commit(s) are not on GitHub yet").

### 0.3 Every change, step by step (about 5 minutes)
Run each line separately in PowerShell.

1. Open the site folder:

   [LAPTOP - BATTERY OK]
   ```powershell
   cd C:\GitHub\r-praveen0612.github.io
   ```
2. Get the newest copy first (always):

   [LAPTOP - BATTERY OK]
   ```powershell
   git pull origin main
   ```
3. Open the content file, make the change (copy the pattern from section 2 of this guide), save:

   [LAPTOP - BATTERY OK]
   ```powershell
   notepad content\site.toml
   ```
   (or `code content\site.toml` if VS Code is installed; in Notepad use Ctrl+F to find a block.)
4. Check and rebuild (nothing is uploaded):

   [LAPTOP - BATTERY OK]
   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\update.ps1
   ```
   - `ERROR` lines: fix exactly what they say, save, run again. Nothing was written.
   - `WARNING` lines: the site still builds, but read them (for example a missing photo credit).
   - "PREVIEW ONLY": it worked. The list shows which pages changed.
   - `-ExecutionPolicy Bypass` only lets this one run start; it changes no Windows setting.
5. Look at the result on the laptop (optional but wise):

   [LAPTOP - BATTERY OK]
   ```powershell
   py -m http.server 8000 --bind 127.0.0.1
   ```
   Open http://localhost:8000 in the browser. When done, press **Ctrl+C** in PowerShell.
6. Upload:

   [LAPTOP - BATTERY OK]
   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\update.ps1 -Apply -Message "Publications: add the new paper"
   ```
   Write a short, true description in the quotes.
7. After 1–2 minutes open https://r-praveen0612.github.io and press **Ctrl+F5**. Check the page on the laptop **and** on your phone. If it has not changed after 10 minutes: github.com → the repository → **Actions** → the newest "pages build and deployment" run must show a green tick.

### 0.4 TOML rules (how `site.toml` is written)
| Rule | Right | Wrong |
|---|---|---|
| Text goes in **double quotes** | `title = "Lost Foam Casting"` | `title = Lost Foam Casting` |
| A `"` inside a text is written `\"` | `title = "Seminar \"AI for Manufacturing\""` | `title = "Seminar "AI for Manufacturing""` |
| Empty text `""` = **not shown** on the site | `next = ""` | deleting the whole line (the builder then stops with ERROR, or that part silently disappears) |
| A list: `[ "first", "second", ]`, one item per line is fine; end each item with a comma | `languages = ["English", "Kannada"]` | `languages = "English, Kannada"` |
| `true` / `false` without quotes | `show = false` | `show = "false"` |
| `[[projects]]` starts one block; a block ends where the next `[[...]]` starts | copy a whole block to add one | — |
| A picture or video table `{ ... }` stays on **one line** | `image = { file = "...", alt = "...", credit = "..." }` | breaking it over two lines |
| Lines starting with `#` are notes; the site ignores them | `# my note` | — |
| Indentation (spaces at the start) does not matter, but keep it neat | — | — |

**Empty means hidden, but not secret.** The repository is public: anything in `site.toml`, even with `""` nearby or in a `#` note, can be read by anyone. Never put anything secret or not yet public in it.

**Ids** (`id = "lded-preheat"`): small letters, digits and `-` only. They become web addresses and link items together, so **never change an id** once the site is live. Other blocks point to ids, for example `projects = ["tem-prep"]` or `events = ["open-day-2026"]`; the builder stops with ERROR if an id does not exist.

---

## 1. Which part of `site.toml` holds what

| On the site | Where in `content/site.toml` | Section of this guide |
|---|---|---|
| Name, headline, Now line, Next line, About text, interests, mentors, languages, "Behind the work" | `[profile]` | 2.1, 2.3 |
| E-mail | `[profile]` `email` | 2.2 |
| CV button and PDF | `[profile]` `cv_file` + the file `assets/cv/Praveen_Radhakrishna_CV.pdf` | 2.4 |
| Home page: main project, selected work, "Looking ahead", "Let's talk" text | `[home]` | 2.6, 2.1 |
| "What I work on" tiles (home) and the groups on the Research page | `[[areas]]` | 2.6 |
| Research: projects and their pages | `[[projects]]` (+ `[[projects.details]]`, `[[projects.steps]]`) | 2.6 |
| Experience (jobs, internships) | `[[experience]]` | 2.7 |
| Education | `[[education]]` | 2.7 |
| Publications | `[publications_page]` + `[[publications]]` | 2.5 |
| Awards, grants, memberships | `[[awards]]` | 2.8 |
| Events | `[[events]]` | 2.8 |
| Skills and tools | `[[skills]]` | 2.9 |
| Photos (one per spot, or a stack of up to 4 on awards and events) | `photo`, `image`, `images` lines + files in `assets/photos/` | 2.10 |
| GitHub, LinkedIn, ORCID, Google Scholar, ResearchGate | `[links]` | 2.11 |
| Videos on project pages | `videos` line in a project + files in `assets/videos/` | 2.12 |
| Links on names of people and institutions | `[[official_links]]` | 2.13 |
| "From powder to part" strip (Research page) | `[[strip]]` | 2.13 |
| Fixed words (menu, headings, buttons) | `[labels]` | 2.13 |
| Tab title, Google description, "Last updated" date | `[site]` | 2.13 |

---

## 2. Step by step for each change
Each pattern below shows the lines to change. Then do steps 4–7 of section 0.3.

### 2.1 Change the headline, the Now line or the About text
In `[profile]`:
```toml
headline = "Materials engineer studying how processing shapes microstructure and properties in metals."
now = "Research intern at IISc Bengaluru (...). Preparing my first-author journal paper on laser DED of maraging steel."
about = [
  "First paragraph ...",
  "Second paragraph ...",
  "Third paragraph ...",
]
interests = [
  "Process–structure–property relationships in metals",
  "Metal additive manufacturing",
]
mentors = "I learn from Prof. ... and I remain grateful to ..."
languages = ["English", "Kannada", "Hindi"]
behind_work = [
  "Sport: ...",
]
```
- Each `about` line is one paragraph. To add a paragraph, add a new line `"...",` inside the `[ ]`.
- The Now line is shown at the top of the home page: keep it to what is true today.
- In `[home]`: `looking_ahead` (the "Looking ahead" line under the tiles) and `contact_text` (the "Let's talk" text).
- Names of institutions written exactly as in `[[official_links]]` become links by themselves (2.13).

### 2.2 Change my e-mail on the site
In `[profile]`:
```toml
email = "r.praveen0612@gmail.com"
```
Replace only the address between the quotes. The site shows it as text with a "Copy e-mail" button, not as a clickable mail link (that keeps most spam programs away). `email = ""` removes it from the site. Never use an invented or someone else's address as a placeholder.

### 2.3 The "Next" line (a new degree or position)
Add or change it only when it is confirmed (official letter), never before. In `[profile]`:
```toml
next = "Master of Materials Engineering, KU Leuven, from Sep 2027."
```
`next = ""` hides the line. The same step also has an entry in `[[education]]` (or `[[experience]]` for a job):
```toml
[[education]]
id = "ku-leuven"
degree = "Master of Materials Engineering (incoming)"
place = "KU Leuven, Belgium"
start = "Sep 2027"
end = ""                 # only a start: shown as "From Sep 2027"
```
**When you actually start:** remove "(incoming)" from `degree`, move the old Now text into the right `[[experience]]` entries (with their `end` dates, 2.7), write a new `now`, set `next = ""` (or the next confirmed step), and change `location` in `[profile]` when you move.

### 2.4 Replace my CV (PDF)
1. Make the public CV: no phone number, no home address, no other people's phone numbers or e-mails, no certificate or ID numbers. Export it from Word as PDF.
2. Name it exactly `Praveen_Radhakrishna_CV.pdf`.
3. Copy it into the site folder's `assets\cv\` and let it replace the old file (File Explorer asks "Replace the file": yes).
4. Run steps 4–7 of section 0.3 (`-Message "CV: new version"`). The button stays the same; only the file changes.

The line in `[profile]` that makes the button (already set):
```toml
cv_file = "/assets/cv/Praveen_Radhakrishna_CV.pdf"
```
`cv_file = ""` removes the CV button and the "CV" menu pill. Every PDF you upload stays in the repository's history, so upload only versions you are happy to have public.

### 2.5 Publications: add one, or move one from "in preparation" to published
`[[publications]]` blocks, **newest first within each status**:
```toml
[[publications]]
id = "lded-paper"                 # never change an id; projects point to it
status = "published"              # published | under review | in preparation
type = "Journal article"          # Journal article | Book chapter | Conference paper
authors = "R. Praveen, ..."       # exactly as published
title = "The exact title"
description = ""                  # only used when there is no title yet
venue = "Journal name"
editors = ""                      # for book chapters, e.g. "N. V. R. Naidu et al."
details = "vol. X, pp. Y–Z"       # "" if not known
year = "2027"
doi = "10.xxxx/xxxxx"             # only the DOI itself, without https://doi.org/ ; "" if none
link = ""                         # another web link if there is no DOI
summary = ""                      # one sentence, optional
```
- Your own name stays **R. Praveen** in author lists (set in `[publications_page] my_name`); the site makes it bold by itself.
- **When the paper is accepted or published:** change `status`, fill in `title`, `authors`, `venue`, `details`, `year`, `doi`, and set `description = ""`. Add the DOI only after the publisher has issued it, and check it: open `https://doi.org/` + the DOI; it must lead to the right paper.
- To link a publication to a project, the project lists its id: `publications = ["lded-paper"]` (2.6).
- The "Copy citation" button and the year/status filters (shown from 6 publications) work by themselves.

### 2.6 Projects: change a status, add one, hide one
**Change a status** (in that project's `[[projects]]` block):
```toml
status = "completed"              # ongoing | completed | planned | "" (no badge)
status_text = "Completed."        # the exact sentence under the badge; "" = none
dates = "2026 – 2027"             # "" = no dates shown
```
**After a paper is published** (and your supervisor agrees): put the paper's details into its `[[publications]]` block (2.5), add a sentence of results to `summary` (every number from the published paper only), set `not_shown = ""` if nothing is held back any more, and `link` to the paper or repository.

**A repository becomes public:** `link = "https://github.com/r-praveen0612/<repository name>"`.

**Add a new project:** copy a whole short block (for example the one with `id = "package-warpage"`, from its `[[projects]]` line down to the line before the next `[[projects]]`), paste it where it should appear (order in the file = order on the site), and change every line:
```toml
[[projects]]
id = "new-project-id"             # small letters, digits, - ; becomes /projects/new-project-id/
show = true                       # false = no card and no page
kind = "AI/ML · simulation"       # small label above the title
title = "Full title"
short_title = "Short name for cards and links"
status = "ongoing"
status_text = "In progress; no results yet."
dates = ""
summary = "One or two sentences."
problem = ""                      # "" = section hidden
role = "What I did."
methods = [
  "Method one",
]
learned = []                      # [] = section hidden
people = []                       # e.g. ["Name — role, place"], only with their consent
not_shown = ""                    # what is held back and why; "" = nothing
link = ""
image = ""                        # a photo (2.10) or ""
schematic = ""                    # a built-in drawing: lded-head | bead | story | ttt | workflow | warpage | tem-prep | "" (none)
schematic_caption = ""
experience = []                   # ids of related experience, e.g. ["ltrs"]
events = []
publications = []
projects = []                     # ids of related projects

  [[projects.details]]            # optional extra "label: text" lines; delete if not needed
  label = "Data"
  text = "Simulated only."
```
Then decide where it appears: add its id to one tile's `projects = [...]` in `[[areas]]` (that puts it in a group on the Research page and as a link in the home tile), and if it should be on the home page, to `[home] selected` (the two cards) or `[home] more` (the small cards). `[home] featured_project` is the one large card.

**Hide a project:** `show = false` (the block stays in the file). Remove its id from the `[home]` lists and `[[areas]]` tiles (the builder warns where it is still listed). Then move its old page folder `projects\<id>\` into `_to_delete\` (the builder warns "move that folder out of the site by hand"); otherwise the old page stays reachable.

**Remove a project for good:** delete the whole block and every place its id is listed (the builder tells you with ERROR lines where it is still used), and move its page folder `projects\<id>\` into `_to_delete\`. Remember: the old page stays in the repository's history.

### 2.7 Experience and education: add a position, set an end date
`[[experience]]`, current positions first:
```toml
[[experience]]
id = "mncf-qurp"
short = "Q-Sadhana intern, MNCF, CeNSE, IISc"   # used on the home timeline
role = "Q-Sadhana intern"
place = "Micro and Nano Characterization Facility (MNCF), ..."
supervisor = "Dr Suresha S J"     # "" = not shown
programme = "..."                 # "" if none
start = "Dec 2026"
end = ""                          # "" shows "present"; e.g. "Jun 2027" when it ends
text = [
  "One line per point; only what may be public.",
]
projects = ["tem-prep"]
events = []
image = ""                        # a photo (2.10); with "" a drawing is shown if schematic is set
```
- **When a position ends:** set `end = "Jun 2027"` (same date style: three-letter month + year).
- Education blocks (`[[education]]`) work the same way, with `degree`, `place`, `start`, `end`, `details`, `coursework`, `guide`.
- Date style everywhere: "Dec 2026", "7 Mar 2026", "2026".

### 2.8 Awards, grants, memberships and events
`[[awards]]`:
```toml
[[awards]]
kind = "award"                    # award | grant | membership
title = "Best Experiment Award"   # exactly as on the certificate
by = "IISc Open Day, Indian Institute of Science"
date = "7 Mar 2026"
note = ""                         # one short line, optional
events = []                       # ids of related events
image = ""                        # a photo or a stack of photos (2.10)
```
`[[events]]`, newest first:
```toml
[[events]]
id = "new-event-id"
show = true                       # false = kept in the file, not on the site
date = "Jan 2027"
title = "Name of the event"
where = "IISc"
part = "Attended"                 # e.g. Attended | Presented | Volunteer | Participant
image = ""
```
Never add certificate numbers, membership numbers, money amounts.

### 2.9 Skills: change a level or add a tool
`[[skills]]`:
```toml
[[skills]]
group = "Programming (learning)"
level = "learning"                # hands-on | in training | data analysis | intermediate | learning
items = [
  "Python",
  "Git/GitHub",
]
```
Move a tool to another group when your level changes. Only claim a level you can show in an interview.

### 2.10 Add a photo (one photo, a replacement, or a stack)
**Before you add any photo, check:**
- your own photo (or you have the photographer's permission, and name them in `credit`);
- no unpublished data on screens, samples, posters or notebooks; no confidential samples or client material;
- no logos used as decoration; no phone, ID or certificate numbers visible;
- everyone in the photo agrees to be on the site;
- the original, not a WhatsApp copy, no filters or text added.

**Make it web-sized:** long side **1600 px**, file **under about 500 KB**, `.jpg`. Free on Windows: right-click the photo → **Open with → Photos** → **…** (See more) → **Resize image** → a custom size with the long side 1600 → **Save** (as a copy). Landscape works best for events (shown 4:3); portrait for the profile photo.

**Name it simply:** small letters, digits and `-` only, for example `open-day-2026.jpg`. Copy it into the site folder's `assets\photos\`.

**One photo in a spot.** Every picture spot is one line: `photo = ...` in `[profile]` (home and About), or `image = ...` in a project, experience, education, award or event block. It takes one of:
```toml
image = ""                                                  # nothing shown
image = "placeholder"                                       # "Picture to come" box (hidden while [site] show_placeholders = false)
image = { file = "/assets/photos/open-day-2026.jpg", alt = "What the photo shows, for blind readers", credit = "Photo: Praveen Radhakrishna" }
```
- `alt`: one sentence that says what is in the picture (not "photo of", not a caption).
- `credit`: who took it, for example `"Photo: Praveen Radhakrishna"` or `"Photo: <name>, used with permission"`.
- The whole `{ ... }` stays on **one line**.
- The size (width and height) is read from the file; nothing else to set.

**Replace a temporary picture.** Some spots show a free "Representative image" from Wikimedia Commons; its line has `temporary = true, title = ..., author = ..., licence = ..., source = ...`. Replace the **whole** `{ ... }` with your own photo's line (as above). Then move the old file from `assets\photos\temp\` into the folder `_to_delete\` in the site folder (that folder is never uploaded; the upload then removes the old file from the site). `CREDITS.md` updates itself.

**Several photos of one award or event (a stack, at most 4).** Main photo in `image`, the others in `images` under it. Each `{ ... }` on one line; the `[ ... ]` may span lines, each line ending with a comma:
```toml
image = { file = "/assets/photos/open-day-2026-1.jpg", alt = "...", credit = "Photo: Praveen Radhakrishna" }
images = [
  { file = "/assets/photos/open-day-2026-2.jpg", alt = "...", credit = "Photo: Praveen Radhakrishna" },
  { file = "/assets/photos/open-day-2026-3.jpg", alt = "...", credit = "Photo: Praveen Radhakrishna" },
]
```
The page shows a small stack with "3 photos"; a click opens them one after another. Only your own photos go into `images` (no temporary pictures). Stacks work on awards and events.

The update command warns when a new photo is over 1 MB: resize it before uploading. Every uploaded photo stays in the repository's history, so upload final versions only.

### 2.11 Change links, or add Google Scholar
`[links]`, full web addresses; `""` = not shown:
```toml
[links]
github = "https://github.com/r-praveen0612"
linkedin = "https://www.linkedin.com/in/r-praveen0612"
orcid = "https://orcid.org/0009-0006-9947-1401"
scholar = ""                      # paste your full Google Scholar profile address here
researchgate = ""
```
Open each address once in the browser before you save it.

### 2.12 Add a video to a project page
1. Export from Clipchamp: **720p**, MP4. Keep each video **under 50 MB** (about 5 minutes at most); the builder refuses files over 100 MB.
2. Same checks as photos (2.10): nothing unpublished shown or said.
3. Name it simply, for example `p1-explained.mp4`, and copy it into the site folder's `assets\videos\`. Optional: a still picture of the same shape as poster (`p1-explained.jpg`) and subtitles (`p1-explained.vtt`, a WebVTT file; Clipchamp can make captions) in the same folder.
4. In that project's `[[projects]]` block, add (each `{ ... }` on one line):
```toml
videos = [
  { file = "/assets/videos/p1-explained.mp4", title = "The project in 5 minutes", poster = "/assets/videos/p1-explained.jpg", captions = "/assets/videos/p1-explained.vtt", summary = "What the video shows, in one sentence.", credit = "Video: Praveen Radhakrishna" },
]
```
`file` and `title` are needed; the rest is optional. Length, size and shape are read from the file. Nothing is downloaded by visitors until they press play. Every video stays in the repository's history: upload final versions only.

### 2.13 Small text fixes, links on names, fixed words, the date
- **Any text:** find it in `site.toml` (Ctrl+F in Notepad), change it, then steps 4–7 of 0.3.
- **A name should link to its official website:** add an `[[official_links]]` block. `name` is written exactly as in the texts (a part is enough); only the institution's or person's own website; open the address first:
```toml
[[official_links]]
name = "KU Leuven"
url = "https://www.kuleuven.be/english/kuleuven/"
```
- **Menu words, headings, buttons:** `[labels]`. Change the text after `=`, never the name before it.
- **"Last updated" in the footer:** `[site] updated = "Dec 2026"`. Change it when you make a real content change.
- **Tab title and Google description:** `[site] home_title` and `description`.

---

## 3. Checklist before every upload (one minute)
- [ ] True and checkable? No invented number, date, title or quote.
- [ ] Status words right: ongoing / completed / planned; published / under review / in preparation.
- [ ] Nothing unpublished: no values, figures, code or simulation inputs of unpublished work; facility work only as the facility allows; no confidential samples or client names.
- [ ] No phone number, ID, certificate or membership number, money amount or home address.
- [ ] Names: site = Praveen Radhakrishna; publications = R. Praveen; people named only with their consent.
- [ ] Photos and videos: own, checked (2.10), resized, `alt` and `credit` filled in.
- [ ] `update.ps1` preview shows no ERROR; the page looked right on http://localhost:8000.
- [ ] After upload: page checked on the laptop **and** on the phone.

---

## 4. If something goes wrong
| Problem | What to do |
|---|---|
| `ERROR ... contains the private word ...` | A word or date from your private list (kept on the laptop, outside the repository) is in the text: it is not public yet. Take it out, or wait until it is public and then remove it from the list |
| `ERROR` lines when building | Read the line: it names the block and the field. Usually a missing `"`, a missing comma in a list, a `{ ... }` broken over two lines, or an id that does not exist. Fix, save, run `update.ps1` again. Nothing was written or uploaded |
| "STOP: this folder is on the branch ..." | Run `git switch main`, then `update.ps1` again. Only `main` is ever uploaded; the branch `local-history` stays on the laptop for good |
| "STOP: 'git pull' failed" | No internet, or the same file was changed on github.com and on the laptop. Run `git status`. If only `content/site.toml` is listed as changed by you: copy your edited text somewhere safe, run `git checkout -- content/site.toml`, then `git pull origin main`, then make your change again |
| "STOP: upload failed" | Check the internet, then run `git push origin main`. Never `git push --all` |
| A sign-in window opens | Git Credential Manager asks for your GitHub sign-in: sign in there. Never type your password anywhere else |
| The live site did not change | Wait up to 10 minutes, then Ctrl+F5. On github.com → **Actions**: the newest "pages build and deployment" run must have a green tick (a red cross: open it and read the message; try `update.ps1 -Apply` again) |
| A section disappeared | A `show = false`, an empty `""`, or an id removed from a list. Compare with the pattern in section 2 |
| I want the last upload undone | Run `git revert --no-edit HEAD` (it makes a new commit that undoes the last one), then `git push origin main`. The site goes back in 1–2 minutes |
| I want an old text back | github.com → the repository → `content/site.toml` → **History** → open an older version → copy the old text → paste it into the laptop's file → steps 4–7 of 0.3 |
| A photo or file should not be public | Remove it from `site.toml`, move the file to `_to_delete\`, upload. It disappears from the site, but stays in the repository's history; for something truly sensitive, ask for help to remove it from the history too |

## 5. Asking a free AI tool for help (optional)
Paste this first, then your question and only the block of `site.toml` you are changing:
> "My website is plain HTML generated from a TOML file (content/site.toml) by a Python script. Fix only the TOML block I paste: keep every key name, keep each { ... } table on one line, use double quotes, and do not add any facts or wording of your own. Show the corrected block only."

Then paste the corrected block into `site.toml` yourself and run `update.ps1` (it checks everything before anything is uploaded).
