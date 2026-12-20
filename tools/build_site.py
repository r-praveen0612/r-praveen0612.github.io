"""
build_site.py - turns content/site.toml into the pages of the website.

WHAT IT DOES
  Reads   content/site.toml          every word on the site
          templates/*.html           page layouts with $placeholders
          assets/css/site.css, assets/js/site.js   only to give them version numbers
  Writes  index.html                 home: name, now line, "from powder to part", one card per section
          projects/index.html        all projects;  projects/<id>/index.html  one deep-dive page each
          experience/, education/, publications/, awards-events/, about/   (an index.html each)
          404.html, sitemap.xml, robots.txt, .nojekyll, CREDITS.md
          assets/img/schematics/*.svg   labelled drawings, marked "schematic, not data"
          assets/img/placeholder-*.svg, favicon.svg, favicon-64.png
  The link-preview picture assets/img/og-image.png is made once from tools/og-image.html
  (see the note at the top of that file); this program does not change it.

HOW TO RUN (in PowerShell, from the site folder C:\\GitHub\\r-praveen0612.github.io)
  py tools\\build_site.py           -> check site.toml, then rebuild every page
  py tools\\build_site.py --check   -> only check site.toml, write nothing

NEEDS
  Python 3.11 or newer (tomllib is built in from 3.11). Standard library only.

PRIVATE WORDS
  Before anything is written, site.toml and every new page are searched for the words in a
  private list kept OUTSIDE this repository (one word or phrase per line). Its place is the
  environment variable SITE_PRIVATE_TERMS, or the default below. A hit stops the build.

DESIGN NOTES
  - Every text from site.toml is "escaped" before it goes into a page: characters
    such as < > & " become safe codes, so a text can never break the HTML.
  - The same input gives byte-identical output, and unchanged files are not
    rewritten, so Git shows only real changes.
  - The pages work without JavaScript. site.js only adds copy buttons and filters.
"""
import hashlib, html, json, os, re, struct, sys, tomllib, zlib
from contextlib import contextmanager
from pathlib import Path
from string import Template
from urllib.parse import urlparse

# ------------------------------------------------------------------ paths ----
TOOLS = Path(__file__).resolve().parent            # ...\tools (the folder of this file)
SITE = TOOLS.parent                                 # the site folder = the repository
CONTENT = SITE / 'content' / 'site.toml'
TEMPLATES = SITE / 'templates'
CSS = SITE / 'assets' / 'css' / 'site.css'
JS = SITE / 'assets' / 'js' / 'site.js'
HERO_JS = SITE / 'assets' / 'js' / 'hero.js'   # the moving opening screen (home page only)
LDED_JS = SITE / 'assets' / 'js' / 'lded3d.js' # the 3D exploded view (P1 page only)
PICK_JS = SITE / 'assets' / 'js' / 'pick.js'   # "pick a part" in a drawing (P2, P4, P6 pages only)

# The parts of the laser DED drawing, top to bottom: (key, label). The still drawing and the
# labels of the 3D view both use this list, so their words are always the same.
LDED_PARTS = (('laser', 'Laser'), ('nozzle', 'Nozzle'), ('powder', 'Powder stream'),
              ('track', 'Melt track'), ('substrate', 'Substrate'), ('heater', 'Heater'))
# A drawing that has a moving version: drawing name -> script in assets/js (without .js)
INTERACTIVES = {'lded-head': 'lded3d'}
STORIES = ('story',)                   # drawings with a scroll story instead (P3)
PICKS = ('bead', 'ttt', 'workflow', 'tem-prep')   # drawings with a "pick a part" version (pick.js)
STEP_DRAWINGS = ('workflow', 'tem-prep')          # of these, the ones that step through numbered steps (P6, P7)
PRIVATE_TERMS = Path(os.environ.get('SITE_PRIVATE_TERMS', r'C:\Website_Content\_tools\private_terms.txt'))

# ------------------------------------------------------- allowed values ----
PROJECT_STATUS = ('ongoing', 'completed', 'planned')                 # or "" = no badge
PUB_STATUS = ('published', 'under review', 'in preparation')       # also the order on the page
AWARD_KINDS = ('award', 'grant', 'membership')
SKILL_LEVELS = ('hands-on', 'in training', 'data analysis', 'intermediate', 'learning')
SCHEMATICS = ('lded-head', 'bead', 'story', 'ttt', 'workflow', 'tem-prep', 'warpage')   # drawings for project pages
ENTRY_SCHEMATICS = ('xrd', 'tem')                                     # drawings for experience entries
LINK_NAMES = {'github': 'GitHub', 'linkedin': 'LinkedIn', 'orcid': 'ORCID',
              'scholar': 'Google Scholar', 'researchgate': 'ResearchGate'}
FILTER_MIN = 6            # the publication filters appear once there are this many publications
GALLERY_MIN = 4           # Awards & events: own photos gather in a "Photos" grid once there are this many ...
PHOTO_GRID = False        # ... but only with True here. Off since 20 Dec 2026: the photos stay with their entry (deck)
DECK_MAX = 4              # at most this many photos per award or event (image + images)
VIDEO_DIR = '/assets/videos/'   # videos, their poster pictures and subtitle files live here
VIDEO_WARN_MB = 50        # GitHub warns about files above 50 MB ...
VIDEO_MAX_MB = 100        # ... and refuses files above 100 MB (MB here = 1024 x 1024 bytes, as Windows shows it)
VIDEO_TOTAL_WARN_MB = 500 # all videos together: warn early (the whole published site may be at most 1 GB)

# Single sections [name] and repeated blocks [[name]]
TABLES = ('site', 'profile', 'home', 'links', 'publications_page', 'labels')
BLOCKS = ('projects', 'experience', 'education', 'publications', 'awards', 'skills')   # at least one each
OPTIONAL_BLOCKS = ('events', 'strip', 'areas', 'official_links')                                 # may be missing
SUB_BLOCKS = ('details', 'steps', 'explore')                                  # [[projects.details]], [[projects.steps]]

LABEL_KEYS = (
    'skip', 'menu', 'nav_projects', 'nav_experience', 'nav_education', 'nav_publications',
    'nav_awards', 'nav_about', 'now', 'next', 'from_date', 'read_more', 'strip_heading', 'projects_heading',
    'experience_heading', 'education_heading', 'publications_heading', 'awards_events_heading',
    'awards_heading', 'memberships_heading', 'events_heading', 'about_heading', 'about_card_heading',
    'interests_heading', 'mentors_heading', 'skills_heading', 'languages_heading', 'behind_heading',
    'contact_heading', 'email', 'location', 'copy_email', 'copy_citation', 'copied', 'cv_button',
    'featured', 'problem', 'role', 'methods', 'steps', 'status', 'learned', 'people', 'related',
    'related_projects', 'related_experience', 'related_education', 'related_events',
    'related_publications', 'schematic', 'not_shown', 'link', 'all_projects', 'previous_project',
    'next_project', 'present', 'supervisor', 'guide', 'programme', 'coursework', 'published',
    'under_review', 'in_preparation', 'filter_type', 'filter_year', 'filter_all', 'picture_to_come',
    'representative', 'updated', 'not_found_title', 'not_found_text', 'home_link', 'not_found_term', 'common_mistake', 'interactive_hint', 'journey_heading',
    'explore_label', 'explore_all', 'explore_hint', 'step_of', 'step_prev', 'step_next',
    'project_story_heading', 'photos_heading', 'photo_open', 'photo_close', 'photo_prev', 'photo_next',
    'photo_count', 'photo_deck', 'nav_cv', 'areas_heading', 'looking_ahead', 'selected_heading', 'all_research',
    'research_intro', 'talk_heading', 'education_moved', 'videos_heading', 'video_fallback', 'video_captions')

# Every key each section may contain. A key not listed here is a spelling mistake.
KEYS = {
    'site': {'url', 'language', 'title', 'home_title', 'description', 'og_image_alt', 'updated', 'show_placeholders'},
    'profile': {'name', 'headline', 'now', 'next', 'location', 'email', 'cv_file', 'photo', 'affiliation',
                'alumni_of', 'about', 'interests', 'mentors', 'languages', 'behind_work'},
    'home': {'featured_project', 'selected', 'more', 'looking_ahead', 'contact_text'},
    'links': set(LINK_NAMES),
    'publications_page': {'my_name', 'name_note'},
    'labels': set(LABEL_KEYS),
    'projects': {'id', 'show', 'kind', 'title', 'short_title', 'status', 'status_text', 'dates',
                 'summary', 'problem', 'role', 'methods', 'learned', 'people', 'not_shown', 'link',
                 'image', 'schematic', 'schematic_caption', 'schematic_tag', 'experience', 'events', 'publications',
                 'projects', 'details', 'steps', 'explore', 'videos'},
    'projects.details': {'label', 'text'},
    'projects.explore': {'key', 'name', 'text'},
    'projects.steps': {'name', 'text', 'mistake'},
    'experience': {'id', 'short', 'role', 'place', 'supervisor', 'programme', 'start', 'end', 'text',
                   'projects', 'events', 'image', 'schematic', 'schematic_caption'},
    'education': {'id', 'degree', 'place', 'start', 'end', 'details', 'coursework', 'guide',
                  'projects', 'image'},
    'publications': {'id', 'status', 'type', 'authors', 'title', 'description', 'venue', 'editors',
                     'details', 'year', 'doi', 'link', 'summary'},
    'awards': {'kind', 'title', 'by', 'date', 'note', 'events', 'image', 'images'},
    'events': {'id', 'show', 'date', 'title', 'where', 'part', 'image', 'images'},
    'skills': {'group', 'level', 'items'},
    'strip': {'label', 'text', 'projects'},
    'areas': {'title', 'text', 'projects', 'experience'},
    'official_links': {'name', 'url'},
}
LIST_KEYS = {                                       # keys whose value is a list: [ "a", "b" ]
    'profile': {'about', 'interests', 'languages', 'behind_work'},
    'projects': {'methods', 'learned', 'people', 'experience', 'events', 'publications', 'projects'},
    'experience': {'text', 'projects', 'events'},
    'education': {'details', 'coursework', 'projects'},
    'awards': {'events'},
    'skills': {'items'},
    'strip': {'projects'},
    'home': {'selected', 'more'},
    'areas': {'projects', 'experience'},
}
BOOL_KEYS = {'site': {'show_placeholders'}, 'projects': {'show'}, 'events': {'show'}}                  # true / false
PICTURE_KEYS = {'profile': {'photo'}, 'projects': {'image'}, 'experience': {'image'},
                'education': {'image'}, 'awards': {'image'}, 'events': {'image'}}
PHOTO_LIST_KEYS = {'awards': {'images'}, 'events': {'images'}}   # more own photos: [ { ... }, { ... } ]
VIDEO_LIST_KEYS = {'projects': {'videos'}}                       # own videos: [ { file = ..., title = ... }, ... ]
VIDEO_FIELDS = {'file', 'title', 'summary', 'poster', 'captions', 'credit'}
PICTURE_FIELDS = {'file', 'alt', 'credit', 'temporary', 'title', 'author', 'licence', 'source', 'checked'}
# Licences allowed for temporary pictures (content file §12.1), each with the address of its
# licence text. CC licences ask for a link to the licence next to the credit; public domain has none.
LICENCES = {'Public domain': '', 'CC0 1.0': 'https://creativecommons.org/publicdomain/zero/1.0/'}
for _kind in ('by', 'by-sa'):
    for _ver in ('2.0', '2.5', '3.0', '4.0'):
        LICENCES[f'CC {_kind.upper()} {_ver}'] = f'https://creativecommons.org/licenses/{_kind}/{_ver}/'
REQUIRED = {                                        # these may not be empty
    'site': ('url', 'title', 'description'),
    'profile': ('name', 'headline'),
    'publications_page': ('my_name',),
    'projects': ('id', 'title', 'short_title', 'summary'),
    'projects.details': ('label', 'text'),
    'projects.steps': ('name', 'text'),
    'projects.explore': ('key', 'name'),
    'experience': ('id', 'short', 'role', 'place', 'start'),
    'education': ('id', 'degree', 'place'),
    'publications': ('id', 'status'),
    'awards': ('kind', 'title'),
    'events': ('id', 'date', 'title'),
    'skills': ('group', 'level', 'items'),
    'strip': ('label',),
    'areas': ('title',),
    'official_links': ('name', 'url'),
}

# Text that must never reach the public site (working notes and plan markers)
# (written as a pattern, so this public file never contains the markers themselves;
#  § is the section sign)
MARKERS = re.compile(r'\[(?:LATER|CHANGED|MISSING|CHECK|ANS)\b|§\s?1[34]\b|\bTODO\b|\bTBD\b')
# Ten or more digits in a row (spaces, -, ( ) allowed between them) looks like a phone number.
# The look-behind skips digits that are part of a web address or a DOI (after / . - or a letter).
PHONE = re.compile(r'(?<![\w./-])\+?\d[\d ()-]{8,}\d(?![\w/])')
ID_FORMAT = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')            # e.g. lded-preheat
DOI_FORMAT = re.compile(r'^10\.\d{4,9}/\S+$')                  # e.g. 10.1201/9781003771104-98
EMAIL_FORMAT = re.compile(r'^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$')

# --------------------------------------------------------------- colours ----
# "Cream and olive" (chosen 20 Dec 2026): gold, wood, sage and olive for decoration
LAYERS = ['#D9C99A', '#C9AE72', '#B08850', '#8A6440', '#8FA374', '#6B7F4E', '#4A5A35', '#B4C39A']
BG_DARK = '#2F3A24'                                   # the deep-olive band colour (favicon background)


# ============================================================ 1. reading ====
def say(kind, text):
    """Print one ERROR / WARNING line in the same style as the profile kit."""
    print(f'{kind + ":":9}{text}')


def load_toml():
    """Read site.toml. A typing mistake gives a clear message with the line number."""
    try:
        with open(CONTENT, 'rb') as f:              # tomllib wants the file opened as bytes
            return tomllib.load(f)
    except FileNotFoundError:
        say('ERROR', f'{CONTENT} not found.')
    except tomllib.TOMLDecodeError as e:            # e says "(at line X, column Y)"
        say('ERROR', f'content/site.toml cannot be read: {e}')
        say('', 'Usually a missing " or ] or , or a text without quotes, on that line or the one before.')
    sys.exit(1)


def shown(items):
    """Only the entries without  show = false."""
    return [x for x in items if x.get('show', True)]


# ============================================================ 2. checking ===
def texts(x, where=''):
    """Walk through every text in the settings, with its place (for messages)."""
    if isinstance(x, str):
        yield where, x
    elif isinstance(x, list):
        for i, v in enumerate(x, 1):
            yield from texts(v, f'{where}[{i}]')
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from texts(v, f'{where}.{k}' if where else k)


def block_name(section, i, d):
    """A readable name for one [[block]] in messages, e.g.  projects 2 ("clad-geometry")."""
    hint = (d.get('id') or d.get('title') or d.get('label') or d.get('role') or d.get('degree')
            or d.get('group') or d.get('description') or d.get('name') or '')
    return f'{section} {i} ("{str(hint)[:40]}")'


def check_keys(where, section, d, E, W):
    """Unknown keys, wrong types and empty required values in one section or block."""
    for k, v in d.items():
        if k not in KEYS[section]:
            W.append(f'{where}: unknown key "{k}" is ignored (spelling?)')
        elif section == 'projects' and k in SUB_BLOCKS:
            continue                                 # checked separately (lists of blocks)
        elif k in PICTURE_KEYS.get(section, ()) or k in PHOTO_LIST_KEYS.get(section, ()) or k in VIDEO_LIST_KEYS.get(section, ()):
            continue                                 # checked in check_picture / check_photo_lists / check_videos
        elif k in BOOL_KEYS.get(section, ()):
            if not isinstance(v, bool):
                E.append(f'{where}: {k} must be true or false (no quotes)')
        elif k in LIST_KEYS.get(section, ()):
            if not isinstance(v, list) or not all(isinstance(t, str) for t in v):
                E.append(f'{where}: {k} must be a list of texts, like ["first", "second"]')
        elif not isinstance(v, str):
            E.append(f'{where}: {k} must be a text in double quotes')
    for k in REQUIRED.get(section, ()):
        if not d.get(k):
            E.append(f'{where}: {k} is empty or missing')


PLACEHOLDER = 'placeholder'       # the word in site.toml that asks for the "picture to come" drawing
SHOW_PLACEHOLDERS = True          # [site] show_placeholders: false at launch = spots without a photo are left out


def image_size(path):
    """(width, height) of a JPEG or PNG file, read from its header; None if it is neither.
    The pages give every picture its width and height, so the page does not jump while it loads."""
    b = path.read_bytes()
    if b[:8] == b'\x89PNG\r\n\x1a\n':                  # PNG: the size sits at a fixed place
        return struct.unpack('>II', b[16:24])
    if b[:2] != b'\xff\xd8':                           # not a JPEG either
        return None
    i = 2
    while i + 9 < len(b):                              # JPEG: walk the blocks until the frame header
        if b[i] != 0xFF:
            i += 1
            continue
        marker = b[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):               # frame header: height, then width
            h, w = struct.unpack('>HH', b[i + 5:i + 9])
            return w, h
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:   # blocks without a length
            i += 2
            continue
        i += 2 + struct.unpack('>H', b[i + 2:i + 4])[0]  # skip this block
    return None


def check_picture(where, value, E):
    """A picture is "" (nothing shown), "placeholder", or a table { file = ..., alt = ..., ... }.
    A real picture needs alt text and a credit; a temporary (free-to-use) one needs its
    title, author, licence, source address and the date its licence was checked."""
    if value in ('', PLACEHOLDER):
        return
    if not isinstance(value, dict):
        E.append(f'{where} must be "", "{PLACEHOLDER}" or a table {{ file = "/assets/photos/...", alt = "...", ... }}')
        return
    for k in sorted(set(value) - PICTURE_FIELDS):
        E.append(f'{where}: unknown picture field "{k}" (spelling?)')
    f = value.get('file', '')
    if not isinstance(f, str) or not f.startswith('/assets/photos/'):
        E.append(f'{where}: file must be an address starting with /assets/photos/')
    elif not (SITE / f.lstrip('/')).is_file():
        E.append(f'{where}: the file {f} does not exist in the repository')
    elif not image_size(SITE / f.lstrip('/')):
        E.append(f'{where}: {f} is not a JPEG or PNG picture the builder can read')
    if not value.get('alt'):
        E.append(f'{where}: a picture needs alt (what the picture shows, for blind readers)')
    temporary = value.get('temporary', False)
    if not isinstance(temporary, bool):
        E.append(f'{where}: temporary must be true or false (no quotes)')
    elif temporary:
        for k in ('title', 'author', 'licence', 'source', 'checked'):
            if not value.get(k):
                E.append(f'{where}: a temporary picture needs {k} (for its credit line and CREDITS.md)')
        if value.get('source') and not str(value['source']).startswith('https://'):
            E.append(f'{where}: source must be the full https:// address of the picture\'s page')
        if value.get('licence') and value['licence'] not in LICENCES:      # only the allowed licences
            E.append(f'{where}: licence "{value["licence"]}" is not allowed; use one of: '
                     'Public domain, CC0 1.0, CC BY x.x, CC BY-SA x.x (x.x = 2.0, 2.5, 3.0 or 4.0)')
    elif not value.get('credit'):
        E.append(f'{where}: a picture needs credit, e.g. "Photo: Praveen Radhakrishna"')
    for k, v in value.items():
        if k != 'temporary' and not isinstance(v, str):
            E.append(f'{where}: {k} must be a text in double quotes')


