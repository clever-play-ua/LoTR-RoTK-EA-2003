# LoTR-RoTK-EA-2003

Tools and translations for *The Lord of the Rings: The Return of the King* (EA, 2003, PC):
menus, subtitles, fonts, pictures and voices in any language, up to eight languages in one game.

The tools read the installed game and build changed files from it. The repository contains no game
code; you need your own copy of the game. The builds were tested on the Russian edition together
with ROTK Fix.

| Language | Tag | Project file | Text |
|---|---|---|---|
| Ukrainian | `UKR` | `localization/project.json` | corrected after the English voices |
| Czech | `CZE` | `localization/project_cze.json` | proofread draft |
| Turkish | `TUR` | `localization/project_tur.json` | proofread draft |
| Arabic | `ARA` | `localization/project_ara.json` | proofread draft |
| Korean | `KOR` | `localization/project_kor.json` | proofread draft |
| Thai | `THA` | `localization/project_tha.json` | proofread draft |
| Indonesian | `IND` | `localization/project_ind.json` | proofread draft |
| Vietnamese | `VIE` | `localization/project_vie.json` | proofread draft |
| All eight | | `localization/project_all.json` | |

The drafts were machine-made and machine-proofread. A native speaker should read them before a release.
[STATUS.md](STATUS.md) (in Russian) says which screens were checked in the game and what is left to do.

## Quick start

Python 3.10 or newer:

```bash
pip install pillow numpy fonttools
pip install pythainlp        # Thai only: finds the places where a line may be broken

set ROTK_GAME=F:\Games\LOTR - The Return of the King
python rotk_tool.py check
python rotk_tool.py install
python rotk_tool.py restore
```

- `check` lists mistakes in the translation and writes nothing.
- `install` puts the changed files into the game. The originals are kept in `_localization_backup`
  in the game folder, and every later build starts from them.
- `restore` puts the originals back.

Another language: add `--project localization/project_kor.json`. `python rotk_tool.py --help` lists the
other commands.

## Project file

```json
{
  "languages": [
    {"tag": "UKR", "menu": "lotr_strings.json", "levels": "lotr_level_strings.json", "text": "ua"},
    {"tag": "RUS", "menu": "lotr_strings.json", "levels": "lotr_level_strings.json", "text": "string"}
  ],
  "fonts": ["albertusmt.otf", {"file": "fonts/NotoSansThaiLooped-Medium.ttf", "sample": "ก", "scale": 0.8}],
  "subtitle_color": "#F0DC9C",
  "images": {"fro03/txfg-f/layer1": "title/title_uk_2.jpg", "fro03/txfg-f/mainback": "title/menu_uk.jpg"},
  "pictures": "menu",
  "voices": "voice_uk",
  "sounds": "sounds",
  "voice_original": 0.3
}
```

| Field | Meaning |
|---|---|
| `languages` | 1 to 8. With more than one, the game asks for the language at the start, and the main menu has an entry to change it. `title` and `main_menu` give a language its own title picture and background of the main menu. `menu` and `levels` are lists of `{"id"/"ids", "<text>"}`; `text` names the field to use. `"keep": "ENG"` instead of `menu` and `levels` takes that block of texts unchanged from the game files (in the Russian edition the Russian texts are stored as `ENG`). |
| `fonts` | Tried in this order for each character. `sample` and `scale` set the size of a font: the height of `sample` compared with the capitals of the game. Files are looked for next to the project file, then in the Windows font folder. |
| `subtitle_color` | Colour of the subtitles. The ten colours that were tried are in `localization/subtitle_colors.json` and `.png`. |
| `images` | Pictures that replace textures. The names are those of `rotk_tool.py pictures`. |
| `pictures` | Folder with more pictures, `<level>/<set>/<texture>.png`; `levels` instead of a level means all that have the texture. Its `screens.json` changes size, colour and place of menu texts (`rotk/screens.py`), `hud.json` does the same for the pictures of the battle screen. |
| `voices`, `voice_original` | Folder with recordings, and how loud the original stays below them (0 = replaced). |
| `sounds` | Folder with other sounds to replace, see below. |
| `heights` | Screen heights that get their own sharp font pictures. |

## Translating

