# Draft translation of "The Lord of the Rings: The Return of the King" (EA, 2003, PC)

You translate all texts of the game into one language: menus, options, key names, abilities,
objectives, and the subtitles of films and battles.  It is a complete draft that a native
editor will polish later: natural, correct, in the voice of the films.  Do not leave gaps.

## Files

- Source: `localization/translations/source/`, UTF-8 with tab-separated columns.
  `menu_1..5.tsv` = n, id, ukrainian, russian.
  `speech_1..7.tsv` = n, id, speaker, english, ukrainian, russian.
  Translate from the Russian and Ukrainian columns (they say the same; where they differ, the
  Ukrainian is the more careful one). `english` is speech recognition of the original voice: it may
  be empty or misheard, but where it makes sense it is the real line and wins. You know the
  films: where a line is a quotation, use the wording the official subtitles or the published
  book translation in your language would use.
- Write: `localization/translations/<TAG>/` with the same file names, each line
  `number<TAB>translation`, nothing else. No header, no quotes, one line for each source row.
  A line break inside a text is written as `\n`, as in the source.
- Write each file in one go with the Write tool. Order (the owner of the project wants the films last):
  1. menu_1 ... menu_5 (menus, options, abilities, keys);
  2. speech_1 ... speech_7 without the film rows (ids with `/20`), that is hints, objectives, battle speech;
  3. all film rows (source: `source/films.tsv`, with the English lines) together in `films.tsv` (the check reads every .tsv file in your folder).
- Terms: before you start, look up on the web how the published books and the films of The Lord of the Rings
  name the main people, places, peoples and things in your language, and use these forms.
- Check: `C:/Users/UserM/AppData/Local/Temp/claude/s/173604192797/scratchpad/venv/Scripts/python tools/translation.py check <TAG>`
  (run in the repository root, takes a second). Run it after each file and fix what it reports.
  You are done when it says all 1721 texts, 0 mistakes, nothing missing.

## Rules

- Ids that start with `20` after the slash are film subtitles, `02` battle speech, `30` hints and
  objectives. `...Desc` ids are descriptions of the ability with the same name without `Desc`.
- Subtitles must be about as long as the original line, better shorter: they are shown only as long
  as the voice speaks. Lines of a film often continue the sentence of the line before.
- A subtitle is broken at a space near its middle when it is longer than 59 bytes. So there
  must be spaces in long lines.
- Keep `%s`, `%d`, `%%`, `£`, `¥` and similar signs, their number and order.
- Names of keyboard keys (`kWinFE_WinInptDX_...`): keep Latin names such as Esc, Ctrl, F1, Numpad 5 as they are;
  translate only words like "Space" or mouse buttons if games in your language usually do.
  Mouse buttons (Ukrainian ЛКМ/ПКМ) must be very short.
- Menu entries, buttons, headings: about as short as the source, the space on the screen is small.
- Names of languages (DEU, FRA ...): in your language.
- Names of people, places and things: the established forms of the published translation of Tolkien in your
  language; the same form everywhere. "Прелесть" is Gollum's "my precious"; "Товстун" / "Толстяк" is what
  Gollum calls Sam ("the fat one"); Mithrandir is a name of Gandalf.
- m2 (`ENG`) is the name of the language itself: write the name of your language.
- `legal`: translate, but keep company names, trademarks and the years.
- The credit line that says who made the Ukrainian translation: write only the equivalent of "Draft translation".
- Ordinary letters, digits and punctuation of your language only; no emoji, no rare symbols.

Change nothing outside your own folder, and do not start other agents.
Your final answer: three to six lines - the result of the check, the forms you chose for the main names, and
what an editor should look at first.