def all_pictures(cfg):
    """Every picture spot: (message name, page it appears on, value)."""
    yield '[profile] photo', '/ and /about/', cfg['profile'].get('photo', '')
    pages = {'projects': None, 'experience': '/experience/', 'education': '/education/',
             'awards': '/awards-events/', 'events': '/awards-events/'}
    for s, page in pages.items():
        for i, d in enumerate(cfg.get(s, []), 1):
            if d.get('show', True):
                yield f'{block_name(s, i, d)}: image', page or f'/projects/{d["id"]}/', d.get('image', '')
                more = d.get('images', [])                # awards and events: more photos of the same entry
                if isinstance(more, list):                # (a wrong shape is reported by check_photo_lists)
                    for n, v in enumerate(more, 1):
                        yield f'{block_name(s, i, d)}: images[{n}]', page, v


def check_photo_lists(cfg, E, W):
    """images = [ { ... }, { ... } ] on an award or event: Praveen's own photos only (no
    "placeholder", no temporary pictures), and at most DECK_MAX photos together with image."""
    for s in PHOTO_LIST_KEYS:
        for i, d in enumerate(cfg.get(s, []), 1):
            if 'images' not in d:
                continue
            where, v = f'{block_name(s, i, d)}: images', d['images']
            if not isinstance(v, list) or not all(isinstance(t, dict) for t in v):
                E.append(f'{where} must be a list of photo tables: images = [ {{ file = "...", alt = "...", credit = "..." }}, ... ]')
                continue
            if any(t.get('temporary') for t in v):
                E.append(f'{where}: only your own photos here (temporary pictures go in image)')
            if len(entry_photos(d)) > DECK_MAX:
                E.append(f'{where}: at most {DECK_MAX} photos per entry (image and images together), now {len(entry_photos(d))}')
            if v and isinstance(d.get('image'), dict) and d['image'].get('temporary'):
                W.append(f'{block_name(s, i, d)}: the temporary picture in image is not shown, because images has your own photos')


def mp4_info(path):
    """What the page needs to know about an MP4 video, read from the file's own index (the
    "moov" box) without playing it: width and height of the picture, length in seconds, and
    whether the index comes before the video data ("fast start": the browser can begin playing
    before the whole file has arrived). None if the file is not an MP4 the builder can read.
    An MP4 file is a row of boxes: 4 bytes size, 4 letters name, then the contents; some boxes
    (moov, trak) hold further boxes inside."""
    info = {'width': 0, 'height': 0, 'seconds': 0.0, 'fast_start': True}
    with path.open('rb') as f:
        def boxes(start, end):                         # (name, contents start, end) of each box in a range
            pos = start
            while pos + 8 <= end:
                f.seek(pos)
                size, name = struct.unpack('>I4s', f.read(8))
                head = 8
                if size == 1:                          # a very large box: the real size follows (8 bytes)
                    size, head = struct.unpack('>Q', f.read(8))[0], 16
                elif size == 0:                        # "up to the end of the file"
                    size = end - pos
                if size < head:
                    return
                yield name, pos + head, min(pos + size, end)
                pos += size
        try:
            top = list(boxes(0, path.stat().st_size))
            names = [n for n, _, _ in top]
            if not names or names[0] != b'ftyp' or b'moov' not in names:
                return None
            if b'mdat' in names:
                info['fast_start'] = names.index(b'moov') < names.index(b'mdat')
            _, start, end = top[names.index(b'moov')]
            for name, s, e in list(boxes(start, end)):
                if name == b'mvhd':                    # movie header: time scale and length
                    f.seek(s)
                    version = f.read(4)[0]
                    f.seek(s + (20 if version == 1 else 12))
                    scale, length = struct.unpack('>IQ' if version == 1 else '>II', f.read(12 if version == 1 else 8))
                    info['seconds'] = length / scale if scale else 0.0
                elif name == b'trak':                  # a track: its header ends with width and height
                    for name2, s2, e2 in list(boxes(s, e)):
                        if name2 == b'tkhd' and not info['width']:
                            f.seek(e2 - 8)
                            w, h = struct.unpack('>II', f.read(8))
                            info['width'], info['height'] = w >> 16, h >> 16     # stored as 16.16 numbers
        except (struct.error, IndexError, OSError):
            return None
    return info


def mb(path):
    """File size in MB (1024 x 1024 bytes, as Windows Explorer shows it)."""
    return path.stat().st_size / 1048576


def check_videos(cfg, E, W):
    """videos = [ { file = "/assets/videos/....mp4", title = "...", ... } ] on a project: Praveen's own
    videos, kept on the site itself. Each file under 100 MB (GitHub refuses bigger files), a
    warning from 50 MB and when all videos together pass 500 MB (the site may be at most 1 GB)."""
    total = 0.0
    for s in VIDEO_LIST_KEYS:
        for i, d in enumerate(cfg.get(s, []), 1):
            if 'videos' not in d:
                continue
            where, v = f'{block_name(s, i, d)}: videos', d['videos']
            if not isinstance(v, list) or not all(isinstance(t, dict) for t in v):
                E.append(f'{where} must be a list of video tables: videos = [ {{ file = "{VIDEO_DIR}....mp4", title = "..." }}, ... ]')
                continue
            for n, t in enumerate(v, 1):
                w = f'{where}[{n}]'
                for k in sorted(set(t) - VIDEO_FIELDS):
                    E.append(f'{w}: unknown video field "{k}" (spelling?)')
                if any(not isinstance(x, str) for x in t.values()):
                    E.append(f'{w}: every video field must be a text in double quotes')
                    continue
                if not t.get('title'):
                    E.append(f'{w}: a video needs title (shown under it and read aloud)')
                f = t.get('file', '')
                path = SITE / f.lstrip('/')
                info = None
                if not f.startswith(VIDEO_DIR) or not f.lower().endswith('.mp4'):
                    E.append(f'{w}: file must be an .mp4 address starting with {VIDEO_DIR}')
                elif not path.is_file():
                    E.append(f'{w}: the file {f} does not exist in the repository')
                else:
                    size = mb(path)
                    total += size
                    info = mp4_info(path)
                    if size > VIDEO_MAX_MB:
                        E.append(f'{w}: {f} is {size:.0f} MB; GitHub refuses files over {VIDEO_MAX_MB} MB '
                                 '(export it at 720p, shorten it or split it in two)')
                    elif size > VIDEO_WARN_MB:
                        W.append(f'{w}: {f} is {size:.0f} MB; keep each video under {VIDEO_WARN_MB} MB (720p export)')
                    if info is None:
                        E.append(f'{w}: {f} is not an MP4 video the builder can read')
                    elif not info['fast_start']:
                        W.append(f'{w}: {f} keeps its index at the end, so playback waits for more of the file; '
                                 'export it again with "optimise for web" / "fast start" if your editor offers it')
                if not t.get('poster'):
                    W.append(f'{w}: no poster (a still picture from the video); the box stays plain until play is pressed')
                else:
                    pf = t['poster']
                    if not pf.startswith((VIDEO_DIR, '/assets/photos/')):
                        E.append(f'{w}: poster must be an address starting with {VIDEO_DIR} or /assets/photos/')
                    elif not (SITE / pf.lstrip('/')).is_file():
                        E.append(f'{w}: the poster {pf} does not exist in the repository')
                    elif not image_size(SITE / pf.lstrip('/')):
                        E.append(f'{w}: the poster {pf} is not a JPEG or PNG picture the builder can read')
                    elif info and info['width'] and info['height']:
                        pw, ph = image_size(SITE / pf.lstrip('/'))
                        if abs(pw / ph - info['width'] / info['height']) > 0.02:     # e.g. a 4:3 photo on a 16:9 video
                            W.append(f'{w}: the poster {pf} is {pw} x {ph}, the video {info["width"]} x {info["height"]}: '
                                     'not the same shape, so the poster gets bars at the sides or top (use a still from the video)')
                if t.get('captions'):
                    cf, cpath = t['captions'], SITE / t['captions'].lstrip('/')
                    if not cf.startswith(VIDEO_DIR) or not cf.lower().endswith('.vtt'):
                        E.append(f'{w}: captions must be a .vtt address starting with {VIDEO_DIR}')
                    elif not cpath.is_file():
                        E.append(f'{w}: the subtitle file {cf} does not exist in the repository')
                    elif not cpath.read_text(encoding='utf-8-sig', errors='replace').startswith('WEBVTT'):
                        E.append(f'{w}: {cf} is not a WebVTT subtitle file (its first line must be WEBVTT)')
    if total > VIDEO_TOTAL_WARN_MB:
        W.append(f'all videos together are {total:.0f} MB; the whole published site may be at most 1 GB')


def check(cfg):
    """Returns (errors, warnings). Errors stop the build; warnings are only printed."""
    E, W = [], []

    # -- the sections exist and have the right shape
    for s in TABLES:
        if not isinstance(cfg.get(s), dict):
            E.append(f'section [{s}] is missing')
    for s in BLOCKS:
        if not isinstance(cfg.get(s), list) or not cfg.get(s):
            E.append(f'no [[{s}]] block found')
    for s in OPTIONAL_BLOCKS:
        if not isinstance(cfg.get(s, []), list):
            E.append(f'{s} must be [[{s}]] blocks')
    for s in cfg:
        if s not in TABLES and s not in BLOCKS and s not in OPTIONAL_BLOCKS:
            W.append(f'unknown section [{s}] is ignored (spelling?)')
    if E:
        return E, W                                  # the checks below need every section

    # -- keys, types and required values everywhere
    for s in TABLES:
        check_keys(f'[{s}]', s, cfg[s], E, W)
    for s in BLOCKS + OPTIONAL_BLOCKS:
        for i, d in enumerate(cfg.get(s, []), 1):
            check_keys(block_name(s, i, d), s, d, E, W)
    for i, p in enumerate(cfg['projects'], 1):
        for sub in SUB_BLOCKS:
            rows = p.get(sub, [])
            if not isinstance(rows, list) or not all(isinstance(d, dict) for d in rows):
                E.append(f'{block_name("projects", i, p)}: {sub} must be [[projects.{sub}]] blocks')
                continue
            for j, d in enumerate(rows, 1):
                check_keys(f'{block_name("projects", i, p)} {sub} {j}', f'projects.{sub}', d, E, W)
    for k in LABEL_KEYS:
        if not cfg['labels'].get(k):
            E.append(f'[labels]: {k} is empty or missing')
    if E:
        return E, W

    site, prof, links = cfg['site'], cfg['profile'], cfg['links']

    # -- addresses
    if not site['url'].startswith('https://') or site['url'].endswith('/'):
        E.append('[site] url must start with https:// and must not end with /')
    for k, v in links.items():
        if v and not v.startswith('https://'):
            E.append(f'[links] {k} must be a full address starting with https://')
    if prof.get('email') and not EMAIL_FORMAT.match(prof['email']):
        W.append(f'[profile] email does not look like an e-mail address: "{prof["email"]}"')
    if prof.get('cv_file'):
        if not prof['cv_file'].startswith('/assets/cv/'):
            E.append('[profile] cv_file must start with /assets/cv/')
        elif not (SITE / prof['cv_file'].lstrip('/')).is_file():
            E.append(f'[profile] cv_file: the file {prof["cv_file"]} does not exist in the repository')

    # -- ids: the right form, each used once per kind
    ids = {}
    for s in ('projects', 'experience', 'education', 'publications', 'events'):
        ids[s] = []
        for i, d in enumerate(cfg.get(s, []), 1):
            if not ID_FORMAT.match(d['id']):
                E.append(f'{block_name(s, i, d)}: id may contain only small letters, digits and single - (e.g. "lded-preheat")')
            if d['id'] in ids[s]:
                E.append(f'{block_name(s, i, d)}: id "{d["id"]}" is used twice')
            ids[s].append(d['id'])
    hidden = {s: {d['id'] for d in cfg.get(s, []) if not d.get('show', True)} for s in ('projects', 'events')}

    def refs(where, key, values, kind):
        """Ids that point to other entries must exist (a hidden one is skipped, with a warning)."""
        for v in values:
            if v not in ids[kind]:
                E.append(f'{where}: {key} "{v}" is not the id of any [[{kind}]] block')
            elif v in hidden.get(kind, ()):
                W.append(f'{where}: {key} "{v}" is hidden (show = false), so it is not linked')

    # -- projects
    for i, p in enumerate(cfg['projects'], 1):
        where = block_name('projects', i, p)
        if p.get('status', '') not in PROJECT_STATUS + ('',):
            E.append(f'{where}: status "{p["status"]}" must be one of {", ".join(PROJECT_STATUS)} or ""')
        if p.get('schematic', '') not in SCHEMATICS + ('',):
            E.append(f'{where}: schematic must be one of {", ".join(SCHEMATICS)} or ""')
        if p.get('schematic') and not p.get('schematic_caption'):
            E.append(f'{where}: a schematic needs schematic_caption (what the drawing shows)')
        if p.get('link') and not p['link'].startswith('https://'):
            E.append(f'{where}: link must start with https://')
        refs(where, 'projects', p.get('projects', []), 'projects')
        refs(where, 'experience', p.get('experience', []), 'experience')
        refs(where, 'events', p.get('events', []), 'events')
        refs(where, 'publications', p.get('publications', []), 'publications')
        if len(p['short_title']) > 70:
            W.append(f'{where}: short_title is long ({len(p["short_title"])} characters); links look best under 70')
        if len(p['summary']) > 300:
            W.append(f'{where}: summary is long ({len(p["summary"])} characters); cards look best under 300')
    if not shown(cfg['projects']):
        E.append('every project has show = false; at least one must be shown')
    fp = cfg['home'].get('featured_project', '')
    if fp and (fp not in ids['projects'] or fp in hidden['projects']):
        E.append(f'[home] featured_project "{fp}" is not the id of a shown project')
    for i, d in enumerate(cfg.get('strip', []), 1):
        refs(block_name('strip', i, d), 'projects', d.get('projects', []), 'projects')
    for k in ('selected', 'more'):                       # the home page's "Selected work"
        refs('[home]', k, cfg['home'].get(k, []), 'projects')
    for i, d in enumerate(cfg.get('areas', []), 1):      # "What I work on" tiles and Research groups
        refs(block_name('areas', i, d), 'projects', d.get('projects', []), 'projects')
        refs(block_name('areas', i, d), 'experience', d.get('experience', []), 'experience')
    for i, x in enumerate(cfg['experience'], 1):
        if x.get('schematic', '') not in ENTRY_SCHEMATICS + ('',):
            E.append(f'{block_name("experience", i, x)}: schematic must be one of {", ".join(ENTRY_SCHEMATICS)} or ""')
        if x.get('schematic') and not x.get('schematic_caption'):
            E.append(f'{block_name("experience", i, x)}: a schematic needs schematic_caption (what the drawing shows)')
        refs(block_name('experience', i, x), 'projects', x.get('projects', []), 'projects')
        refs(block_name('experience', i, x), 'events', x.get('events', []), 'events')
    for i, x in enumerate(cfg['education'], 1):
        refs(block_name('education', i, x), 'projects', x.get('projects', []), 'projects')
    for i, a in enumerate(cfg['awards'], 1):
        refs(block_name('awards', i, a), 'events', a.get('events', []), 'events')

    # -- publications
    me = cfg['publications_page']['my_name']
    for i, b in enumerate(cfg['publications'], 1):
        where = block_name('publications', i, b)
        if b['status'] not in PUB_STATUS:
            E.append(f'{where}: status "{b["status"]}" must be one of {", ".join(PUB_STATUS)}')
        if not b.get('title') and not b.get('description'):
            E.append(f'{where}: needs a title (or a description while there is no title)')
        if b.get('doi') and not DOI_FORMAT.match(b['doi']):
            E.append(f'{where}: doi must be only the DOI itself, starting with 10. (no https://doi.org/, no "doi:")')
        if b.get('link') and not b['link'].startswith('https://'):
            E.append(f'{where}: link must start with https://')
        if b.get('authors') and me not in b['authors']:
            W.append(f'{where}: "{me}" is not in the author list, so nothing is shown in bold')

    # -- awards and skills
    for i, a in enumerate(cfg['awards'], 1):
        if a['kind'] not in AWARD_KINDS:
            E.append(f'{block_name("awards", i, a)}: kind must be one of {", ".join(AWARD_KINDS)}')
    for i, s in enumerate(cfg['skills'], 1):
        if s['level'] not in SKILL_LEVELS:
            E.append(f'{block_name("skills", i, s)}: level must be one of {", ".join(SKILL_LEVELS)}')

    # -- official links: full https address, each name once, and the name must appear on the site
    others = {k: v for k, v in cfg.items() if k != 'official_links'}
    all_text = '\n'.join(t for _, t in texts(others))
    names = []
    for i, d in enumerate(cfg.get('official_links', []), 1):
        where = block_name('official_links', i, d)
        if not d['url'].startswith('https://'):
            E.append(f'{where}: url must be a full address starting with https://')
        if d['name'] in names:
            E.append(f'{where}: the name "{d["name"]}" is listed twice')
        names.append(d['name'])
        if not re.search(rf'(?<!\w){re.escape(d["name"])}(?!\w)', all_text):
            W.append(f'{where}: "{d["name"]}" appears nowhere on the site, so it is never linked '
                     f'(the name must be written exactly as in the texts)')
    for k in ('affiliation', 'alumni_of'):
        if prof.get(k) and prof[k] not in names:
            W.append(f'[profile] {k} "{prof[k]}" has no [[official_links]] entry, so search engines get no address for it')

    # -- pictures: "" = none, "placeholder" = the "picture to come" drawing, else a real picture
    for where, _, value in all_pictures(cfg):
        check_picture(where, value, E)
    check_photo_lists(cfg, E, W)
    check_videos(cfg, E, W)

    # -- privacy: working notes and phone-like numbers must never be published
    for where, t in texts(cfg):
        for m in MARKERS.finditer(t):
            E.append(f'{where}: contains "{m.group()}", a working note that must not be published')
        if not t.startswith('http'):
            for m in PHONE.finditer(t):
                if sum(c.isdigit() for c in m.group()) >= 10:
                    E.append(f'{where}: "{m.group()}" looks like a phone number; phone numbers are never published')

    # -- leftover pages of projects that are hidden or were removed from site.toml
    folder = SITE / 'projects'
    keep = {p['id'] for p in shown(cfg['projects'])}
    if folder.is_dir():
        for d in sorted(folder.iterdir()):
            if d.is_dir() and d.name not in keep:
                W.append(f'projects/{d.name}/ is not a shown project; move that folder out of the site by hand')
    return E, W


def private_check(files):
    """Search site.toml and every page about to be written for the private words.
    Returns a list of error lines (empty = clean), or None when the private list is not found."""
    if not PRIVATE_TERMS.is_file():
        return None
    terms = [t.strip() for t in PRIVATE_TERMS.read_text(encoding='utf-8').splitlines()]
    terms = [t for t in terms if t and not t.startswith('#')]
    if not terms:
        return []
    parts = []
    for t in terms:
        p = re.escape(t)
        if len(t) <= 5:             # short words must stand alone ("AB1" must not match inside "XAB12")
            p = (r'(?<![A-Za-z0-9])' if t[0].isalnum() else '') + p + (r'(?![A-Za-z0-9])' if t[-1].isalnum() else '')
        parts.append(p)
    pattern = re.compile('|'.join(parts), re.IGNORECASE)
    found = []
    sources = {'content/site.toml': CONTENT.read_text(encoding='utf-8')}
    sources.update({rel: data for rel, data in files.items() if isinstance(data, str)})
    for rel, text in sources.items():
        # &nbsp; (the space that keeps a name on one line) counts as a normal space here,
        # so "First&nbsp;Last" is found just like "First Last"
        for m in pattern.finditer(html.unescape(text).replace('\u00a0', ' ')):
            found.append(f'{rel}: contains the private word "{m.group()}"')
    return found


# ============================================================ 3. pictures ===
def rgba(hexcode, alpha=255):
    """'#E2C25A' -> 4 bytes: red, green, blue, opacity (255 = solid)."""
    h = hexcode.lstrip('#')
    return bytes((int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha))