`localization/translations/source/` has the work files: `menu_N.tsv`, `speech_N.tsv` and `films.tsv`
with the Russian, English and Ukrainian texts, and `BRIEF.md` with the rules.

1. Write files with the same names and two columns, number and translation, into
   `localization/translations/<TAG>/`.
2. `python tools/translation.py check TAG` lists mistakes and writes `menu.json` and `levels.json`.
3. Proofread as described in `source/REVIEW.md`. `terms TAG` finds names and terms that are translated
   in different ways, using `<TAG>/terms.tsv`.
4. `python tools/translation.py width TAG` lists menu texts that may not fit on the screen.
5. Make a project file, build, and look at the screens in the game.

Subtitles need no timing marks: the tool gives each line the duration of the original. The game shows
a subtitle in parts of at most 102 bytes, two lines of 59 bytes each.

`localization/english.tsv` has the original English lines. They were recognised from the voices by a
program, so names in it can be misspelled.

For Thai, names that must stay in one piece at the end of a line are listed in `rotk/thai_names.txt`.

## Voices

`python rotk_tool.py voices --out DIR` writes every original line as a WAV file, and `voices.csv` with
speaker, available seconds, translation and the English line: a script for the voice actors. The files are in the order
of the story, for example `00_HelmsDeep/1_Cinematic_Intro/000_Gandalf__hel01_20000002.wav`; lines of the battles, which the game plays
when they fit, are grouped by speaker (`rotk/voicenames.py`).

Put the finished recordings into `localization/voice_uk`, with the folders and names of the export (the end of the name,
`<level>_<id>`, must stay) or as `<level>/<id>.mp3`. MP3, WAV, OGG and FLAC work. The next build
mixes it over the original. A recording is used for all lines of a level with the same text. The rules are in
`rotk/voice.py`. Building with recordings or other sounds needs `ffmpeg`.

### Other sounds

`python rotk_tool.py sounds --out DIR` writes every sound of the game as a WAV file (3.7 GB):

- `<level>/<id>.wav`: voices, music and film sound
- `<level>/sample_NN.wav`: short sounds such as blows and steps; those of the menus are in `globscen`

A file with the same name in `<sounds folder>/<level>/` replaces the sound completely. It can have any length
and any format that `ffmpeg` reads; the sample rate of the original is kept.

## How it works

The formats are described at the top of each module:

| Module | Contents |
|---|---|
| `rotk/scw.py` | `.scw` containers, including the packed `Rdat` chunks |
| `rotk/subt.py` | text tables of the menus and levels |
| `rotk/subs.py` | how the game splits and times subtitles |
| `rotk/text.py` | character table: one page of 128 characters per language, Arabic and Thai shaping |
| `rotk/font.py` | game fonts, drawn from TrueType and OpenType files for each screen height |
| `rotk/exe.py`, `tools/textpatch.asm` | patch of `ROTK.exe`: character pages, right-to-left lines, sharp fonts |
| `rotk/texture.py` | texture sets |
| `rotk/screens.py`, `rotk/langscreen.py` | look of the menu and battle screens; language screen and its entry in the main menu |
| `rotk/audio.py`, `rotk/voice.py` | voices, music and film sound (IMA ADPCM); voice-over |

After a change of `tools/textpatch.asm` run `python tools/build_textpatch.py` (needs `keystone-engine`).

## Testing in the game

`tools/gametest/run.py` makes a separate copy of the game, builds a language into it, walks through the screens on a
hidden desktop without sound and saves pictures and contact sheets. The installed game is only read.

```bash
python tools/gametest/run.py setup --game DIR
python tools/gametest/run.py KOR
```

`--help` lists the routes. The screens are found by timed key presses, so look at the pictures before trusting a run.

Addresses, the save file and other findings are in [NOTES.md](NOTES.md).

## Older notes

`FONT_LOCALIZATION_EN.md`, `FONT_LOCALIZATION_UK.md`, `AUDIO_INVESTIGATION_EN.md` and
`TODO_MASTER_SUBT_DECOMPRESSION.md` record earlier research. The problems they call unsolved are solved in
`rotk/`. `lotr_scw_tool.py` is the first version of the tool and is replaced by `rotk_tool.py`.
`GameExtractor.jar` and `cfr.jar` were used for that research and are not needed any more.
