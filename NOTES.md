# Notes on the game program

Facts found while making the localization that are not in the comments of the code. Addresses are for the Russian
`ROTK.exe` (image base 0x400000, file offset = address - 0x400000).

## Memory

| Address | Meaning |
|---|---|
| 0x562A80, 0x562A7C | tags of the text and the audio language |
| 0x8E66FC | number of text languages |
| 0x562AC0 | menu screen: 2 results, 3 upgrades, 4 map, 5 settings, 8 credits, 17 main menu, 18 start (legal text, title), 20 languages |
| 0x562ABC | set to -1 to enter the screen in 0x562AC0 |

## Program

- 0x4E4750 tells whether the menu shows "Trailer": it does with a single text language and English audio. This edition has no
  `rts_trailer` film, so the patch hides the entry (`rotk/exe.py`). With several languages 0x4EEF11 shows it again as "Language":
  its action becomes (event 2000, command 11 "open screen", 20). Command 53 of the language buttons sets the language and goes to screen 18,
  so the game loads the texts anew.
- 0x4E5811 takes the name of a background from the table 0x56D870 (7 title, 9 main menu); `hook_title` puts in those of the language.
- 0x4F2CA0 fills the list of the combos, 0x4F2B50 places it. In a right-to-left language the patch reverses the buttons first
  (`hook_combos` in `tools/textpatch.asm`).
- 0x50B9A0 gives the time of the film subtitles: 30 frames per second with one text language and English audio, else 25. The films are
  timed for 25, so the patch always takes 25 (`FILM_RATE` in `rotk/exe.py`).
- 0x4E4920 scales the subtitles (`SUBTITLE_SCALE` in `tools/build_textpatch.py`).
- **Loading.** 0x4E14F0 and 0x4E3460 read a level in blocks of 64 KB and after every step call 0x4BD0B0, which draws the ring and waits for the
  screen: 1647 pictures, 28 s, for the 120 MB of our `GlobScen.scw` and a level. The patch draws the ring every 40 ms only (`hook_ring`): 0.2–0.3 s.
  0x4BD580 keeps the ring until five seconds after the start of the program; it is left as it was, on purpose.
- 0x4DFC30 takes memory for a resource by its header. The patch leaves out the fonts for other screen heights there (`hook_header`).
- **ROTK Fix and slow menus.** ROTK Fix calls VirtualQuery for the font at every character. Windows counts the whole memory with the same
  protection behind it, 50 MB in our menus, so they fell to 25 frames per second. `hook_strikes` gives the font a protection of its own: 59.
- 0x4F9D70 turns a place on the screen into one in the world for the effects of the menus (glow of the chosen button), for a 4:3 screen. ROTK Fix
  widens the world, so on a wide screen the effects stood too near to the middle; `hook_effect` corrects it when ROTKFix.dll is loaded.
- **Credits** (screen 8) are "crtx" resources of `fro03.scw`, plain text with its own manual in the first lines (colour, font, size, `zone=TAG` for lines
  of one language). The number goes by the language; an unknown one gets 0, which did not exist: a black screen. `add_credits` in `rotk/build.py`
  puts a copy of the English text there. The background is the picture `CreditsScreen/blackImage` of the menu screens.

- The battle screen of every level is the page `game` of its "igc" resource (`playerhuda`, `playerhudb`, `followera`–`c`, `civil`): +10h and +24h of
  an element are its width and height. The bars (`health`, `experBar`) and the dial (`hring`) are filled by the program; experience runs from the
  right to the left. The resource "HUDs" of `GlobScen.scw` looks like the same screen, but changes in it have no effect.

## Save file

`Documents/LOTR The Return of the King (tm) Data/rotkgame1.sav`, 0x5F9C bytes: checksum, header, 10 slots of 0x98C bytes, each a u32
"used" and a profile. In the profile: +0x1C experience (float), +0x244 + 0x3C * hero: +0 finished levels, +4 the same for two players,
+8 and +0xC bought upgrades, +0x18 level of the hero (float). `tools/gametest/mksave.py` writes one.

## Limits

- Font pictures have at most 4096 x 4096 pixels. Korean together with four other alphabets does not fit for a 2160 pixel high screen,
  so `project_five.json` stops at 1600 (`heights`); higher screens enlarge that set.
- Subtitles: parts of 102 bytes, two lines of 59 bytes.
- Films: ROTK Fix plays `ROTKFix/movies/<name>.avi` instead of `Data/Movies/<name>.avi`. The originals are MPEG-4 (tag `DXGM`), 512 x 480,
  without sound; the sound is in the level files.

## Where things come from

- **Fonts** come from the neighbouring repository `BFME-Localizations` (Albertus with Ukrainian letters, `albertusmt_ar.ttf`, which is Noto Sans Arabic under another name, Yonsei for Korean)
  and from `localization/fonts` (Noto Sans Thai Looped Medium). `NotoSerif-Bold.ttf` from Windows supplies missing accents. Builds fail without these files. Arabic and Thai fonts are chosen for easy reading, not to match Albertus.
- **Title picture**: `localization/title/` has the logos (`logo_*.png`) and the finished pictures (`title_*.jpg`); of the three Ukrainian ones number 2 is in use.
  Each logo follows the official film logo of its language. Indonesia keeps the English name of the series
  with "Kembalinya Sang Raja"; `logo_ind_2.png` is the variant "Penguasa Cincin". `menu_*.jpg` are the backgrounds of the main menu (`tools/title_picture.py --menu`).
  `background.png` is the picture without a logo. A new logo: draw it on pure green, `tools/cut_logo.py`, then `tools/title_picture.py`.
- **Menu pictures** (`localization/menu`): backgrounds and frames were drawn with GPT after the look of The Battle for Middle-earth;
  `tools/menu_sprites.py` makes the icons, `tools/menu_heroes.py` puts the original heroes on the new backgrounds, `tools/menu_faces.py` takes the
  faces next to the health bar from the mod Age of the Ring. Those belong to the mod: ask its authors before publishing.
  `frames/` has ten drafts of a new frame for the health bar.
- **Circle on the ground** (`txfi-a/circle`, in `min02` `txfi-c/circle`): `tools/ring_circle.py` from `localization/title/ring_inscription.svg`,
  which is "One Ring inscription.svg" by Ssolbergj, Wikimedia Commons, CC BY-SA 4.0: name the author when publishing.
- **`localization/speakers.json`** tells who speaks each line, for the table of the voice actors.
- **Athelas** (gitlab.com/shagg88/athelas) is a free launcher for four Lord of the Rings games. ROTK Fix can be configured with it. It is not
  needed for this localization, and what its "11 languages" cover was not checked.