class Canvas:
    """A picture in memory: every pixel is 4 bytes (red, green, blue, opacity)."""

    def __init__(self, w, h, colour=b'\0\0\0\0'):        # default: fully transparent
        self.w, self.h = w, h
        self.px = bytearray(colour * (w * h))

    def rect(self, x, y, w, h, colour):
        """Fill a rectangle (parts outside the picture are cut off)."""
        x0, y0, x1, y1 = max(0, x), max(0, y), min(self.w, x + w), min(self.h, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        run = colour * (x1 - x0)                         # one row of the rectangle
        for row in range(y0, y1):
            i = (row * self.w + x0) * 4                  # where that row starts in memory
            self.px[i:i + len(run)] = run

    def round_corners(self, r):
        """Make the four corners transparent outside a circle of radius r."""
        for y in range(r):
            for x in range(r):
                if (r - x - 0.5) ** 2 + (r - y - 0.5) ** 2 > r * r:
                    for xx, yy in ((x, y), (self.w - 1 - x, y), (x, self.h - 1 - y), (self.w - 1 - x, self.h - 1 - y)):
                        i = (yy * self.w + xx) * 4
                        self.px[i:i + 4] = b'\0\0\0\0'

    def png(self):
        """Encode as a PNG file: header + compressed pixel rows + end marker."""
        stride = self.w * 4
        raw = b''.join(b'\0' + bytes(self.px[y * stride:(y + 1) * stride]) for y in range(self.h))  # \0 = no row filter

        def chunk(kind, data):                           # PNG chunk: length, type, data, checksum
            return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
        head = struct.pack('>IIBBBBB', self.w, self.h, 8, 6, 0, 0, 0)   # 8 bits per colour, RGBA
        return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')


def powder(w, h, n, seed):
    """n powder grains spread over a w x h area: (x, y, size 1-3, colour).
    A fixed seed gives the same 'random' grains on every build, so files do not change."""
    grains, s = [], seed
    for _ in range(n):
        s = (s * 1103515245 + 12345) % 2147483648         # a tiny repeatable random-number step
        x = s % w
        s = (s * 1103515245 + 12345) % 2147483648
        y = s % h
        grains.append((x, y, 1 + s % 3, LAYERS[s % len(LAYERS)]))
    return grains


def placeholder_svg(w, h):
    """The "picture to come" drawing for a w x h photo spot: a camera frame around powder
    falling onto deposited layers on a substrate. It is replaced by a real photo later."""
    m = round(min(w, h) * 0.07)                           # margin of the frame corners
    k = round(min(w, h) * 0.12)                           # length of each corner line
    corners = (f'M{m} {m + k}V{m}H{m + k} M{w - m - k} {m}H{w - m}V{m + k} '
               f'M{w - m} {h - m - k}V{h - m}H{w - m - k} M{m + k} {h - m}H{m}V{h - m - k}')
    sub_top, bar = round(h * 0.72), round(h * 0.045)      # substrate top edge, layer height
    left, right = round(w * 0.18), round(w * 0.82)
    parts = [f'<rect class="bg" width="{w}" height="{h}"/>',
             f'<path class="fr" d="{corners}" fill="none" stroke-width="3" stroke-linecap="round"/>',
             f'<rect class="sb" x="{left - 12}" y="{sub_top}" width="{right - left + 24}" height="{round(h * 0.09)}" rx="3"/>']
    for i, col in enumerate(LAYERS[:6]):                  # six layers, each a little narrower
        inset = round(w * 0.025) * i
        y = sub_top - (i + 1) * (bar + 3)
        parts.append(f'<rect x="{left + inset}" y="{y}" width="{right - left - 2 * inset}" height="{bar}" rx="2" fill="{col}"/>')
    top_of_part = sub_top - 6 * (bar + 3)                 # powder falls in the space above the part
    for x, y, size, col in powder(right - left, max(1, top_of_part - 2 * m - 10), 28, seed=w + h):
        parts.append(f'<circle cx="{left + x}" cy="{m + 10 + y}" r="{size + 1}" fill="{col}" opacity="0.85"/>')
    # The background, the frame corners and the substrate follow the visitor's light/dark setting
    # (a picture file can read that setting too), so the drawing is no dark box on a light page.
    style = ('<style>.bg{fill:#FBF8F3}.fr{stroke:#67615A}.sb{fill:#D9D2C5}'
             '@media (prefers-color-scheme:dark){.bg{fill:#23251F}.fr{stroke:#9E988C}.sb{fill:#3F4238}}</style>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            + style + ''.join(parts) + '</svg>\n')


FAVICON_BARS = [(8, 46, 48, '#8A8170'), (10, 38, 44, '#C49A6C'), (13, 30, 38, '#D9C99A'),
                (16, 22, 32, '#B4C39A'), (19, 14, 26, '#F1ECE2')]   # (x, y, width, colour), height 7


def favicon_svg():
    bars = ''.join(f'<rect x="{x}" y="{y}" width="{w}" height="7" rx="2" fill="{c}"/>' for x, y, w, c in FAVICON_BARS)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="{BG_DARK}"/>{bars}</svg>\n'


def favicon_png():
    c = Canvas(64, 64, rgba(BG_DARK))
    for x, y, w, col in FAVICON_BARS:
        c.rect(x, y, w, 7, rgba(col))
    c.round_corners(14)
    return c.png()


# ===================================================== 4. schematic drawings ==
# Generic, textbook-level drawings for the project pages, each marked "schematic, not data".
# They contain no values, results or data. Colours follow the visitor's light/dark setting.
# The old names stay (the drawings use them), the colours are the calm "cream and olive" set:
# straw = ochre (heat, laser), bronze = wood, violet = warm grey, blue = olive (the accent), green = sage.
# Every colour reaches 4.5:1 or more on its drawing background, so it may also colour text.
SVG_COLOURS = {                         # name: (colour on dark background, colour on light background)
    'straw': ('#d9c99a', '#8a6a1e'), 'bronze': ('#c49a6c', '#8a6440'),
    'violet': ('#b9b2a6', '#5c574f'), 'blue': ('#b4c39a', '#4a5a35'), 'green': ('#8fa374', '#5f7346')}


def svg_style():
    dark = ['.bg{fill:#23251f}', '.ink{fill:#ece7de}', '.sub{fill:#c4beb3}', '.mut{fill:#9e988c}',
            '.on{fill:#1b1c18}', '.ln{stroke:#9e988c;fill:none}', '.dash{stroke:#9e988c;fill:none;stroke-dasharray:6 6}',
            '.box{fill:#2a2d25;stroke:#3a3d34}', '.metal{fill:#3f4238}', '.metal2{fill:#5a5d52}', '.mk{fill:#c4beb3}']
    light = ['.bg{fill:#fbf8f3}', '.ink{fill:#2b2925}', '.sub{fill:#5c574f}', '.mut{fill:#67615a}',
             '.on{fill:#fbf8f3}', '.ln{stroke:#67615a}', '.dash{stroke:#67615a}',
             '.box{fill:#f6f2ec;stroke:#ddd5c8}', '.metal{fill:#d9d2c5}', '.metal2{fill:#b9b0a1}', '.mk{fill:#5c574f}']
    for name, (d, l) in SVG_COLOURS.items():          # .f-straw = filled straw, .s-straw = straw outline
        dark += [f'.f-{name}{{fill:{d}}}', f'.s-{name}{{stroke:{d};fill:none}}']
        light += [f'.f-{name}{{fill:{l}}}', f'.s-{name}{{stroke:{l}}}']
    return ('<style>text{font-family:"Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif}'
            '.mono{font-family:Consolas,"Cascadia Mono",Menlo,monospace}' + ''.join(dark)
            + '@media (prefers-color-scheme:light){' + ''.join(light) + '}</style>')


def arrow_defs():
    """Arrow heads: url(#arrow) grey, url(#arrow-straw) etc. in the path's own colour.
    userSpaceOnUse keeps every head the same size, however thick the line is."""
    def marker(name, cls):
        return (f'<marker id="{name}" viewBox="0 0 10 10" refX="8" refY="5" markerUnits="userSpaceOnUse" '
                f'markerWidth="16" markerHeight="16" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="{cls}"/></marker>')
    return '<defs>' + marker('arrow', 'mk') + ''.join(marker(f'arrow-{c}', f'f-{c}') for c in SVG_COLOURS) + '</defs>'


def svg_doc(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f'{svg_style()}{arrow_defs()}<rect class="bg" width="{w}" height="{h}" rx="18"/>{"".join(body)}</svg>\n')


def txt(x, y, s, cls='ink', size=26, anchor='start', weight=400):
    """One line of text in a drawing."""
    bold = f' font-weight="{weight}"' if weight != 400 else ''
    return f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" text-anchor="{anchor}"{bold}>{esc(s)}</text>'


def tag(y, text, x=30):
    """The "schematic, not data" mark in the corner of every drawing."""
    return txt(x, y, text, 'mut mono', 18)


def svg_lded_head(note):
    """P1: a laser DED set-up pulled apart, parts labelled (no machine, no settings)."""
    cx, b = 220, []                                         # cx = the beam axis
    b.append(f'<line x1="{cx}" y1="18" x2="{cx}" y2="548" class="dash" stroke-width="1.5"/>')     # axis
    b.append(f'<line x1="{cx}" y1="80" x2="{cx}" y2="376" class="s-straw" stroke-width="4"/>')    # laser beam
    b.append(f'<rect x="{cx - 70}" y="28" width="140" height="52" rx="8" class="metal2"/>')       # laser
    for s in (-1, 1):                                       # the nozzle: two halves around the beam
        b.append(f'<path d="M{cx + s * 80} 140 L{cx + s * 12} 140 L{cx + s * 12} 230 L{cx + s * 30} 230 Z" class="metal2"/>')
    for s in (-1, 1):                                       # powder streams meeting at the melt pool
        for k in range(10):
            t = k / 9
            x = cx + s * 26 * (1 - t) + (3 if k % 2 else -2) * (1 - t)
            y = 246 + t * 120
            b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" class="f-bronze"/>')
    b.append(f'<rect x="90" y="368" width="{cx - 90}" height="22" rx="9" class="f-bronze" opacity="0.75"/>')  # track
    b.append(f'<ellipse cx="{cx}" cy="379" rx="34" ry="13" class="f-straw"/>')                    # melt pool
    b.append('<rect x="60" y="410" width="320" height="48" rx="6" class="metal"/>')               # substrate
    b.append('<rect x="60" y="490" width="320" height="44" rx="6" class="metal2"/>')              # heater
    zig = ' '.join(f'{80 + 20 * i},{502 if i % 2 else 522}' for i in range(15))
    b.append(f'<polyline points="{zig}" class="s-bronze" stroke-width="3" stroke-linejoin="round"/>')
    spots = ((cx + 70, 54), (cx + 55, 185), (cx + 16, 305), (cx + 36, 379), (380, 434), (380, 512))
    for (x0, y), (_, label) in zip(spots, LDED_PARTS):      # one label line per part
        b.append(f'<line x1="{x0}" y1="{y}" x2="410" y2="{y}" class="ln" stroke-width="1.5"/>')
        b.append(txt(420, y + 9, label))
    b.append(tag(582, note))
    return svg_doc(640, 600, b)


def grp(keys, parts):
    """Parts of a drawing that belong together, marked with the item(s) they show
    (data-k="w h"). pick.js lights them up; in the still drawing a group changes nothing."""
    return f'<g data-k="{keys}">' + ''.join(parts) + '</g>'


def svg_bead(note):
    """P2: one clad track in cross-section with the textbook definitions of W, H, D and dilution."""
    b = ['<rect x="30" y="220" width="580" height="170" class="metal"/>',               # substrate
         grp('d dilution', ['<path d="M180 220 Q320 360 460 220 Z" class="f-violet" opacity="0.6"/>']),  # melted substrate
         grp('w h dilution', ['<path d="M180 220 Q320 0 460 220 Z" class="f-bronze"/>']),               # clad
         '<line x1="30" y1="220" x2="610" y2="220" class="ln" stroke-width="2"/>']      # original surface
    # W: width at the substrate surface
    b.append(grp('w', ['<line x1="180" y1="212" x2="180" y2="64" class="dash"/>', '<line x1="460" y1="212" x2="460" y2="64" class="dash"/>',
                       '<line x1="186" y1="74" x2="454" y2="74" class="ln" stroke-width="2" marker-start="url(#arrow)" marker-end="url(#arrow)"/>',
                       txt(320, 58, 'W', size=28, anchor='middle', weight=700)]))
    # H: height above the surface
    b.append(grp('h', ['<line x1="326" y1="110" x2="532" y2="110" class="dash"/>',
                       '<line x1="520" y1="214" x2="520" y2="116" class="ln" stroke-width="2" marker-start="url(#arrow)" marker-end="url(#arrow)"/>',
                       txt(538, 172, 'H', size=28, weight=700)]))
    # D: depth of melting into the substrate
    b.append(grp('d', ['<line x1="314" y1="290" x2="110" y2="290" class="dash"/>',
                       '<line x1="122" y1="226" x2="122" y2="284" class="ln" stroke-width="2" marker-start="url(#arrow)" marker-end="url(#arrow)"/>',
                       txt(100, 266, 'D', size=28, anchor='end', weight=700)]))
    b += [grp('w h dilution', ['<line x1="236" y1="168" x2="120" y2="140" class="ln" stroke-width="1.5"/>', txt(110, 146, 'Clad', anchor='end', size=24)]),
          grp('d dilution', ['<line x1="352" y1="262" x2="372" y2="322" class="ln" stroke-width="1.5"/>', txt(380, 336, 'Melted substrate', size=24)]),
          txt(46, 376, 'Substrate', 'sub', 22)]
    # dilution = melted substrate area / (clad area + melted substrate area)
    b += [grp('dilution', [txt(40, 461, 'Dilution =', size=22), txt(355, 446, 'melted substrate area', size=21, anchor='middle'),
                           '<line x1="160" y1="455" x2="550" y2="455" class="ln" stroke-width="2"/>',
                           txt(355, 480, 'clad area + melted substrate area', size=21, anchor='middle')]), tag(512, note)]
    return svg_doc(640, 530, b)


def svg_story(note):
    """P3: the project in four steps (drawn icons, no data)."""
    steps = (('Literature review', 'straw'), ('Powder procurement', 'bronze'),
             ('Funding proposal', 'violet'), ('Test builds', 'blue'))
    b = []
    for i, (label, col) in enumerate(steps):
        y = 24 + i * 126                                     # top of this row
        b.append(f'<rect x="20" y="{y}" width="600" height="100" rx="14" class="box" stroke-width="1.5"/>')
        b.append(f'<circle cx="68" cy="{y + 50}" r="26" class="f-{col}"/>')
        b.append(txt(68, y + 59, str(i + 1), 'on', 26, 'middle', 700))
        ix = 118                                             # left edge of the icon
        if i == 0:                                           # an open book
            b += [f'<path d="M{ix} {y + 30} Q{ix + 22} {y + 22} {ix + 40} {y + 32} V{y + 76} Q{ix + 22} {y + 66} {ix} {y + 74} Z" class="s-{col}" stroke-width="3"/>',
                  f'<path d="M{ix + 80} {y + 30} Q{ix + 58} {y + 22} {ix + 40} {y + 32} V{y + 76} Q{ix + 58} {y + 66} {ix + 80} {y + 74} Z" class="s-{col}" stroke-width="3"/>']
        elif i == 1:                                         # a heap of powder grains
            for gx, gy, size, _ in powder(76, 40, 26, seed=11):
                if abs(gx - 38) < 38 - gy * 0.75:            # keep the grains inside a heap shape
                    b.append(f'<circle cx="{ix + 2 + gx}" cy="{y + 78 - gy}" r="{size + 1.5}" class="f-{col}"/>')
            b.append(f'<line x1="{ix - 4}" y1="{y + 82}" x2="{ix + 84}" y2="{y + 82}" class="ln" stroke-width="2"/>')
        elif i == 2:                                         # a written proposal
            b.append(f'<path d="M{ix + 14} {y + 18} H{ix + 54} L{ix + 68} {y + 32} V{y + 84} H{ix + 14} Z" class="s-{col}" stroke-width="3"/>')
            b += [f'<line x1="{ix + 24}" y1="{y + 44 + 11 * k}" x2="{ix + 58}" y2="{y + 44 + 11 * k}" class="s-{col}" stroke-width="2.5"/>' for k in range(4)]
        else:                                                # layers built on a substrate
            b.append(f'<rect x="{ix - 4}" y="{y + 74}" width="92" height="12" rx="2" class="metal2"/>')
            for k, c in enumerate(('straw', 'bronze', 'violet', 'blue')):
                b.append(f'<rect x="{ix + 6 + 4 * k}" y="{y + 62 - 12 * k}" width="{72 - 8 * k}" height="10" rx="2" class="f-{c}"/>')
        b.append(txt(232, y + 60, label, size=28))
        if i < 3:                                            # arrow down to the next step
            b.append(f'<line x1="68" y1="{y + 104}" x2="68" y2="{y + 122}" class="ln" stroke-width="2" marker-end="url(#arrow)"/>')
    b.append(tag(548, note))
    return svg_doc(640, 570, b)


def svg_ttt(note):
    """P4: heat-treatment paths on a textbook TTT diagram. No temperatures, no times, no EN24 data."""
    b = ['<line x1="80" y1="24" x2="80" y2="420" class="ln" stroke-width="2"/>',        # temperature axis
         '<line x1="80" y1="420" x2="620" y2="420" class="ln" stroke-width="2"/>',       # time axis
         f'<text x="30" y="222" class="sub" font-size="22" text-anchor="middle" transform="rotate(-90 30 222)">{esc("Temperature")}</text>',
         txt(350, 452, 'Time (log scale)', 'sub', 22, 'middle')]
    for y, name in ((70, 'A1'), (345, 'Ms'), (395, 'Mf')):           # level lines, named left of the axis
        b += [f'<line x1="80" y1="{y}" x2="620" y2="{y}" class="dash"/>', txt(72, y + 7, name, 'sub', 20, 'end')]
    # transformation start and finish curves (the "C" shapes), smooth at the nose
    b += ['<path d="M560 92 C330 92 176 130 176 208 C176 286 330 322 560 322" class="ln" stroke-width="3"/>',
          '<path d="M560 126 C410 126 286 158 286 212 C286 266 410 298 560 298" class="ln" stroke-width="3" stroke-dasharray="10 6"/>',
          txt(568, 328, 'start', 'sub', 18), txt(568, 304, 'finish', 'sub', 18)]
    paths = (('Anneal', 'straw', 'M92 48 C300 52 440 110 540 232', ''),
             ('Normalise', 'bronze', 'M92 48 C170 110 230 220 360 414', ''),
             ('Quench', 'blue', 'M92 48 C104 190 112 330 122 414', ''),
             ('Temper', 'violet', 'M132 418 L150 276 L450 276 L468 414', ' stroke-dasharray="3 7" stroke-linecap="round"'))
    x = 60
    for label, col, d, extra in paths:                       # each path with its legend item: one group
        b.append(grp(label.lower(), [f'<path d="{d}" class="s-{col}" stroke-width="4"{extra} marker-end="url(#arrow-{col})"/>',
                                     f'<line x1="{x}" y1="496" x2="{x + 30}" y2="496" class="s-{col}" stroke-width="5"{extra}/>',
                                     txt(x + 38, 504, label, size=21)]))
        x += 38 + len(label) * 11 + 22                         # next legend item after this label
    b.append(tag(552, note))
    return svg_doc(640, 572, b)


# The numbered-step drawings: (index of the first step, heading, colour) for each group of steps.
STEP_GROUPS = {
    'workflow': ((0, 'Preparation', 'bronze'), (5, 'Characterisation', 'blue')),        # P6: steps 1-5 and 6-10
    'tem-prep': ((0, 'Mechanical preparation', 'bronze'), (5, 'Final thinning', 'blue')),   # P7: steps 1-5 and 6-7
}


def svg_workflow(steps, note, groups=STEP_GROUPS['workflow']):
    """P6 and P7: numbered steps, in order (P6: from a built part to a measured microstructure;
    P7: from a thin-film sample to an electron-transparent cross-section)."""
    b, y = [], 46
    centres = []
    for i, st in enumerate(steps):
        for start, heading, _ in groups:
            if i == start:
                b.append(txt(96, y, heading, 'mut mono', 19))      # right of the joining line
                y += 34
        col = groups[1][2] if i >= groups[1][0] else groups[0][2]
        cy = y + 6
        centres.append(cy)
        row = [f'<circle cx="58" cy="{cy}" r="20" class="f-{col}"/>',
               txt(58, cy + 7, str(i + 1), 'on', 19, 'middle', 700),
               txt(96, cy + 9, st['name'].split(' (')[0], size=24)]           # the name without the brackets
        how = 'hands-on' if 'hands-on' in st['text'] else 'data analysis' if 'data analysis' in st['text'] else ''
        if how:
            row.append(txt(612, cy + 7, how, 'mut mono', 16, 'end'))
        b.append(grp(f's{i + 1}', row))                       # one step: s1 ... s10
        y += 58
    for a, c in zip(centres, centres[1:]):                   # lines joining the numbered circles
        b.insert(0, f'<line x1="58" y1="{a + 20}" x2="58" y2="{c - 20}" class="ln" stroke-width="2"/>')
    b.append(tag(y + 18, note))
    return svg_doc(640, y + 40, b)


def svg_workflow_card(steps, note, groups=STEP_GROUPS['workflow']):
    """P6 and P7, small version for the project card: the same steps in two columns
    (first group left, second group right), so the words stay readable when small."""
    b = []
    for col, (start, heading, colour) in enumerate(groups):
        x = 34 + col * 312                                   # left edge of this column
        b.append(txt(x - 12, 44, heading, 'mut mono', 19))
        for j, st in enumerate(steps[start:start + 5]):
            cy = 84 + j * 48                                 # centre of the numbered circle
            if j:                                            # line up to the circle above
                b.append(f'<line x1="{x + 4}" y1="{cy - 28}" x2="{x + 4}" y2="{cy - 20}" class="ln" stroke-width="2"/>')
            b.append(f'<circle cx="{x + 4}" cy="{cy}" r="17" class="f-{colour}"/>')
            b.append(txt(x + 4, cy + 7, str(start + j + 1), 'on', 18, 'middle', 700))
            b.append(txt(x + 32, cy + 8, st['name'].split(' (')[0], size=22))
    b.append(tag(352, note))
    return svg_doc(640, 372, b)


def svg_warpage(note):
    """Package warpage in principle: a layered stack, flat at the stress-free temperature,
    bends after cooling because its layers shrink by different amounts. No sizes, no values."""
    x0, x1, xc = 70, 470, 270                                  # left end, right end, centre of the stack
    b = [txt(30, 44, 'At the stress-free temperature', 'mut mono', 19)]
    # flat stack: mould (with the die inside), redistribution layer (RDL), carrier
    b += [f'<rect x="{x0}" y="62" width="{x1 - x0}" height="44" rx="4" class="f-green" opacity="0.55"/>',
          f'<rect x="{xc - 70}" y="74" width="140" height="32" rx="3" class="metal2"/>',
          f'<rect x="{x0}" y="106" width="{x1 - x0}" height="9" class="f-bronze"/>',
          f'<rect x="{x0}" y="115" width="{x1 - x0}" height="26" rx="3" class="metal"/>']
    # labels: spread 30 apart so they never touch; each leader runs from its layer to its label
    for ax, ay, ly, label in ((x1 + 4, 72, 50, 'Mould'), (xc + 74, 90, 80, 'Die'),
                              (x1 + 4, 110, 110, 'RDL'), (x1 + 4, 128, 140, 'Carrier')):
        b += [f'<polyline points="{ax},{ay} {x1 + 24},{ly} {x1 + 32},{ly}" class="ln" stroke-width="1.5"/>',
              txt(x1 + 38, ly + 7, label, size=21)]
    # cooling arrow
    b += [f'<line x1="{xc}" y1="156" x2="{xc}" y2="206" class="s-blue" stroke-width="4" marker-end="url(#arrow-blue)"/>',
          txt(xc + 18, 190, 'Cooling', 'sub', 22)]
    b.append(txt(30, 246, 'After cooling: the stack bends (warpage)', 'mut mono', 19))
    # bent stack: each layer a curved band; the centre rises by the sag
    sag, top = 46, 306

    def band(y, h, cls, extra=''):
        return (f'<path d="M{x0} {y} Q{xc} {y - 2 * sag} {x1} {y} L{x1} {y + h} Q{xc} {y + h - 2 * sag} {x0} {y + h} Z" '
                f'class="{cls}"{extra}/>')
    b += [band(top, 44, 'f-green', ' opacity="0.55"'), band(top + 44, 9, 'f-bronze'), band(top + 53, 26, 'metal')]
    # the warpage: height of the centre above the line joining the ends
    b += [f'<line x1="{x0 - 10}" y1="{top + 79}" x2="{x1 + 10}" y2="{top + 79}" class="dash"/>',
          f'<line x1="{x1 + 40}" y1="{top + 79 - 4}" x2="{x1 + 40}" y2="{top + 79 - sag + 4}" class="ln" stroke-width="2" '
          'marker-start="url(#arrow)" marker-end="url(#arrow)"/>',
          f'<line x1="{xc}" y1="{top + 79 - sag}" x2="{x1 + 50}" y2="{top + 79 - sag}" class="dash"/>',
          txt(x1 + 58, top + 79 - sag / 2 + 8, 'Warpage', size=22), tag(426, note)]
    return svg_doc(640, 446, b)


# Two drawings for the experience page. They sit in a narrow column next to the text, so they
# are smaller (480 wide) with bigger letters than the project drawings, to stay readable.
def svg_xrd(note):
    """X-ray diffraction in principle: source, flat sample, detector, the angles θ and 2θ."""
    cx, cy, r = 240, 200, 170                                 # the point where the beam meets the sample
    c30, s30 = 0.866, 0.5                                     # cos and sin of 30 degrees (the angle θ drawn)
    sx, sy, dx = cx - r * c30, cy - r * s30, cx + r * c30     # source (left) and detector (right) centres
    b = [f'<line x1="{cx}" y1="{cy}" x2="{cx + 110 * c30:.1f}" y2="{cy + 110 * s30:.1f}" class="dash" stroke-width="1.5"/>',  # straight on
         f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{cx}" y2="{cy}" class="s-straw" stroke-width="4" marker-end="url(#arrow-straw)"/>',
         f'<line x1="{cx}" y1="{cy}" x2="{cx + 112 * c30:.1f}" y2="{cy - 112 * s30:.1f}" class="s-blue" stroke-width="4" marker-end="url(#arrow-blue)"/>',
         f'<rect x="{cx - 75}" y="{cy}" width="150" height="16" rx="3" class="metal"/>',                                  # sample
         f'<rect x="{sx - 40:.1f}" y="{sy - 20:.1f}" width="80" height="40" rx="7" class="metal2" transform="rotate(30 {sx:.1f} {sy:.1f})"/>',
         f'<rect x="{dx - 36:.1f}" y="{sy - 20:.1f}" width="72" height="40" rx="7" class="metal2" transform="rotate(-30 {dx:.1f} {sy:.1f})"/>']
    # the angles: θ on each side between the surface and the beam, 2θ between "straight on" and the diffracted beam
    b += [f'<path d="M{cx - 56} {cy} A56 56 0 0 1 {cx - 56 * c30:.1f} {cy - 56 * s30:.1f}" class="ln" stroke-width="2"/>',
          f'<path d="M{cx + 56} {cy} A56 56 0 0 0 {cx + 56 * c30:.1f} {cy - 56 * s30:.1f}" class="ln" stroke-width="2"/>',
          f'<path d="M{cx + 100 * c30:.1f} {cy + 100 * s30:.1f} A100 100 0 0 0 {cx + 100 * c30:.1f} {cy - 100 * s30:.1f}" class="ln" stroke-width="2"/>',
          txt(cx - 75, cy - 8, 'θ', size=28, anchor='middle'), txt(cx + 75, cy - 8, 'θ', size=28, anchor='middle'),
          txt(cx + 112, cy + 10, '2θ', size=28)]
    b += [txt(16, 62, 'X-ray source', size=28), txt(464, 62, 'Detector', size=28, anchor='end'),
          txt(cx - 12, cy + 52, 'Sample', size=28, anchor='middle'), tag(296, note)]
    return svg_doc(480, 316, b)


def svg_tem(note):
    """A transmission electron microscope in principle: the column, its lenses and the beam."""
    cx = 120                                                  # the column's axis
    rays = [(0, 70), (44, 135), (20, 225), (34, 280), (-22, 375), (-66, 455)]   # (distance from the axis, y)
    b = [f'<rect x="{cx - 82}" y="12" width="164" height="470" rx="18" class="box" stroke-width="1.5"/>']   # the column
    for side in (-1, 1):                                      # the beam: two edge rays, crossing below the objective lens
        pts = ' '.join(f'{cx + side * d},{y}' for d, y in rays)
        b.append(f'<polyline points="{pts}" class="s-straw" stroke-width="2.5" stroke-linejoin="round"/>')
    b += [f'<rect x="{cx - 36}" y="26" width="72" height="28" rx="6" class="metal2"/>',                 # electron gun
          f'<path d="M{cx - 14} 54 L{cx} 70 L{cx + 14} 54" class="s-straw" stroke-width="3"/>',
          f'<rect x="{cx - 60}" y="225" width="120" height="8" rx="2" class="f-bronze"/>',               # thin specimen
          f'<rect x="{cx - 76}" y="455" width="152" height="14" rx="3" class="f-green"/>']               # screen
    for y, rx in ((135, 56), (280, 56), (375, 48)):           # condenser, objective, projector lens
        b.append(f'<ellipse cx="{cx}" cy="{y}" rx="{rx}" ry="10" class="f-blue" opacity="0.6"/>')
    for x0, y, label in ((cx + 42, 40, 'Electron gun'), (cx + 58, 135, 'Condenser lens'), (cx + 34, 180, 'Electron beam'),
                         (cx + 62, 229, 'Thin specimen'), (cx + 58, 280, 'Objective lens'), (cx + 50, 375, 'Projector lens'),
                         (cx + 78, 462, 'Screen or camera')):
        b.append(f'<line x1="{x0}" y1="{y}" x2="214" y2="{y}" class="ln" stroke-width="1.5"/>')
        b.append(txt(222, y + 9, label, size=26))
    b.append(tag(512, note))
    return svg_doc(480, 530, b)


def schematic_svgs(cfg):
    """{kind: svg text} for every drawing used by a shown project or an experience entry."""
    out = {}
    for x in cfg['experience']:
        k, note = x.get('schematic', ''), cfg['labels']['schematic']
        if k == 'xrd':
            out[k] = svg_xrd(note)
        elif k == 'tem':
            out[k] = svg_tem(note)
    for p in shown(cfg['projects']):
        k = p.get('schematic', '')
        note = p.get('schematic_tag') or cfg['labels']['schematic']     # the mark in the drawing's corner
        if k == 'lded-head':
            out[k] = svg_lded_head(note)
        elif k == 'bead':
            out[k] = svg_bead(note)
        elif k == 'story':
            out[k] = svg_story(note)
        elif k == 'ttt':
            out[k] = svg_ttt(note)
        elif k == 'warpage':
            out[k] = svg_warpage(note)
        elif k in STEP_GROUPS:                       # P6 and P7: numbered steps
            out[k] = svg_workflow(p.get('steps', []), note, STEP_GROUPS[k])
            out[f'{k}-card'] = svg_workflow_card(p.get('steps', []), note, STEP_GROUPS[k])   # small two-column copy for the card
    return out


def svg_size(svg):
    """(width, height) from the first line of a drawing made above."""
    m = re.search(r'width="(\d+)" height="(\d+)"', svg)
    return int(m.group(1)), int(m.group(2))


# ---------------------------------------------- 4b. opening screen (home) ----
# The part at the bottom of the opening screen: a substrate plate with six deposited layers.
# Each layer is a row of overlapping beads, so the layer lines are wavy (the "fish-scale"
# look of a deposit cut open). Generic drawing: no values, no data.
# The same drawing is the still picture (phones, reduced motion, no JavaScript) and the
# shape the moving powder settles into (assets/js/hero.js reads the layer outlines).
HB_W, HB_H = 2400, 96             # drawing size; the page shows its middle part
HB_PLATE = 80                     # top edge of the substrate plate (y grows downwards)
HB_LAYER = 9                      # height of one layer
HB_BUMP = 3.6                     # how far a bead rises above its layer line
HB_BEAD = 36                      # width of one bead
HB_BEADS = 28                     # beads in the bottom layer; each layer above has one fewer
HB_LAYERS = 6


def num(v):
    """A short number for drawings: 12.0 -> "12", 2.40 -> "2.4"."""
    return f'{v:.2f}'.rstrip('0').rstrip('.')


def hero_build(note):
    """The still drawing (inline SVG) plus its small "schematic" note, for the home page."""
    w, k = HB_BEAD, HB_BUMP * 4 / 3            # k: control-point height that gives a bump of HB_BUMP
    x0 = HB_W / 2 - HB_BEADS * w / 2           # left end of the bottom layer (the part is centred)
    bump_right = f'c0,{num(-k)} {num(w)},{num(-k)} {num(w)},0'    # one bead, drawn left to right
    bump_left = f'c0,{num(-k)} {num(-w)},{num(-k)} {num(-w)},0'   # one bead, drawn right to left
    parts = [f'<rect class="hb-plate" x="0" y="{HB_PLATE}" width="{HB_W}" height="{HB_H - HB_PLATE}"/>',
             f'<rect class="hb-plate-top" x="0" y="{HB_PLATE}" width="{HB_W}" height="1.5"/>']
    for i in range(HB_LAYERS):
        n = HB_BEADS - i                       # beads in this layer
        xs = x0 + i * w / 2                    # each layer starts half a bead further in
        y = HB_PLATE - (i + 1) * HB_LAYER      # this layer's bead line
        if i == 0:                             # bottom edge: the flat top of the plate
            bottom = f'M{num(xs)},{HB_PLATE}h{num(n * w)}'
        else:                                  # bottom edge: the wavy top of the layer below,
            yb = HB_PLATE - i * HB_LAYER       # from the top of one bead to the top of another:
            bottom = (f'M{num(xs)},{num(yb - HB_BUMP)}'
                      f'c{num(w / 4)},0 {num(w / 2)},{num(k / 4)} {num(w / 2)},{num(3 * k / 4)}'     # half a bead down
                      + ''.join(bump_right for _ in range(n - 1))                                    # whole beads
                      + f'c0,{num(-k / 2)} {num(w / 4)},{num(-3 * k / 4)} {num(w / 2)},{num(-3 * k / 4)}')  # half up
        top = f'V{num(y)}' + ''.join(bump_left for _ in range(n)) + 'Z'   # up, then back along its own beads
        parts.append(f'<path class="hb-layer hb-{i + 1}" d="{bottom}{top}"/>')
    dots, s = [], 2026                         # powder above the part (still picture only)
    for _ in range(44):
        s = (s * 1103515245 + 12345) % 2147483648                 # repeatable "random" steps
        x = x0 + 40 + s % int(HB_BEADS * w - 80)
        s = (s * 1103515245 + 12345) % 2147483648
        y = 4 + s % 15
        s = (s * 1103515245 + 12345) % 2147483648
        dots.append(f'<circle class="hb-{1 + (s >> 8) % HB_LAYERS}" cx="{num(x)}" cy="{y}" r="{(1.1, 1.5, 1.9)[s % 3]}"/>')
    parts.append('<g class="hb-powder">' + ''.join(dots) + '</g>')
    svg = (f'<svg viewBox="0 0 {HB_W} {HB_H}" preserveAspectRatio="xMidYMax slice" focusable="false">'
           + ''.join(parts) + '</svg>')
    return (f'<div class="wrap hero-build" aria-hidden="true">\n    {svg}\n'
            f'    <p class="hero-build-note">{esc(note)}</p>\n  </div>')


def hero_layers_svg():
    """Background tile behind the opening screen: faint wavy layer lines (moves slowly with
    the mouse on large screens). Two rows, the second shifted by half a bead, so it repeats seamlessly."""
    w, k = 120, 8 * 4 / 3
    bump = f'c0,{num(-k)} {w},{num(-k)} {w},0'
    d = f'M0,15{bump}M-60,35{bump}M60,35{bump}'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 40" width="{w}" height="40">'
            f'<path d="{d}" fill="none" stroke="#8E8A82" stroke-width="1"/></svg>\n')


def grain_png(size=64):
    """A small square of grey noise, repeated over the opening screen as a faint grain.
    Grey only (one byte per pixel) and a fixed seed, so the file is small and never changes."""
    s, rows = 7, []
    for _ in range(size):
        row = bytearray(b'\0')                           # \0 = no row filter
        for _ in range(size):
            s = (s * 1103515245 + 12345) % 2147483648
            row.append(s >> 23)                          # 0-255
        rows.append(bytes(row))

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    head = struct.pack('>IIBBBBB', size, size, 8, 0, 0, 0, 0)    # 8 bits, colour type 0 = grey
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head)
            + chunk(b'IDAT', zlib.compress(b''.join(rows), 9)) + chunk(b'IEND', b''))


# Loads the moving opening screen, but only on large screens with a mouse and only when the
# visitor has not asked for reduced motion. Phones never download it. "fx" on <html> hides the
# still layers from the first paint, so they do not flash before the powder builds them (if the
# effect never starts, the CSS shows them again after 2.5 seconds).
# The same kind of gate for the 3D exploded view on the P1 page. "x3d-on" on <html> makes room
# for it from the first paint (a tall scroll track with a sticky stage), so nothing jumps when
# it starts. Three.js (two files) is asked for at once, in parallel with the view's own script.
X3D_GATE = ('<script>(function () {\n'
            "  var q = '(min-width: 52rem) and (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)';\n"
            "  if (!window.matchMedia || !matchMedia(q).matches || !('noModule' in HTMLScriptElement.prototype)) return;\n"
            "  document.documentElement.classList.add('x3d-on');\n"
            "  ['three.core.js', 'three.module.js'].forEach(function (f) {\n"
            "    var l = document.createElement('link');\n"
            "    l.rel = 'modulepreload';\n"
            "    l.href = '/assets/vendor/three/' + f;\n"
            '    document.head.appendChild(l);\n'
            '  });\n'
            "  var s = document.createElement('script');\n"
            "  s.type = 'module';\n"
            "  s.src = '/assets/js/%s.js?v=%s';\n"
            '  document.head.appendChild(s);\n'
            '})();</script>\n')

# Home only, set before the first paint (so nothing jumps):
# "story-on": large screens with IntersectionObserver get the story with one drawing beside the
#   steps (site.js switches it); others get each step with its own drawing.
# "brand-wait": the name in the header stays hidden while the big name of the opening screen is
#   on screen; site.js shows it ("brand-in") once that name has scrolled away.
STORY_GATE = ('<script>(function () {\n'
              '  var h = document.documentElement;\n'
              "  if (window.matchMedia && matchMedia('(min-width: 52rem)').matches && 'IntersectionObserver' in window) h.classList.add('story-on');\n"
              "  if ('IntersectionObserver' in window) h.classList.add('brand-wait');\n"
              '})();</script>\n')
# The same for pages with a story (Research, P3), without the header-name part
STORY_GATE_PAGE = STORY_GATE.replace("  if ('IntersectionObserver' in window) h.classList.add('brand-wait');\n", '')
# Home: only the header-name part (the story moved to the Research page)
BRAND_GATE = ('<script>(function () {\n'
              "  if ('IntersectionObserver' in window) document.documentElement.classList.add('brand-wait');\n"
              '})();</script>\n')

HERO_GATE = ('<script>(function () {\n'
             "  var q = '(min-width: 52rem) and (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)';\n"
             "  if (!window.matchMedia || !matchMedia(q).matches || !('noModule' in HTMLScriptElement.prototype)) return;\n"
             "  document.documentElement.classList.add('fx');\n"
             "  var s = document.createElement('script');\n"
             "  s.type = 'module';\n"
             "  s.src = '/assets/js/hero.js?v=%s';\n"
             '  document.head.appendChild(s);\n'
             '})();</script>\n')


# ======================================================= 5. HTML pieces =====
def esc(s):
    """Make a text safe for HTML: < > & " ' become codes."""
    return html.escape(s, quote=True)


DOI_IN_TEXT = re.compile(r'doi:(10\.\d{4,9}/[^\s<]+?)(?=[.,;:]?(?:\s|$))')


def inline(s):
    """Escape a text, turn every "doi:10...." in it into a link to doi.org,
    then link the names of [[official_links]]."""
    return LINKS(DOI_IN_TEXT.sub(lambda m: f'<a href="https://doi.org/{m.group(1)}">doi:{m.group(1)}</a>', esc(s)))


TAG = re.compile(r'(<a\b[^>]*>.*?</a>|<[^>]+>)', re.S)   # an existing link, or any other HTML tag

# People's names must not break across two lines ("Suresha S" | "J" on a phone).
# Two kinds of names are found: a title and a name ("Prof. Satyam Suwas", "Dr C. Siddaraju"),
# and initials before a surname ("K. T. Kashyap", "R. Praveen"). Inside them, each space
# becomes &nbsp; (a space the browser never breaks at).
NAME_WORD = r'(?:[A-Z][a-z]+|[A-Z]\.?)(?!\w)'             # "Satyam", "S", "C."
PERSON = re.compile(rf'(?<!\w)(?:Prof\.|Dr\.?)(?: {NAME_WORD}){{1,4}}'        # title + name
                    r'|(?<![\w.])(?:[A-Z]\. ){1,3}[A-Z][a-z]+(?!\w)')        # initials + surname


def keep_names(text):
    """Join the words of every person's name in a (plain, already escaped) text with &nbsp;."""
    return PERSON.sub(lambda m: m.group(0).replace(' ', '&nbsp;'), text)


class Linker:
    """Turns the names listed in [[official_links]] into links to their official websites.
    Each name is linked once per page (its first mention), so pages do not fill up with links."""

    def __init__(self, items=()):
        items = sorted(items, key=lambda d: -len(d['name']))   # longest first: "Department of X, IISc" before "IISc"
        self.urls = {esc(d['name']): d['url'] for d in items}
        # (?<!\w) and (?!\w): the name must stand alone, not be part of a longer word.
        # Between its words a normal space or &nbsp; (from keep_names) is accepted.
        self.pattern = (re.compile('|'.join(rf'(?<!\w){"(?: |&nbsp;)".join(map(re.escape, n.split(" ")))}(?!\w)'
                                            for n in self.urls)) if self.urls else None)
        self.seen = set()

    def new_page(self):
        self.seen = set()

    @contextmanager
    def own_links(self):
        """For one list entry (a job, a degree, an award, an event, a publication): inside it,
        every name is linked again, because readers jump straight to an entry instead of
        reading from the top. Afterwards the page continues with what it had linked before."""
        page_seen, self.seen = self.seen, set()
        try:
            yield
        finally:
            self.seen = page_seen

    def link(self, m):
        name = m.group(0)                                 # as written, maybe with &nbsp;
        key = name.replace('&nbsp;', ' ')                 # as listed in [[official_links]]
        if key in self.seen:
            return name                                   # already linked higher up on this page
        self.seen.add(key)
        return f'<a href="{esc(self.urls[key])}">{name}</a>'

    def __call__(self, html_text):
        """html_text is already escaped. Text inside tags and existing links is left alone.
        People's names are kept on one line first (keep_names), then the official names linked."""
        parts = TAG.split(html_text)                      # even positions: plain text; odd: tags
        return ''.join(p if i % 2 else self.pattern.sub(self.link, keep_names(p)) if self.pattern else keep_names(p)
                       for i, p in enumerate(parts))

    def url(self, name):
        return self.urls.get(esc(name), '')


LINKS = Linker()                                          # filled in main() from site.toml


def own_links(build):
    """Marks a function that builds one list entry: the entry links its own names."""
    def wrapper(*args, **kwargs):
        with LINKS.own_links():                           # LINKS is looked up at call time
            return build(*args, **kwargs)
    return wrapper


def slug(word):
    return word.replace(' ', '-')                      # "under review" -> "under-review" (CSS class)


def badge(status):
    return f'<span class="badge badge--{slug(status)}">{esc(status)}</span>'


def status_words(p):
    """The sentence next to the status badge, if there is one ("" = the badge alone)."""
    return f' <span>{esc(p["status_text"])}</span>' if p.get('status_text') else ''


def study_when(x, L):
    """Dates of an education entry: 'Aug 2022 – Jun 2026', or 'From Sep 2027' when only the start is known."""
    if x.get('start') and x.get('end'):
        return f'{x["start"]} – {x["end"]}'
    if x.get('start'):
        return f'{L["from_date"]} {x["start"]}'
    return x.get('end', '')


def span(start, end, present):
    """'Oct 2024' + '' -> 'Oct 2024 – present'."""
    return f'{start} – {end or present}' if start else ''


def more_link(href, L, what):
    """ "Read more →". Screen readers hear "Read more: <section>", so every link is clear on its own."""
    return (f'<a class="more-link" href="{href}">{esc(L["read_more"])}'
            f'<span class="visually-hidden">: {esc(what)}</span><span aria-hidden="true"> →</span></a>')


def copy_button(text, label, L):
    """A copy button. It is hidden until site.js runs, so without JavaScript nothing broken shows."""
    return (f'<button type="button" class="copy" data-copy="{esc(text)}" data-done="{esc(L["copied"])}" hidden>'
            f'{esc(label)}</button>')


# Education is part of the Experience page now ("Experience & education"); /education/ still works.
NAV = (('projects', '/projects/', 'nav_projects'), ('experience', '/experience/', 'nav_experience'),
       ('publications', '/publications/', 'nav_publications'),
       ('awards', '/awards-events/', 'nav_awards'), ('about', '/about/', 'nav_about'))


def nav(L, current, cv=''):
    here = ' aria-current="page"'                       # tells screen readers "this page"
    items = [f'        <li><a href="{href}"{here if key == current else ""}>{esc(L[label])}</a></li>'
             for key, href, label in NAV]
    if cv:                                              # the CV as a pill button, once the PDF exists
        items.append(f'        <li><a class="nav-cv" href="{esc(cv)}" download>{esc(L["nav_cv"])}</a></li>')
    return '\n'.join(items)


def link_list(cfg):
    return [(LINK_NAMES[k], v) for k, v in cfg['links'].items() if v]


def footer(cfg):
    p, L = cfg['profile'], cfg['labels']
    who = esc(p['name']) + (f' · {esc(p["location"])}' if p.get('location') else '')
    items = ''.join(f'<li><a href="{esc(u)}">{n}</a></li>' for n, u in link_list(cfg))
    updated = f'\n    <p class="updated">{esc(L["updated"])}: {esc(cfg["site"]["updated"])}</p>' if cfg['site'].get('updated') else ''
    return f'    <p>{who}</p>\n    <ul class="footer-links">{items}</ul>{updated}'


PLACEHOLDER_FILES = {'portrait': ('/assets/img/placeholder-portrait.svg', 400, 500),   # (address, width, height)
                     'photo': ('/assets/img/placeholder-photo.svg', 600, 400)}


def credit_line(v, L):
    """The visible caption under a real picture."""
    if v.get('temporary'):
        host = urlparse(v['source']).netloc
        via = 'Wikimedia Commons' if host.endswith('wikimedia.org') else host.removeprefix('www.')
        lic, lic_url = esc(v['licence']), LICENCES.get(v['licence'], '')
        if lic_url:                                    # CC licences: the name links to the licence text
            lic = f'<a href="{esc(lic_url)}">{lic}</a>'
        return (f'{esc(L["representative"])} — {esc(v["title"])}, {esc(v["author"])}, {lic}, '
                f'via <a href="{esc(v["source"])}">{esc(via)}</a>')
    return esc(v.get('credit', ''))


def picture(value, L, cls, shape='photo', indent='        ', lazy=True):
    """One picture spot.  ""            -> nothing at all (no empty box)
                          "placeholder" -> the drawing, captioned "Picture to come"
                          { file, ... } -> the real picture with its alt text and credit"""
    if not value or (value == PLACEHOLDER and not SHOW_PLACEHOLDERS):   # nothing, or a box hidden at launch
        return ''
    load = ' loading="lazy"' if lazy else ''
    if value == PLACEHOLDER:
        src, w, h = PLACEHOLDER_FILES[shape]
        # alt="" = blind readers skip the drawing; the caption under it says what it is
        return (f'{indent}<figure class="{cls} photo photo--placeholder">'
                f'<img src="{src}" width="{w}" height="{h}" alt=""{load}>'
                f'<figcaption>{esc(L["picture_to_come"])}</figcaption></figure>')
    w, h = image_size(SITE / value['file'].lstrip('/'))   # real size, so the page keeps its place
    return (f'{indent}<figure class="{cls} photo"{viewer_data(L)}><img src="{esc(value["file"])}" width="{w}" height="{h}" '
            f'alt="{esc(value["alt"])}"{load}><figcaption>{credit_line(value, L)}</figcaption></figure>')


def viewer_data(L):
    """The words site.js needs to show a picture larger (the picture viewer): the button name,
    Close, Previous, Next and "Photo n of total". Without JavaScript these do nothing."""
    return ''.join(f' data-{k}="{esc(L[f"photo_{k}"])}"' for k in ('open', 'close', 'prev', 'next', 'count'))


def own_photo(value):
    """True for Praveen's own photo (not "", not the placeholder, not a temporary picture)."""
    return isinstance(value, dict) and not value.get('temporary')


def entry_photos(x):
    """Praveen's own photos of one award or event, in order: image (when it is his own photo),
    then everything in images. Temporary pictures and "placeholder" are not counted."""
    first = [x['image']] if own_photo(x.get('image')) else []
    return first + [v for v in x.get('images', []) if own_photo(v)]


def deck_html(photos, L, indent='        '):
    """Two or more photos of one award or event, as a stacked deck: the first photo in front,
    the edges of the others just behind it, and a small "4 photos" label on top (site.css).
    A click on the front photo opens the picture viewer, which steps through this deck only
    (site.js). Every photo keeps its alt text and its credit, so screen readers hear them all.
    Without JavaScript the same list shows as one large photo with small ones under it."""
    cards = []
    for v in photos:
        w, h = image_size(SITE / v['file'].lstrip('/'))
        cards.append(f'{indent}    <li><figure class="photo deck-card"{viewer_data(L)}><img src="{esc(v["file"])}" '
                     f'width="{w}" height="{h}" alt="{esc(v["alt"])}" loading="lazy">'
                     f'<figcaption>{credit_line(v, L)}</figcaption></figure></li>')
    count = esc(L['photo_deck'].replace('{total}', str(len(photos))))
    return (f'{indent}<div class="entry-photo deck" style="--n: {len(photos)}">\n'      # --n: how many cards (site.css)
            f'{indent}  <ul class="deck-stack">\n' + '\n'.join(cards) + f'\n{indent}  </ul>\n'
            f'{indent}  <p class="deck-count" aria-hidden="true">{count}</p>\n'        # the list already says how many
            f'{indent}</div>')


def video_html(v, L, lang, indent='    '):
    """One of Praveen's own videos: the browser's own player (play, pause, volume, full screen,
    subtitles) on top of a still picture. preload="none": nothing of the video is downloaded
    until play is pressed, so the page stays fast and costs no mobile data. Never plays by itself.
    The caption gives the title, the summary, then length, size and credit in small letters.
    Inside <video>: what very old browsers show instead (a link to the file)."""
    path = SITE / v['file'].lstrip('/')
    info = mp4_info(path) or {}
    w, h = info.get('width') or 0, info.get('height') or 0
    if not (w and h) and v.get('poster'):               # no size in the file: take the poster's
        w, h = image_size(SITE / v['poster'].lstrip('/'))
    w, h = (w, h) if w and h else (1280, 720)           # still nothing: the usual 16:9
    poster = f' poster="{esc(v["poster"])}"' if v.get('poster') else ''
    # aspect-ratio: the box keeps the video's own shape from the start; without it a poster of
    # another shape would set the box, and the page would jump when play is pressed
    track = (f'\n{indent}    <track kind="captions" src="{esc(v["captions"])}" srclang="{esc(lang)}" '
             f'label="{esc(L["video_captions"])}">') if v.get('captions') else ''
    secs = int(info.get("seconds") or 0)                 # whole seconds, rounded down as the player shows them
    meta = [f'{secs // 60}:{secs % 60:02d}'] if secs else []
    meta.append(f'MP4, {max(1, round(mb(path)))} MB')
    if v.get('credit'):
        meta.append(esc(v['credit']))
    summary = f' {inline(v["summary"])}' if v.get('summary') else ''
    return (f'{indent}<figure class="video">\n'
            f'{indent}  <video controls preload="none" playsinline width="{w}" height="{h}" style="aspect-ratio: {w} / {h}"{poster}>\n'
            f'{indent}    <source src="{esc(v["file"])}" type="video/mp4">{track}\n'
            f'{indent}    <p>{esc(L["video_fallback"])} <a href="{esc(v["file"])}">{esc(v["title"])} (MP4)</a></p>\n'
            f'{indent}  </video>\n'
            f'{indent}  <figcaption><strong>{esc(v["title"])}</strong>{summary}'
            f'<span class="video-meta">{" · ".join(meta)}</span></figcaption>\n'
            f'{indent}</figure>')


def chips(items, indent='      '):
    return '\n'.join(f'{indent}<li>{esc(t)}</li>' for t in items)


def section(key, heading, body):
    """One part of a page with its own heading (h2)."""
    return (f'  <section class="block" aria-labelledby="{key}-title">\n'
            f'    <h2 id="{key}-title">{esc(heading)}</h2>\n{body}\n  </section>')


def drawing(x, cls, indent='        ', lazy=True):
    """The labelled drawing ("schematic, not data") named by x['schematic'], with its caption.
    alt="" because the caption right under the drawing describes it in full.
    lazy=False for a drawing near the top of a page: the browser fetches it at once."""
    k = x.get('schematic', '')
    if not k:
        return ''
    w, h = SCHEMATIC_SIZES[k]
    load = ' loading="lazy"' if lazy else ''
    return (f'{indent}<figure class="{cls}"><img src="/assets/img/schematics/{k}.svg" width="{w}" height="{h}" alt=""{load}>'
            f'<figcaption>{inline(x["schematic_caption"])}</figcaption></figure>')


def scope_svg(svg, scope):
    """A drawing put straight into the page: its <style> rules would apply to the whole page,
    so every rule gets the box around the drawing in front (".bg" becomes ".pick-art .bg")."""
    def fix(m):
        css = re.sub(r'(^|[{}])([^{}@]+)\{',
                     lambda r: r.group(1) + ','.join(f'{scope} {s.strip()}' for s in r.group(2).split(',')) + '{',
                     m.group(1))
        return f'<style>{css}</style>'
    return re.sub(r'<style>(.*?)</style>', fix, svg, count=1, flags=re.S)


def pick_items(p):
    """[(key, name, text, common mistake)] for the "pick a part" view, and whether it steps
    through (P6: the steps, each with its common mistake when there is one)."""
    if p['schematic'] in STEP_DRAWINGS:
        return [(f's{i}', st['name'], st['text'], st.get('mistake', '')) for i, st in enumerate(p.get('steps', []), 1)], True
    return [(d['key'], d['name'], d.get('text', ''), '') for d in p.get('explore', [])], False


def pick_html(p, L):
    """The lead drawing as part of the page (inline), so pick.js can light up one part.
    Without JavaScript it is the same picture with its caption; the names and texts follow as
    a list (P6: hidden, because the Steps section lists the same steps). pick.js turns the list
    into buttons and one text box."""
    k = p['schematic']
    items, steps = pick_items(p)
    svg = scope_svg(SCHEMATIC_SVGS[k], '.pick-art').strip()
    svg = svg.replace('<svg ', '<svg aria-hidden="true" focusable="false" ', 1)   # the caption describes it
    notes = ''.join(f'<div data-key="{esc(key)}"><dt>{esc(name)}</dt>' + (f'<dd>{inline(text)}</dd>' if text else '')
                    + (f'<dd class="pick-mistake"><strong>{esc(L["common_mistake"])}:</strong> {inline(mistake)}</dd>' if mistake else '')
                    + '</div>' for key, name, text, mistake in items)
    hidden = ' hidden' if steps or not any(text for _, _, text, _ in items) else ''   # nothing to add to the caption
    data = (f' data-label="{esc(L["explore_label"])}" data-all="{esc(L["explore_all"])}" data-hint="{esc(L["explore_hint"])}"')
    if steps:
        data += (f' data-steps="{esc(L["step_of"])}" data-prev="{esc(L["step_prev"])}" data-next="{esc(L["step_next"])}"')
    return (f'  <div class="pick"{data}>\n'
            '    <figure class="schematic schematic--lead pick-view">\n'
            f'      <div class="pick-art">{svg}</div>\n'
            f'      <figcaption>{inline(p["schematic_caption"])}</figcaption>\n'
            '    </figure>\n'
            f'    <dl class="pick-notes"{hidden}>{notes}</dl>\n  </div>')


def interactive(p, L):
    """The lead drawing with room for its moving version (P1: the 3D exploded head).
    Without the moving version (phones, reduced motion, no JavaScript) this is exactly the
    still drawing with its caption. The labels, hint and tag stay hidden until lded3d.js runs;
    they are real text, so screen readers read them; the 3D picture itself is aria-hidden."""
    k = p['schematic']
    w, h = SCHEMATIC_SIZES[k]
    labels = ''.join(f'<li data-part="{key}">{esc(name)}</li>' for key, name in LDED_PARTS)
    return ('  <div class="x3d">\n'
            '    <figure class="schematic schematic--lead x3d-view">\n'
            '      <div class="x3d-stage">\n'
            f'        <img src="/assets/img/schematics/{k}.svg" width="{w}" height="{h}" alt="">\n'
            f'        <ol class="x3d-labels" hidden>{labels}</ol>\n'
            f'        <p class="x3d-hint" hidden>{esc(L["interactive_hint"])}</p>\n'
            f'        <p class="x3d-tag" hidden>{esc(L["schematic"])}</p>\n'
            '      </div>\n'
            f'      <figcaption>{inline(p["schematic_caption"])}</figcaption>\n'
            '    </figure>\n  </div>')


def entry(lines, x, L, ident=''):
    """One list entry (experience, education, award, event). With a picture, the text and the
    picture sit side by side on wide screens (the picture goes below on phones).
    A real or temporary picture comes first; without one, the entry's drawing (if it has one).
    Awards and events with two or more own photos (image + images) show them as a deck."""
    id_attr = f' id="{ident}"' if ident else ''
    photos = entry_photos(x)
    if len(photos) > 1:
        pic = deck_html(photos, L)
    else:                                                    # one own photo, else image as written
        pic = picture(photos[0] if photos else x.get('image', ''), L, 'entry-photo')
    kind = 'entry--photo'
    if not pic and x.get('schematic'):
        pic, kind = drawing(x, 'entry-photo schematic'), 'entry--photo entry--drawing'
    if not pic:
        return f'      <li class="entry"{id_attr}>\n' + '\n'.join(lines) + '\n      </li>'
    body = '\n'.join('  ' + s for s in lines)               # indent the text one step more
    return (f'      <li class="entry {kind}"{id_attr}>\n        <div class="entry-body">\n{body}\n        </div>\n'
            f'{pic}\n      </li>')


def link_row(label, links):
    """'Projects: A · B' under an entry; links = [(address, text)]."""
    if not links:
        return []
    items = ' · '.join(f'<a href="{href}">{keep_names(esc(text))}</a>' for href, text in links)
    return [f'        <p class="entry-links"><span>{esc(label)}:</span> {items}</p>']


def by_id(items):
    return {x['id']: x for x in items}


def project_links(cfg, ids):
    """[(address, short title)] for the shown projects among ids, in the order of site.toml."""
    return [(f'/projects/{p["id"]}/', p['short_title']) for p in shown(cfg['projects']) if p['id'] in ids]


def event_links(cfg, ids):
    return [(f'/awards-events/#{e["id"]}', e['title']) for e in shown(cfg.get('events', [])) if e['id'] in ids]


# ---------------------------------------------------------- publications ----
def pub_label(b):
    """The name shown for a publication: its title, or its description while it has none.
    No full stop at the end (review R14); citation() adds one back where a citation needs it."""
    return (b.get('title') or b.get('description')).rstrip('.')


def venue_parts(b, italic, plain):
    """The 'In <book> (eds. ...), pages. Publisher, year.' or '<journal> volume(issue), date.' line.
    italic(text) and plain(text) say how the pieces are written (HTML or plain text)."""
    v, details, year = b.get('venue', ''), b.get('details', ''), b.get('year', '')
    year = year if year and year not in details else ''
    if not v:
        rest = ', '.join(plain(x) for x in (details, year) if x)
        return rest + '.' if rest else ''
    if b.get('type', '').startswith('Book chapter'):
        s = 'In ' + italic(v)
        if b.get('editors'):
            s += f' (eds. {plain(b["editors"])})'
        rest = ', '.join(plain(x) for x in (details, year) if x)
        return s + (', ' + rest if rest else '') + '.'
    s = italic(v) + (' ' + plain(details) if details else '')
    return s + (', ' + plain(year) if year else '') + '.'


def citation(b):
    """The citation as plain text, for the "Copy citation" button (written as published)."""
    title = pub_label(b)
    parts = [b['authors'] + '.'] if b.get('authors') else []
    parts.append(title if title.endswith(('.', '?', '!')) else title + '.')
    venue = venue_parts(b, lambda t: t, lambda t: t)
    if venue:
        parts.append(venue)
    if b.get('doi'):
        parts.append('doi:' + b['doi'])
    return ' '.join(parts)


def authors_html(authors, me):
    return esc(authors).replace(esc(me), f'<strong>{esc(me)}</strong>')     # my name in bold


@own_links
def pub_entry(b, me, L):
    rows = []
    if b.get('authors'):
        rows.append(f'<p class="pub-authors">{LINKS(authors_html(b["authors"], me))}</p>')
    rows.append(f'<p class="pub-title">{esc(pub_label(b))}</p>')
    venue = venue_parts(b, lambda t: f'<i>{esc(t)}</i>', lambda t: LINKS(esc(t)))
    if venue:
        rows.append(f'<p class="pub-venue">{venue}</p>')
    if b.get('summary'):
        rows.append(f'<p class="pub-summary">{inline(b["summary"])}</p>')
    meta = [esc(b['type'])] if b.get('type') else []
    if b.get('doi'):
        meta.append(f'<a href="https://doi.org/{esc(b["doi"])}">doi:{esc(b["doi"])}</a>')
    if b.get('link'):
        meta.append(f'<a href="{esc(b["link"])}">{esc(b["link"])}</a>')
    if meta:
        rows.append(f'<p class="pub-meta">{" · ".join(meta)}</p>')
    if b.get('title') and b['status'] != 'in preparation':      # only a real citation can be copied
        rows.append(f'<p class="pub-copy">{copy_button(citation(b), L["copy_citation"], L)}</p>')
    data = f' data-type="{esc(b.get("type", ""))}" data-year="{esc(b.get("year", ""))}"'
    return f'      <li class="pub" id="{b["id"]}"{data}>\n' + ''.join(f'        {r}\n' for r in rows) + '      </li>'


# ======================================================== 6. the pages ======
def fill(template, **values):
    """Put the values into templates/<template>.html: each $placeholder is replaced."""
    text = (TEMPLATES / f'{template}.html').read_text(encoding='utf-8')
    try:
        return Template(text).substitute(values)
    except KeyError as e:
        say('ERROR', f'templates/{template}.html uses ${e.args[0]}, which the generator does not fill.')
    except ValueError as e:
        say('ERROR', f'templates/{template}.html has a stray $ sign ({e}); write $$ for a real $.')
    sys.exit(1)


def labels(L):
    return {f'label_{k}': esc(v) for k, v in L.items()}   # every label as $label_<key>


def page(cfg, path, title, description, main, current='', extra_head='', index=True):
    """Wrap one page's main part in the shared frame (templates/base.html)."""
    site, L = cfg['site'], cfg['labels']
    url = site['url'] + path
    head = f'<link rel="canonical" href="{esc(url)}">\n' if index else '<meta name="robots" content="noindex">\n'
    return fill('base', lang=esc(site.get('language') or 'en'), title=esc(title),
                description=esc(description), author=esc(cfg['profile']['name']), canonical=head,
                site_name=esc(site['title']), url=esc(url),
                og_image=esc(site['url'] + '/assets/img/og-image.png'),
                og_image_alt=esc(site.get('og_image_alt', '')), css_version=CSS_VERSION,
                js_version=JS_VERSION, extra_head=extra_head, nav=nav(L, current, cfg['profile'].get('cv_file', '')),
                main=main.rstrip('\n'), footer=footer(cfg), **labels(L))


def inner_page(cfg, path, current, title, body, intro='', description=''):
    """An inner page with the generic layout (templates/page.html)."""
    main = fill('page', title=esc(title), intro=intro, body=body)
    return page(cfg, path, f'{title} — {cfg["site"]["title"]}', description or cfg['site']['description'],
                main, current=current)


def first_sentence(text):
    return text.split('. ')[0].rstrip('.') + '.' if text else ''


# ------------------------------------------------------------------ home ----
# The four drawings of the "From powder to part" story (home page). They are written straight
# into the page (inline SVG) and coloured by site.css (classes st-...), so they follow dark and
# light mode. Generic and textbook-level: no sizes, no values. Each part that moves when its stage
# becomes active carries style="--d: ..." (its delay); site.css holds the movements.
def _rng(seed):
    """Repeatable "random" numbers from 0 to 1 (the same drawing on every build)."""
    s = seed
    while True:
        s = (s * 1103515245 + 12345) % 2147483648
        yield s / 2147483648


def stage_powder():
    r, b = _rng(11), []
    for i in range(78):                                     # a heap: higher in the middle
        x = 70 + next(r) * 340
        top = 268 - 70 * max(0.0, 1 - ((x - 240) / 170) ** 2)
        y = top + next(r) * (268 - top)
        rad = 5 + next(r) * 5
        cls = ('st-g1', 'st-g2', 'st-g3')[i % 3]
        b.append(f'<circle class="{cls}" cx="{num(x)}" cy="{num(y)}" r="{num(rad)}" style="--d:{num(next(r) * 0.3)}s"/>')
    for i in range(12):                                     # a few grains still falling
        x = 170 + next(r) * 140
        y = 60 + next(r) * 110
        b.append(f'<circle class="st-g{1 + i % 3} st-fall" cx="{num(x)}" cy="{num(y)}" r="{num(4 + next(r) * 4)}" '
                 f'style="--d:{num(0.1 + next(r) * 0.3)}s"/>')
    b.append('<rect class="st-plate" x="50" y="272" width="380" height="14" rx="4"/>')
    return b


def stage_part():
    b = ['<rect class="st-plate" x="50" y="252" width="380" height="40" rx="6"/>']
    for i in range(6):                                      # six layers, each a little narrower
        x, w, y = 100 + i * 14, 280 - i * 28, 252 - (i + 1) * 26
        b.append(f'<rect class="st-layer st-l{i + 1}" x="{x}" y="{y}" width="{w}" height="24" rx="12" style="--d:{num(i * 0.07)}s"/>')
    b.append('<path class="st-nozzle" d="M296 34h40l-12 34h-16z"/>')                # nozzle over the top layer
    b.append('<line class="st-beam" x1="316" y1="68" x2="316" y2="96"/>')
    return b


def stage_structure():
    b = ['<defs><clipPath id="st-lens"><circle cx="318" cy="160" r="118"/></clipPath></defs>']
    for i in range(4):                                      # the small part, left
        b.append(f'<rect class="st-layer st-l{i + 2}" x="{50 + i * 8}" y="{232 - (i + 1) * 18}" width="{124 - i * 16}" height="17" rx="8"/>')
    b.append('<rect class="st-plate" x="40" y="232" width="144" height="26" rx="4"/>')
    b.append('<circle class="st-spot" cx="112" cy="188" r="13"/>')
    b.append('<path class="st-guide" d="M122 179L246 60M122 197L246 260"/>')       # from the spot to the lens
    g = ['<circle class="st-lensbg" cx="318" cy="160" r="118"/>']
    for k in range(-14, 16):                                # columnar grains: near-vertical lines
        x = 318 + k * 17
        g.append(f'<line class="st-grain" x1="{x}" y1="36" x2="{x + 10}" y2="284"/>')
    for row, y in enumerate(range(64, 290, 34)):            # melt-pool boundaries: rows of arcs
        x0 = 186 + (row % 2) * 30
        arcs = ''.join(f'M{x},{y}a30,20 0 0 0 60,0' for x in range(x0, 460, 60))
        g.append(f'<path class="st-pool" d="{arcs}"/>')
    b.append('<g class="st-zoom"><g clip-path="url(#st-lens)">' + ''.join(g) + '</g>'
             '<circle class="st-lensrim" cx="318" cy="160" r="118"/></g>')
    return b


def stage_property():
    b = ['<rect class="st-plate" x="40" y="206" width="300" height="76" rx="6"/>',
         '<path class="st-dent" d="M150 206L180 226L210 206Z"/>']                    # the dent the indenter leaves
    b.append('<g class="st-indenter"><rect class="st-shaft" x="166" y="40" width="28" height="104" rx="4"/>'
             '<path class="st-tip" d="M150 144h60l-30 52z"/></g>')
    b.append('<g class="st-print"><path class="st-imp" d="M400 92l44 44l-44 44l-44-44z"/>'   # seen from above
             '<path class="st-diag" d="M356 136h88M400 92v88"/>'
             '<text class="st-text" x="452" y="141">d1</text><text class="st-text" x="393" y="200">d2</text></g>')
    return b


STAGES = (stage_powder, stage_part, stage_structure, stage_property)


def stage_svg(i, extra='', uid='a'):
    """Stage i (1-4) as inline SVG; aria-hidden because the step's text says what it shows.
    Each drawing is on the page twice (step panel and sticky frame): uid keeps its ids unique."""
    body = ''.join(STAGES[i - 1]())
    body = body.replace('id="st-lens"', f'id="st-lens-{uid}"').replace('url(#st-lens)', f'url(#st-lens-{uid})')
    return (f'<svg class="story-art story-art--{i}{extra}" viewBox="0 0 480 320" aria-hidden="true" '
            f'focusable="false">{body}</svg>')


def story_section(heading, rows, tag, home=True):
    """A scroll story: steps with a drawing each. Large screens (story-on): one drawing stays
    beside the text and changes with the step being read (site.js). Phones and no JavaScript:
    each step shows its own drawing. rows = [(label, text, links html, drawing(i, active, uid))].
    Used twice: the home page ("From powder to part") and the P3 page (the project in four steps)."""
    items = []
    for i, (label, text, links, art) in enumerate(rows, 1):
        text = f'        <p class="story-text">{inline(text)}</p>\n' if text else ''
        links = f'        <ul class="story-projects">{links}</ul>\n' if links else ''
        items.append(f'      <li class="story-step story-step--{i}" data-stage="{i}">\n'
                     f'        <div class="story-pic">{art(i, "", "a")}</div>\n'
                     f'        <p class="story-num" aria-hidden="true">0{i}</p>\n'
                     f'        <h3 class="story-label">{esc(label)}</h3>\n{text}{links}      </li>')
    arts = ''.join(art(i, ' is-active' if i == 1 else '', 'b') for i, (_, _, _, art) in enumerate(rows, 1))
    grid = ('    <div class="story-grid">\n'
            f'      <div class="story-visual" aria-hidden="true"><div class="story-frame">{arts}</div>'
            f'<p class="story-tag">{esc(tag)}</p></div>\n'
            '      <ol class="story-steps">\n' + '\n'.join(items) + '\n      </ol>\n    </div>\n')
    if home:
        return ('<section class="story" aria-labelledby="story-title">\n  <div class="wrap">\n'
                f'    <h2 id="story-title" class="story-title">{esc(heading)}</h2>\n{grid}  </div>\n</section>')
    return ('  <section class="block story story--project" aria-labelledby="story-title">\n'
            f'    <h2 id="story-title">{esc(heading)}</h2>\n{grid}  </section>')


def research_story(cfg):
    """'From powder to part' on the Research page: the four stages with the approved lines."""
    steps = cfg.get('strip', [])
    if not steps:
        return ''
    L, rows = cfg['labels'], []
    for s in steps[:4]:
        links = ''.join(f'<li><a href="{href}">{esc(text)}</a></li>' for href, text in project_links(cfg, s.get('projects', [])))
        rows.append((s['label'], s.get('text', ''), links, lambda i, extra, uid: stage_svg(i, extra, uid)))
    return story_section(L['strip_heading'], rows, L['schematic'], home=False)


# P3 (undergraduate major project): the project in four steps, one small drawing each.
# Same colours as the home stages (st-* in site.css); ps-grow / ps-drop say what moves.
def p3_literature():
    b = ['<path class="ps-ink ps-straw" d="M240 92 Q190 70 112 82 V248 Q190 236 240 258 Z"/>',      # left page
         '<path class="ps-ink ps-straw" d="M240 92 Q290 70 368 82 V248 Q290 236 240 258 Z"/>']      # right page
    for k in range(5):                                       # text lines, written one after another
        y = 112 + k * 26
        b.append(f'<line class="ps-line ps-grow" x1="132" y1="{y}" x2="{218 - (k % 2) * 18}" y2="{y + 3}" style="--d:{num(k * 0.07)}s"/>')
        b.append(f'<line class="ps-line ps-grow" x1="262" y1="{y + 3}" x2="{348 - (k % 3) * 14}" y2="{y}" style="--d:{num(0.35 + k * 0.05)}s"/>')
    return b


def p3_powder():
    b = ['<path class="ps-ink ps-bronze" d="M176 92 H304 V102 Q324 112 324 136 V262 Q324 280 306 280 H174 Q156 280 156 262 V136 Q156 112 176 102 Z"/>',
         '<rect class="ps-ink ps-bronze" x="186" y="66" width="108" height="26" rx="6"/>']           # jar and lid
    r = _rng(23)
    for i in range(46):                                      # grains filling the jar from the bottom
        x = 176 + next(r) * 128
        y = 266 - next(r) * 118
        b.append(f'<circle class="st-g{1 + i % 3} ps-drop" cx="{num(x)}" cy="{num(y)}" r="{num(5 + next(r) * 4)}" style="--d:{num(next(r) * 0.3)}s"/>')
    return b


def p3_proposal():
    b = ['<path class="ps-ink ps-violet" d="M150 54 H294 L334 94 V284 H150 Z"/>', '<path class="ps-ink ps-violet" d="M294 54 V94 H334"/>']
    for k in range(7):                                       # the written lines
        w = (150, 132, 150, 108, 150, 140, 90)[k]
        b.append(f'<line class="ps-line ps-grow" x1="174" y1="{116 + k * 22}" x2="{174 + w}" y2="{116 + k * 22}" style="--d:{num(k * 0.06)}s"/>')
    return b


def p3_builds():
    b = ['<rect class="st-plate" x="60" y="256" width="360" height="30" rx="6"/>']
    for j, x0 in enumerate((92, 196, 300)):                  # three small test blocks, built layer by layer
        for k in range(3 + j):
            b.append(f'<rect class="st-layer st-l{1 + k} ps-grow" x="{x0}" y="{232 - k * 24}" width="88" height="22" rx="10" '
                     f'style="--d:{num(j * 0.12 + k * 0.06)}s"/>')
    return b


P3_DRAWINGS = (p3_literature, p3_powder, p3_proposal, p3_builds)


def p3_svg(i, extra='', uid=''):
    return (f'<svg class="story-art ps-art ps-art--{i}{extra}" viewBox="0 0 480 320" aria-hidden="true" '
            f'focusable="false">{"".join(P3_DRAWINGS[i - 1]())}</svg>')


def project_story_html(p, L):
    """P3: the scroll story in place of the lead drawing. The step names (and one line each,
    once approved) come from the project's [[projects.explore]] items."""
    rows = [(d['name'], d.get('text', ''), '', p3_svg) for d in p.get('explore', [])[:4]]
    return story_section(L['project_story_heading'], rows, p.get('schematic_tag') or L['schematic'], home=False)


def section_head(key, heading, links):
    """A home section's heading with its "Read more →" link(s) on the right."""
    return (f'    <div class="section-head">\n      <h2 id="{key}-title">{esc(heading)}</h2>\n'
            f'      <p class="more">{" ".join(links)}</p>\n    </div>')


def area_links(cfg, a):
    """The links under one "What I work on" tile: its projects, then its experience entries."""
    rows = project_links(cfg, a.get('projects', []))
    rows += [(f'/experience/#{x["id"]}', x['short']) for x in cfg['experience'] if x['id'] in a.get('experience', [])]
    return rows


def home_areas(cfg):
    """"What I work on": three tiles (Processing, Characterisation, Simulation and data), each
    with its links, and the one "Looking ahead" line under them."""
    L, areas = cfg['labels'], cfg.get('areas', [])
    if not areas:
        return ''
    tiles = []
    for a in areas:
        links = ''.join(f'<li><a href="{href}">{esc(text)}</a></li>' for href, text in area_links(cfg, a))
        tiles.append(f'      <li class="area">\n        <h3 class="area-title">{esc(a["title"])}</h3>\n'
                     + (f'        <p class="area-text">{inline(a["text"])}</p>\n' if a.get('text') else '')
                     + (f'        <ul class="area-links">{links}</ul>\n' if links else '') + '      </li>')
    ahead = cfg['home'].get('looking_ahead', '')
    ahead = (f'    <p class="ahead"><span class="now-label">{esc(L["looking_ahead"])}</span> {inline(ahead)}</p>\n'
             if ahead else '')
    return ('<section class="home-section areas" aria-labelledby="areas-title">\n  <div class="wrap">\n'
            f'    <h2 id="areas-title">{esc(L["areas_heading"])}</h2>\n'
            '    <ul class="area-grid">\n' + '\n'.join(tiles) + '\n    </ul>\n' + ahead + '  </div>\n</section>')


def home_projects(cfg):
    """"Selected work": the main project on a sand panel, two equal cards, then smaller cards."""
    L, home = cfg['labels'], cfg['home']
    by_id = {x['id']: x for x in shown(cfg['projects'])}
    main_p = by_id.get(home.get('featured_project', ''))
    band = ('    <div class="band">\n' + feature_block(main_p, L) + '\n    </div>\n') if main_p else ''
    def cards(ids, cls, **kw):
        items = [project_card(by_id[i], L, level=3, **kw) for i in ids if i in by_id]
        return f'    <ul class="card-grid {cls}">\n' + '\n'.join(items) + '\n    </ul>\n' if items else ''
    return ('<section class="home-section home-projects" aria-labelledby="projects-title">\n  <div class="wrap">\n'
            + section_head('projects', L['selected_heading'],
                           [f'<a class="more-link" href="/projects/">{esc(L["all_research"])}<span aria-hidden="true"> →</span></a>']) + '\n'
            + band + cards(home.get('selected', []), 'card-grid--two')
            + cards(home.get('more', []), 'card-grid--small', thumb=False, extra=' card--small') + '  </div>\n</section>')


MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')


def month_key(text):
    """'Oct 2024' -> 202410 (for sorting newest first); no date -> 0 (goes last)."""
    try:
        mon, year = text.split()
        return int(year) * 100 + MONTHS.index(mon[:3]) + 1
    except ValueError:
        return 0


def journey_html(cfg):
    """Experience and education on one timeline, newest first; the line fills as it scrolls in."""
    L, rows = cfg['labels'], []
    for x in cfg['experience']:
        rows.append((month_key(x['start']), 'work', span(x['start'], x.get('end', ''), L['present']),
                     f'/experience/#{x["id"]}', x['short'], x['place'], not x.get('end')))
    for x in cfg['education']:                         # education sits on the Experience page too
        rows.append((month_key(x.get('start', '')), 'study', study_when(x, L), f'/experience/#{x["id"]}', x['degree'], x['place'], bool(x.get('start')) and not x.get('end')))
    # current or still to come (a start date but no end date) first, each group newest first
    rows.sort(key=lambda r: (not r[0] or not r[6], -r[0]))
    items = []
    for _, kind, when, href, title, place, _ in rows:
        date = f'<p class="journey-date">{esc(when)}</p>' if when else ''
        items.append(f'      <li class="journey-item journey-item--{kind}">{date}'
                     f'<h3 class="journey-title"><a href="{href}">{esc(title)}</a></h3>'
                     f'<p class="journey-place">{esc(place)}</p></li>')     # plain text: the linked names are one click away
    links = [f'<a class="more-link" href="/experience/">{esc(L["journey_heading"])}<span aria-hidden="true"> →</span></a>']
    return ('<section class="home-section journey" aria-labelledby="journey-title">\n  <div class="wrap">\n'
            + section_head('journey', L['journey_heading'], links) + '\n'
            '    <div class="journey-wrap">\n      <span class="journey-fill" aria-hidden="true"></span>\n'
            '      <ol class="journey-line">\n' + '\n'.join(items) + '\n      </ol>\n    </div>\n  </div>\n</section>')


def card_list(rows, cls='card-list'):
    return f'      <ul class="{cls}">\n' + '\n'.join(f'        <li>{r}</li>' for r in rows) + '\n      </ul>'


def feature_block(p, L):
    """Home: the main project inside the projects card: its drawing, title, summary and status."""
    lines = ['      <div class="feature">']
    if p.get('schematic'):
        w, h = SCHEMATIC_SIZES[p['schematic']]
        lines.append(f'        <img class="feature-thumb" src="/assets/img/schematics/{p["schematic"]}.svg" '
                     f'width="{w}" height="{h}" alt="" loading="lazy">')        # alt="": the title says what it is
    lines.append('        <div class="feature-text">')
    lines.append(f'          <p class="card-flag">{esc(L["featured"])}</p>')
    lines.append(f'          <h3 class="feature-title"><a href="/projects/{p["id"]}/">{esc(p["short_title"])}</a></h3>')
    lines.append(f'          <p class="feature-summary">{esc(p["summary"])}</p>')
    if p.get('status'):
        lines.append(f'          <p class="status">{badge(p["status"])}{status_words(p)}</p>')
    lines.append('        </div>\n      </div>')
    return '\n'.join(lines)


def home_list(key, heading, href, rows):
    """A short home section: heading, "More →" link, and a plain list (publications, awards)."""
    items = '\n'.join(f'      <li>{r}</li>' for r in rows)
    return (f'<section class="home-section home-{key}" aria-labelledby="{key}-title">\n  <div class="wrap">\n'
            + section_head(key, heading, [f'<a class="more-link" href="{href}">{esc(heading)}<span aria-hidden="true"> →</span></a>'])
            + f'\n    <ul class="home-list">\n{items}\n    </ul>\n  </div>\n</section>')


def home_publications(cfg):
    L = cfg['labels']
    rows = [f'{badge(b["status"])} <a href="/publications/#{b["id"]}">{esc(pub_label(b))}</a>' for b in cfg['publications']]
    return home_list('publications', L['publications_heading'], '/publications/', rows)


def home_awards(cfg):
    L = cfg['labels']
    rows = [f'<span class="home-date">{esc(a.get("date", ""))}</span> {esc(a["title"])}'
            for a in cfg['awards'] if a['kind'] in ('award', 'grant')]
    return home_list('awards', L['awards_heading'], '/awards-events/', rows) if rows else ''


def home_skills(cfg):
    """The skills strip: each group on one line, its items as small labels."""
    L = cfg['labels']
    groups = '\n'.join(f'      <div class="skill-line">\n        <h3>{esc(s["group"])}</h3>\n'
                       f'        <ul class="chips">\n{chips(s["items"], "          ")}\n        </ul>\n      </div>'
                       for s in cfg['skills'])
    return ('<section class="home-section home-skills" aria-labelledby="skills-title">\n  <div class="wrap">\n'
            + section_head('skills', L['skills_heading'], [more_link('/about/#skills-title', L, L['skills_heading'])])
            + f'\n    <div class="skill-lines">\n{groups}\n    </div>\n  </div>\n</section>')


def home_talk(cfg):
    """The deep-olive band at the end of home: what I am open to, the e-mail, CV and links."""
    p, L = cfg['profile'], cfg['labels']
    out = [f'    <h2 id="talk-title">{esc(L["talk_heading"])}</h2>']
    if cfg['home'].get('contact_text'):
        out.append(f'    <p class="talk-text">{inline(cfg["home"]["contact_text"])}</p>')
    if p.get('email'):
        out.append(f'    <p class="talk-mail"><span class="email">{esc(p["email"])}</span> {copy_button(p["email"], L["copy_email"], L)}</p>')
    buttons = []
    if p.get('cv_file'):
        buttons.append(f'      <li><a class="button button--main" href="{esc(p["cv_file"])}" download>{esc(L["cv_button"])}</a></li>')
    buttons += [f'      <li><a class="button" href="{esc(u)}">{n}</a></li>' for n, u in link_list(cfg)]
    if buttons:
        out.append('    <ul class="buttons">\n' + '\n'.join(buttons) + '\n    </ul>')
    return ('<section class="talk" aria-labelledby="talk-title">\n  <div class="wrap">\n'
            + '\n'.join(out) + '\n  </div>\n</section>')


def hero_actions(cfg):
    """The buttons on the opening screen: CV (once it exists), Copy e-mail, LinkedIn, ORCID."""
    p, L = cfg['profile'], cfg['labels']
    items = []
    if p.get('cv_file'):
        items.append(f'<li><a class="button button--main" href="{esc(p["cv_file"])}" download>{esc(L["cv_button"])}</a></li>')
    if p.get('email'):
        # Until the CV exists, Copy e-mail is the one filled (main) button: one clear first action
        main = '' if p.get('cv_file') else ' button--main'
        copy = copy_button(p['email'], L['copy_email'], L).replace('class="copy"', f'class="copy button{main}"', 1)
        items.append(f'<li>{copy}</li>')
    items += [f'<li><a class="button" href="{esc(u)}">{n}</a></li>' for n, u in link_list(cfg) if n in ('LinkedIn', 'ORCID')]
    return f'      <ul class="buttons hero-buttons">{"".join(items)}</ul>' if items else ''


def person_json(cfg):
    """Facts for search engines (schema.org), all taken from site.toml."""
    p = cfg['profile']
    person = {'@context': 'https://schema.org', '@type': 'Person', 'name': p['name'],
              'url': cfg['site']['url'] + '/', 'description': p['headline']}
    if cfg['experience']:
        person['jobTitle'] = cfg['experience'][0]['role']
    for key, kind, prop in (('affiliation', 'Organization', 'affiliation'), ('alumni_of', 'CollegeOrUniversity', 'alumniOf')):
        if p.get(key):
            org = {'@type': kind, 'name': p[key]}
            if LINKS.url(p[key]):
                org['url'] = LINKS.url(p[key])
            person[prop] = org
    if p.get('languages'):
        person['knowsLanguage'] = p['languages']
    person['sameAs'] = [u for _, u in link_list(cfg)]
    ld = json.dumps(person, ensure_ascii=False).replace('</', '<\\/')
    return f'<script type="application/ld+json">{ld}</script>\n'


def home_page(cfg):
    LINKS.new_page()
    p, L = cfg['profile'], cfg['labels']
    now = (f'      <p class="now"><span class="now-label">{esc(L["now"])}</span> {LINKS(esc(p["now"]))}</p>'
           if p.get('now') else '')
    if p.get('next'):                                  # where I go next, under the Now line
        now += (f'\n      <p class="now now--next"><span class="now-label">{esc(L["next"])}</span> {LINKS(esc(p["next"]))}</p>')
    photo = picture(p.get('photo', ''), L, 'hero-photo', 'portrait', '    ', lazy=False)
    # Page order (plan v1.3, PART 2): who I am -> what I work on -> proof -> credentials -> contact
    main = fill('home', name=esc(p['name']), headline=esc(p['headline']), now=now, photo=photo,
                hero_class='hero-grid' if photo else 'hero-grid hero-grid--text',   # text only: one column
                actions=hero_actions(cfg), areas=home_areas(cfg), projects=home_projects(cfg),
                journey=journey_html(cfg), publications=home_publications(cfg), skills=home_skills(cfg),
                awards=home_awards(cfg), talk=home_talk(cfg))
    return page(cfg, '/', cfg['site'].get('home_title') or cfg['site']['title'],
                cfg['site']['description'], main, extra_head=person_json(cfg) + BRAND_GATE)


# -------------------------------------------------------------- projects ----
def project_card(p, L, featured=False, level=2, extra='', thumb=True):
    # the grey line above the title: kind and dates; the dates never break over two lines
    meta = [esc(x) for x in (p.get('kind', ''),) if x]
    if p.get('dates'):
        meta.append(f'<span class="nowrap">{esc(p["dates"])}</span>')
    cls = 'card' + (f' card--{p["status"]}' if p.get('status') else ' card--method') + (' card--featured' if featured else '') + extra
    lines = [f'      <li class="{cls}">']
    if p.get('schematic') and thumb:
        k = p['schematic']
        if f'{k}-card' in SCHEMATIC_SIZES:              # a smaller copy made for cards (P6 workflow)
            k = f'{k}-card'
        w, h = SCHEMATIC_SIZES[k]
        # The main card's drawing is the largest thing on the screen at load (Lighthouse "LCP"):
        # it loads at once. The other drawings wait until they are scrolled near ("lazy").
        load = '' if featured else ' loading="lazy"'
        lines.append(f'        <img class="card-thumb" src="/assets/img/schematics/{k}.svg" '
                     f'width="{w}" height="{h}" alt=""{load}>')
    lines.append('        <div class="card-body">')        # the text, beside the drawing on the main card
    if featured:
        lines.append(f'        <p class="card-flag">{esc(L["featured"])}</p>')
    if meta:
        lines.append(f'        <p class="card-meta">{" · ".join(meta)}</p>')
    lines.append(f'        <h{level} class="card-title"><a href="/projects/{p["id"]}/">{esc(p["short_title"])}</a></h{level}>')
    lines.append(f'        <p class="card-summary">{esc(p["summary"])}</p>')
    if p.get('status'):
        lines.append(f'        <p class="status">{badge(p["status"])}{status_words(p)}</p>')
    lines.append('        </div>\n      </li>')
    return '\n'.join(lines)


def projects_page(cfg):
    """Research: a short intro, the "From powder to part" story, then the projects grouped by
    area (Processing, Characterisation, Simulation and data). A project listed under several
    areas shows under the first; the main project comes first in its group."""
    LINKS.new_page()
    L, featured = cfg['labels'], cfg['home'].get('featured_project', '')
    projects, placed, parts = shown(cfg['projects']), set(), []
    groups = [(a['title'], a.get('projects', [])) for a in cfg.get('areas', [])]
    groups.append((L['all_projects'], [x['id'] for x in projects]))          # anything not in an area
    for title, ids in groups:
        items = [x for x in projects if x['id'] in ids and x['id'] not in placed]
        if not items:
            continue
        placed |= {x['id'] for x in items}
        items.sort(key=lambda x: x['id'] != featured)                           # the main project first
        parts.append(section(f'area-{slug(title)}', title, '    <ul class="card-grid card-grid--projects">\n'
                             + '\n'.join(project_card(x, L, x['id'] == featured, level=3) for x in items) + '\n    </ul>'))
    story = research_story(cfg)
    intro = f'    <p class="lead prose">{esc(L["research_intro"])}</p>' if L.get('research_intro') else ''
    main = fill('page', title=esc(L['projects_heading']), intro=intro, body='\n'.join(x for x in (story, *parts) if x))
    return page(cfg, '/projects/', f'{L["projects_heading"]} — {cfg["site"]["title"]}', cfg['site']['description'],
                main, current='projects', extra_head=STORY_GATE_PAGE if story else '')


def related_html(cfg, p, L):
    """Links to everything connected with this project, in both directions."""
    pid = p['id']
    proj = set(p.get('projects', [])) | {x['id'] for x in cfg['projects'] if pid in x.get('projects', [])}
    proj.discard(pid)
    exp = set(p.get('experience', [])) | {x['id'] for x in cfg['experience'] if pid in x.get('projects', [])}
    groups = [(L['related_projects'], project_links(cfg, proj)),
              (L['related_experience'], [(f'/experience/#{x["id"]}', x['short']) for x in cfg['experience'] if x['id'] in exp]),
              (L['related_education'], [(f'/experience/#{x["id"]}', x['degree']) for x in cfg['education'] if pid in x.get('projects', [])]),
              (L['related_events'], event_links(cfg, p.get('events', []))),
              (L['related_publications'], [(f'/publications/#{b["id"]}', pub_label(b)) for b in cfg['publications']
                                           if b['id'] in p.get('publications', [])])]
    rows = []
    for label, links in groups:
        if links:
            items = ''.join(f'<li><a href="{href}">{esc(text)}</a></li>' for href, text in links)
            rows.append(f'      <dt>{esc(label)}</dt>\n      <dd><ul>{items}</ul></dd>')
    return '    <dl class="related">\n' + '\n'.join(rows) + '\n    </dl>' if rows else ''


def project_page(cfg, i):
    LINKS.new_page()
    projects, L = shown(cfg['projects']), cfg['labels']
    p = projects[i]
    parts = [f'  <p class="lead prose">{inline(p["summary"])}</p>']                        # overview
    # Page order: the project's own drawing leads (later the interactive view takes its place);
    # a photo (real or temporary) follows the method, where it shows the process described there.
    extra = ''
    if p.get('schematic') in INTERACTIVES:            # a moving version exists (P1: the 3D head)
        parts.append(interactive(p, L))
        extra = X3D_GATE % (INTERACTIVES[p['schematic']], LDED_VERSION)
    elif p.get('schematic') in STORIES and p.get('explore'):   # P3: the project as a scroll story
        parts.append(project_story_html(p, L))
        extra = STORY_GATE_PAGE
    elif p.get('schematic') in PICKS:                 # P2, P4, P6: pick a part in the drawing
        parts.append(pick_html(p, L))
        extra = f'<script src="/assets/js/pick.js?v={PICK_VERSION}" defer></script>'
    elif p.get('schematic'):
        parts.append(drawing(p, 'schematic schematic--lead', indent='  ', lazy=False))
    if p.get('videos'):                               # his own videos, right after the drawing
        parts.append(section('videos', L['videos_heading'],
                             '\n'.join(video_html(v, L, cfg['site'].get('language', 'en')) for v in p['videos'])))
    image = picture(p.get('image', ''), L, 'page-photo', indent='    ')
    first_section = len(parts)                        # parts from here on are text sections
    if p.get('problem'):
        parts.append(section('problem', L['problem'], f'    <p class="prose">{inline(p["problem"])}</p>'))
    if p.get('role') or p.get('details'):
        body = [f'    <p class="prose">{inline(p["role"])}</p>'] if p.get('role') else []
        if p.get('details'):
            body.append('    <dl class="facts prose">\n' + '\n'.join(
                f'      <dt>{esc(d["label"])}</dt>\n      <dd>{inline(d["text"])}</dd>' for d in p['details']) + '\n    </dl>')
        parts.append(section('role', L['role'], '\n'.join(body)))
    if p.get('methods'):
        parts.append(section('method', L['methods'], '    <ul class="prose list">\n'
                             + '\n'.join(f'      <li>{inline(m)}</li>' for m in p['methods']) + '\n    </ul>'))
    if p.get('steps'):
        rows = '\n'.join(f'      <li><strong>{esc(s["name"])}</strong> <span>{inline(s["text"])}</span>'
                         + (f' <span class="step-mistake"><em>{esc(L["common_mistake"])}:</em> {inline(s["mistake"])}</span>' if s.get('mistake') else '')
                         + '</li>' for s in p['steps'])
        parts.append(section('steps', L['steps'], f'    <ol class="steps prose">\n{rows}\n    </ol>'))
    if image:
        # The photo and the text section just before it (usually Method) form a pair: on wide
        # screens the photo sits beside that text instead of below it (site.css ".with-photo").
        before = parts.pop() if len(parts) > first_section else ''
        parts.append('  <div class="with-photo">\n' + (before + '\n' if before else '') + image + '\n  </div>')
    if p.get('status') or p.get('not_shown') or p.get('link'):
        body = []
        if p.get('status'):
            body.append(f'    <p class="status">{badge(p["status"])}{status_words(p)}</p>')
        if p.get('not_shown'):
            body.append(f'    <p class="note prose"><strong>{esc(L["not_shown"])}:</strong> {inline(p["not_shown"])}</p>')
        if p.get('link'):
            body.append(f'    <p><strong>{esc(L["link"])}:</strong> <a href="{esc(p["link"])}">{esc(p["link"])}</a></p>')
        parts.append(section('status', L['status'], '\n'.join(body)))
    if p.get('learned'):
        parts.append(section('learned', L['learned'], '    <ul class="prose list">\n'
                             + '\n'.join(f'      <li>{inline(t)}</li>' for t in p['learned']) + '\n    </ul>'))
    if p.get('people'):
        parts.append(section('people', L['people'], '    <ul class="prose list">\n'
                             + '\n'.join(f'      <li>{inline(t)}</li>' for t in p['people']) + '\n    </ul>'))
    rel = related_html(cfg, p, L)
    if rel:
        parts.append(section('related', L['related'], rel))
    pager = []
    if i > 0:
        q = projects[i - 1]
        pager.append(f'    <a class="prev" href="/projects/{q["id"]}/"><span>{esc(L["previous_project"])}</span>'
                     f'<strong>{esc(q["short_title"])}</strong></a>')
    if i + 1 < len(projects):
        q = projects[i + 1]
        pager.append(f'    <a class="next" href="/projects/{q["id"]}/"><span>{esc(L["next_project"])}</span>'
                     f'<strong>{esc(q["short_title"])}</strong></a>')
    meta = ' · '.join(x for x in (p.get('kind', ''), p.get('dates', '')) if x)
    main = fill('project', title=esc(p['title']),
                kind=f'    <p class="page-kind">{esc(meta)}</p>' if meta else '',
                sections='\n'.join(parts), pager='\n'.join(pager), **labels(L))
    return page(cfg, f'/projects/{p["id"]}/', f'{p["short_title"]} — {cfg["site"]["title"]}', p['summary'],
                main, current='projects', extra_head=extra)


# ------------------------------------------------- experience, education ----
@own_links
def experience_entry(cfg, x, L):
    meta = [span(x['start'], x.get('end', ''), L['present'])]
    if x.get('supervisor'):
        meta.append(f'{L["supervisor"]}: {x["supervisor"]}')
    lines = [f'        <h3 class="entry-title">{esc(x["role"])}</h3>',
             f'        <p class="entry-place">{LINKS(esc(x["place"]))}</p>',
             f'        <p class="entry-meta">{LINKS(esc(" · ".join(m for m in meta if m)))}</p>']
    if x.get('programme'):
        lines.append(f'        <p class="entry-meta">{esc(L["programme"])}: {LINKS(esc(x["programme"]))}</p>')
    lines += [f'        <p class="entry-text">{inline(t)}</p>' for t in x.get('text', [])]
    lines += link_row(L['related_projects'], project_links(cfg, x.get('projects', [])))
    lines += link_row(L['related_events'], event_links(cfg, x.get('events', [])))
    return entry(lines, x, L, x['id'])


def experience_page(cfg):
    """Experience & education: current roles first, then the degrees (one page since v1.3)."""
    LINKS.new_page()
    L = cfg['labels']
    work = section('work', L['experience_heading'], '    <ol class="entries">\n'
                   + '\n'.join(experience_entry(cfg, x, L) for x in cfg['experience']) + '\n    </ol>')
    study = section('study', L['education_heading'], '    <ol class="entries">\n'
                    + '\n'.join(education_entry(cfg, x, L) for x in cfg['education']) + '\n    </ol>')
    study = study.replace('<section class="block"', '<section class="block" id="education"', 1)   # old /education/ links land here
    return inner_page(cfg, '/experience/', 'experience', L['journey_heading'], work + '\n' + study)


@own_links
def education_entry(cfg, x, L):
    lines = [f'        <h3 class="entry-title">{esc(x["degree"])}</h3>', f'        <p class="entry-place">{LINKS(esc(x["place"]))}</p>']
    when = study_when(x, L)
    if when:
        lines.append(f'        <p class="entry-meta">{esc(when)}</p>')
    if x.get('details'):
        lines.append(f'        <p class="entry-text">{esc(" · ".join(x["details"]))}</p>')
    if x.get('coursework'):
        lines.append(f'        <p class="entry-text">{esc(L["coursework"])}:</p>')
        lines.append('        <ul>' + ''.join(f'<li>{esc(c)}</li>' for c in x['coursework']) + '</ul>')
    if x.get('guide'):
        lines.append(f'        <p class="entry-text">{esc(L["guide"])}: {LINKS(esc(x["guide"]))}</p>')
    lines += link_row(L['related_projects'], project_links(cfg, x.get('projects', [])))
    return entry(lines, x, L, x['id'])


# /education/ keeps working: it forwards to the education part of the Experience page, keeping
# any #entry in the address (/education/#be-mech -> /experience/#be-mech). Without JavaScript the
# meta refresh forwards; the visible link is there for anyone whose browser does neither.
EDU_FORWARD = ('<script>location.replace(\'/experience/\' + (location.hash || \'#education\'));</script>\n'
               '<meta http-equiv="refresh" content="0; url=/experience/#education">\n')


def education_page(cfg):
    LINKS.new_page()
    L = cfg['labels']
    body = (f'  <p class="prose">{esc(L["education_moved"])} '
            f'<a href="/experience/#education">{esc(L["journey_heading"])}</a></p>')
    main = fill('page', title=esc(L['education_heading']), intro='', body=body)
    return page(cfg, '/education/', f'{L["education_heading"]} — {cfg["site"]["title"]}', cfg['site']['description'],
                main, current='experience', extra_head=EDU_FORWARD, index=False)


# ---------------------------------------------------------- publications ----
def filters_html(pubs, L):
    """Type and year filters (shown by site.js) once there are enough publications."""
    if len(pubs) < FILTER_MIN:
        return ''
    def select(name, label, values):
        opts = f'<option value="">{esc(L["filter_all"])}</option>' + ''.join(f'<option>{esc(v)}</option>' for v in values)
        return f'<label>{esc(label)} <select name="{name}">{opts}</select></label>'
    types = sorted({b['type'] for b in pubs if b.get('type')})
    years = sorted({b['year'] for b in pubs if b.get('year')}, reverse=True)
    return (f'  <form class="filters" data-filters hidden>{select("ftype", L["filter_type"], types)} '
            f'{select("fyear", L["filter_year"], years)}</form>')


def publications_page(cfg):
    LINKS.new_page()
    L, me = cfg['labels'], cfg['publications_page']['my_name']
    titles = {'published': L['published'], 'under review': L['under_review'], 'in preparation': L['in_preparation']}
    groups = []
    for status in PUB_STATUS:                           # Published, then Under review, then In preparation
        items = [b for b in cfg['publications'] if b['status'] == status]
        if items:
            key = slug(status)
            groups.append(f'  <section class="pub-group" aria-labelledby="{key}-title">\n'
                          f'    <h2 id="{key}-title">{esc(titles[status])}</h2>\n'
                          f'    <ol class="pub-list">\n' + '\n'.join(pub_entry(b, me, L) for b in items)
                          + '\n    </ol>\n  </section>')
    note = cfg['publications_page'].get('name_note', '')
    intro = f'    <p class="note prose">{esc(note)}</p>' if note else ''
    body = '\n'.join(x for x in (filters_html(cfg['publications'], L), *groups) if x)
    return inner_page(cfg, '/publications/', 'publications', L['publications_heading'], body, intro, note)


# ------------------------------------------------------ awards and events ----
@own_links
def award_entry(cfg, a, L):
    meta = ' · '.join(x for x in (a.get('date', ''), a.get('note', '')) if x)
    lines = [f'        <h3>{LINKS(esc(a["title"]))}</h3>']
    if a.get('by'):
        lines.append(f'        <p class="entry-place">{LINKS(esc(a["by"]))}</p>')
    if meta:
        lines.append(f'        <p class="entry-meta">{esc(meta)}</p>')
    lines += link_row(L['related_events'], event_links(cfg, a.get('events', [])))
    return entry(lines, a, L)


@own_links
def event_entry(e, L):
    lines = [f'        <p class="timeline-date">{esc(e["date"])}</p>',
             f'        <h3>{LINKS(esc(e["title"]))}</h3>']
    where = ' · '.join(x for x in (e.get('where', ''), e.get('part', '')) if x)
    if where:
        lines.append(f'        <p class="entry-place">{LINKS(esc(where))}</p>')
    return entry(lines, e, L, e['id'])


def gallery_html(items, L):
    """The "Photos" grid at the top of Awards & events: Praveen's own photos of the awards,
    memberships and events, in page order. Each tile names the entry it belongs to (and the
    date) and keeps the photographer's credit; site.js lets each one open larger, with Previous
    and Next between the photos of the grid."""
    tiles = []
    for x, v in ((x, v) for x in items for v in entry_photos(x)):   # every own photo of every entry
        w, h = image_size(SITE / v['file'].lstrip('/'))
        name = esc(x['title'])
        if x.get('id'):                                   # events have an id: the tile name links to the entry
            name = f'<a href="#{esc(x["id"])}">{name}</a>'
        when = f' <span class="gallery-date">{esc(x["date"])}</span>' if x.get('date') else ''
        credit = f'<span class="gallery-credit">{credit_line(v, L)}</span>' if v.get('credit') else ''
        tiles.append(f'      <li><figure class="photo gallery-photo"{viewer_data(L)}><img src="{esc(v["file"])}" '
                     f'width="{w}" height="{h}" alt="{esc(v["alt"])}" loading="lazy">'
                     f'<figcaption>{name}{when}{credit}</figcaption></figure></li>')
    return section('photos', L['photos_heading'], '    <ul class="gallery">\n' + '\n'.join(tiles) + '\n    </ul>')


def awards_events_page(cfg):
    LINKS.new_page()
    L = cfg['labels']
    groups = [(('award', 'grant'), 'awards', L['awards_heading']), (('membership',), 'memberships', L['memberships_heading'])]
    awards = [a for kinds, _, _ in groups for a in cfg['awards'] if a['kind'] in kinds]
    events = shown(cfg.get('events', []))
    # Own photos stay beside their entry (two or more: a deck). Only with PHOTO_GRID = True and
    # GALLERY_MIN or more own photos do they move into one "Photos" grid at the top (their entries
    # then show no picture, so no photo appears twice). Temporary pictures and "Picture to come"
    # always stay beside their entry.
    own = [x for x in awards + events if entry_photos(x)]
    gallery = PHOTO_GRID and sum(len(entry_photos(x)) for x in own) >= GALLERY_MIN
    def plain(x):
        return {**x, 'image': '', 'images': []} if gallery and entry_photos(x) else x
    parts = [gallery_html(own, L)] if gallery else []
    for kinds, key, heading in groups:
        items = [a for a in cfg['awards'] if a['kind'] in kinds]
        if items:                                         # nothing of this kind: no empty heading
            parts.append(section(key, heading, '    <ol class="entries">\n'
                                 + '\n'.join(award_entry(cfg, plain(a), L) for a in items) + '\n    </ol>'))
    if events:
        parts.append(section('events', L['events_heading'], '    <ol class="entries timeline">\n'
                             + '\n'.join(event_entry(plain(e), L) for e in events) + '\n    </ol>'))
    return inner_page(cfg, '/awards-events/', 'awards', L['awards_events_heading'], '\n'.join(parts))


# ----------------------------------------------------------------- about ----
def contact_html(cfg, L):
    p = cfg['profile']
    rows = []
    if p.get('email'):          # text with a copy button, not a mailto: link (decided in the content file)
        rows.append(f'      <dt>{esc(L["email"])}</dt><dd><span class="email">{esc(p["email"])}</span> '
                    f'{copy_button(p["email"], L["copy_email"], L)}</dd>')
    if p.get('location'):
        rows.append(f'      <dt>{esc(L["location"])}</dt><dd>{esc(p["location"])}</dd>')
    buttons = []
    if p.get('cv_file'):
        buttons.append(f'      <li><a class="button" href="{esc(p["cv_file"])}" download>{esc(L["cv_button"])}</a></li>')
    buttons += [f'      <li><a class="button" href="{esc(u)}">{n}</a></li>' for n, u in link_list(cfg)]
    out = []
    if rows:
        out.append('    <dl class="contact-list">\n' + '\n'.join(rows) + '\n    </dl>')
    if buttons:
        out.append('    <ul class="buttons">\n' + '\n'.join(buttons) + '\n    </ul>')
    return '\n'.join(out)


def about_page(cfg):
    LINKS.new_page()
    p, L = cfg['profile'], cfg['labels']
    about = p.get('about', [])
    photo = picture(p.get('photo', ''), L, 'about-photo', 'portrait', '  ')
    parts = [f'  <div class="{"about-intro" if photo else "about-intro about-intro--text"}">\n  <div class="prose">\n'
             + '\n'.join(f'    <p>{inline(t)}</p>' for t in about) + f'\n  </div>\n{photo}\n  </div>']
    if p.get('mentors'):
        parts.append(section('mentors', L['mentors_heading'], f'    <p class="prose">{inline(p["mentors"])}</p>'))
    if p.get('interests'):
        parts.append(section('interests', L['interests_heading'], f'    <ul class="chips">\n{chips(p["interests"])}\n    </ul>'))
    skills = '\n'.join(f'      <div class="skill-group">\n        <h3>{esc(s["group"])}</h3>\n'
                       f'        <ul class="chips">\n{chips(s["items"], "          ")}\n        </ul>\n      </div>'
                       for s in cfg['skills'])
    parts.append(section('skills', L['skills_heading'], f'    <div class="skill-groups">\n{skills}\n    </div>'))
    if p.get('languages'):
        parts.append(section('languages', L['languages_heading'], f'    <ul class="chips">\n{chips(p["languages"])}\n    </ul>'))
    if p.get('behind_work'):
        parts.append(section('behind', L['behind_heading'], '    <ul class="prose list">\n'
                             + '\n'.join(f'      <li>{inline(t)}</li>' for t in p['behind_work']) + '\n    </ul>'))
    contact = contact_html(cfg, L)
    if contact:
        parts.append(section('contact', L['contact_heading'], contact).replace(
            '<section class="block"', '<section class="block" id="contact"', 1))
    loc = f'    <p class="page-kind">{esc(L["location"])}: {esc(p["location"])}</p>' if p.get('location') else ''
    return inner_page(cfg, '/about/', 'about', L['about_heading'], '\n'.join(parts), loc,
                      first_sentence(about[0]) if about else '')


# The 404 page: a small terminal under the message. "404" in ASCII letters (a common
# "figlet" style), each line one temper colour, bottom straw to top blue, like the built layers.
ASCII_404 = (r' _  _     ___    _  _   ',
             r'| || |   / _ \  | || |  ',
             r'| || |_ | | | | | || |_ ',
             r'|__   _|| | | | |__   _|',
             r'   | |  | |_| |    | |  ',
             r'   |_|   \___/     |_|  ')


def terminal_html(L):
    """A pretend terminal: 'open' the address (site.js puts the real one in), the error,
    'ls' with the real main pages as links, and a cursor. Everything is plain text and links,
    so it reads the same without JavaScript; site.css lets the lines appear one after another."""
    art = ''.join(f'<span class="t{5 - i}">{esc(line)}</span>' for i, line in enumerate(ASCII_404))
    pages = '  '.join(f'<a href="{href}">{href.strip("/")}/</a>' for _, href, _ in NAV)
    prompt = '<span class="term-prompt" aria-hidden="true">~$ </span>'
    rows = (f'{prompt}open <span class="term-path">this-page</span>',
            f'<span class="term-err">error: {esc(L["not_found_term"])}</span>',
            f'{prompt}ls', pages,
            f'{prompt}<span class="term-cursor" aria-hidden="true"></span>')
    lines = '\n'.join(f'    <p class="term-line" style="--i:{i + 2}">{r}</p>' for i, r in enumerate(rows))
    return (f'  <div class="term">\n    <pre class="term-art" aria-hidden="true">{art}</pre>\n{lines}\n  </div>')


def not_found_page(cfg):
    L = cfg['labels']
    main = fill('404', terminal=terminal_html(L), **labels(L))
    return page(cfg, '/404.html', f'{L["not_found_title"]} — {cfg["site"]["title"]}',
                L['not_found_text'], main, index=False)          # "noindex": search engines skip it


# ------------------------------------------------------ other site files ----
PAGES = ('/', '/projects/', '/experience/', '/publications/', '/awards-events/', '/about/')   # /education/ forwards: not listed


def sitemap(cfg):
    paths = list(PAGES[:2]) + [f'/projects/{p["id"]}/' for p in shown(cfg['projects'])] + list(PAGES[2:])
    rows = ''.join(f'  <url><loc>{esc(cfg["site"]["url"] + u)}</loc></url>\n' for u in paths)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + '</urlset>\n')


def robots(cfg):
    return ('User-agent: *\n'
            'Disallow: /templates/\nDisallow: /tools/\nDisallow: /content/\n'   # working files, not pages
            f'Sitemap: {cfg["site"]["url"]}/sitemap.xml\n')


def credits_md(cfg):
    """CREDITS.md: every temporary (free-to-use) picture with its author, licence and source."""
    rows = []
    for _, page_path, v in all_pictures(cfg):
        if isinstance(v, dict) and v.get('temporary'):
            lic = v['licence'].replace('|', '\\|')
            if LICENCES.get(v['licence']):             # link the licence name to the licence text
                lic = f'[{lic}]({LICENCES[v["licence"]]})'
            cells = [v['title'].replace('|', '\\|'), v['author'].replace('|', '\\|'), lic,
                     v['source'].replace('|', '\\|'), v['checked'], page_path or '']
            rows.append('| ' + ' | '.join(cells) + ' |')
    head = ('# Credits for temporary pictures\n\n'
            'These free-to-use pictures stand in until my own photos arrive. Each is shown unchanged\n'
            '(the copies are the resized versions that Wikimedia Commons itself makes; nothing else is\n'
            'changed), with a visible caption naming its title, author, licence and source.\n'
            'This file is made by tools/build_site.py from content/site.toml.\n\n')
    if not rows:
        return head + 'No temporary pictures at the moment.\n'
    return (head + '| Title | Author | Licence | Source | Licence checked | Used on |\n'
            '|---|---|---|---|---|---|\n' + '\n'.join(rows) + '\n')


# ================================================================= 7. main ===
def write(rel, data, report):
    """Write one file (UTF-8, Unix line endings); skip it when nothing changed."""
    path = SITE / rel
    if isinstance(data, str):
        data = data.encode('utf-8')
    if path.exists() and path.read_bytes() == data:
        report['unchanged'] += 1
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    report['written'].append(rel)


def build(cfg):
    """Every file of the site, in memory first: {path in the repository: text or bytes}."""
    global SCHEMATIC_SIZES, SCHEMATIC_SVGS, SHOW_PLACEHOLDERS
    SHOW_PLACEHOLDERS = cfg['site'].get('show_placeholders', True)
    drawings = schematic_svgs(cfg)
    SCHEMATIC_SVGS = drawings
    SCHEMATIC_SIZES = {k: svg_size(v) for k, v in drawings.items()}
    files = {'index.html': home_page(cfg), 'projects/index.html': projects_page(cfg)}
    for i, p in enumerate(shown(cfg['projects'])):
        files[f'projects/{p["id"]}/index.html'] = project_page(cfg, i)
    files['experience/index.html'] = experience_page(cfg)
    files['education/index.html'] = education_page(cfg)
    files['publications/index.html'] = publications_page(cfg)
    files['awards-events/index.html'] = awards_events_page(cfg)
    files['about/index.html'] = about_page(cfg)
    files['404.html'] = not_found_page(cfg)
    files['sitemap.xml'] = sitemap(cfg)
    files['robots.txt'] = robots(cfg)
    files['.nojekyll'] = ''                          # empty file: GitHub Pages serves files as they are
    files['CREDITS.md'] = credits_md(cfg)
    for k, svg in drawings.items():
        files[f'assets/img/schematics/{k}.svg'] = svg
    for src, w, h in PLACEHOLDER_FILES.values():
        files[src.lstrip('/')] = placeholder_svg(w, h)
    files['assets/img/hero-layers.svg'] = hero_layers_svg()   # opening screen: background lines
    files['assets/img/grain.png'] = grain_png()                # opening screen: faint grain
    files['assets/img/favicon.svg'] = favicon_svg()
    files['assets/img/favicon-64.png'] = favicon_png()
    return files


def main():
    global CSS_VERSION, JS_VERSION, HERO_VERSION, LDED_VERSION, PICK_VERSION, LINKS
    try:
        sys.stdout.reconfigure(errors='replace')    # Windows consoles cannot show every character
    except Exception:
        pass
    cfg = load_toml()
    errors, warnings = check(cfg)
    for w in warnings:
        say('WARNING', w)
    for e in errors:
        say('ERROR', e)
    if errors:
        print('Nothing written. Fix the ERROR lines in content/site.toml and run again.')
        sys.exit(1)
    counts = (f'{len(shown(cfg["projects"]))} projects shown, {len(cfg["publications"])} publications, '
              f'{len(cfg["awards"])} awards and memberships, {len(shown(cfg.get("events", [])))} events shown')
    LINKS = Linker(cfg.get('official_links', []))

    # Version numbers for the stylesheet and the script: they change only when the file
    # changes, so browsers load the new file after an update instead of an old saved copy.
    CSS_VERSION = hashlib.sha256(CSS.read_bytes()).hexdigest()[:10]
    JS_VERSION = hashlib.sha256(JS.read_bytes()).hexdigest()[:10]
    HERO_VERSION = hashlib.sha256(HERO_JS.read_bytes()).hexdigest()[:10]
    LDED_VERSION = hashlib.sha256(LDED_JS.read_bytes()).hexdigest()[:10]
    PICK_VERSION = hashlib.sha256(PICK_JS.read_bytes()).hexdigest()[:10]
    files = build(cfg)

    found = private_check(files)                     # the private words, from the list outside the repository
    if found is None:
        say('WARNING', f'private word list not found ({PRIVATE_TERMS}); that check was skipped')
    for f in found or []:
        say('ERROR', f)
    if found:
        print('Nothing written. Remove the private words and run again.')
        sys.exit(1)
    if '--check' in sys.argv:
        print(f'site.toml OK ({counts}). Check only: nothing written.')
        return

    report = {'written': [], 'unchanged': 0}
    for rel, data in files.items():
        write(rel, data, report)
    print(f'site.toml OK ({counts}).')
    for rel in report['written']:
        print('  written  ', rel)
    print(f'  {report["unchanged"]} file(s) unchanged.')
    print('Preview:  py -m http.server 8000 --bind 127.0.0.1   then open http://localhost:8000')


CSS_VERSION = JS_VERSION = HERO_VERSION = LDED_VERSION = PICK_VERSION = ''
SCHEMATIC_SIZES = {}
SCHEMATIC_SVGS = {}
if __name__ == '__main__':
    main()
