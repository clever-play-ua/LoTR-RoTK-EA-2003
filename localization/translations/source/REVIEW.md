# Proofreading a translation of "The Lord of the Rings: The Return of the King" (EA, 2003, PC)

A complete draft exists in `localization/translations/<TAG>/*.tsv` (`number<TAB>translation`). You did not write
it: read it with fresh eyes and correct it in place, so that the next step can be the test in the game.
The owner's first concern: **names and terms must match exactly everywhere** - menus, objectives, hints, battle
speech and films - and must be the forms that players of this language know.

Read `source/BRIEF.md` first: the rules for the translation (lengths, signs, keys) stay valid.
Run all commands in the repository root with
`C:/Users/UserM/AppData/Local/Temp/claude/s/173604192797/scratchpad/venv/Scripts/python tools/translation.py ...`

## Steps

1. **Terms.** For each name in `source/terms.json` decide the one correct form in your language. Look up the
   published translation of the books, the official film subtitles or dubbing, wikis in your language; where your
   prompt names an official EA term list, that list is the voice of the same publisher and good evidence, but the
   books and films win when they differ. Write `translations/<TAG>/terms.tsv`: `name<TAB>form|form`, all names of
   terms.json in its order. A form is the part of the word that stays the same in all cases and spellings you
   allow (`Aragorn`, `Půlčí|půlčí`), letter case does not matter. Allow two forms only when the source really
   has two (a people and its adjective, singular and plural), not to make the command quiet.
2. **`terms <TAG>`** lists the lines that do not contain the form, and descriptions that quote the name of an
   ability or level in other words than its own name. Correct the translations until 0 lines remain, or only lines
   where the name is left out on purpose because the sentence reads better (say how many).
3. **Read everything**, file by file: `both <TAG> menu_1` ... `menu_5`, `speech_1` ... `speech_7` print
   `n | id | speaker | english | ukrainian | translation` (the film rows are among the speech rows; Ukrainian is the
   source text; English is speech recognition of the original voice: where it makes sense it is the real
   line and wins over the Ukrainian text). Look for:
   - wrong meaning, wrong speaker or addressee, a sentence that does not continue the row before;
   - grammar, spelling, typing mistakes, wrong diacritics, signs of another language;
   - words nobody would say in a film: literal translation, wrong register. The same person speaks to the same person in
     the same way (familiar or polite form) in the whole game;
   - quotations from the films or books that have a well-known wording in your language;
   - the same button, option or menu word named differently in different places, for example the name
     of an option and a hint that mentions it; the same upgrade in the shop and in its description;
   - labels of the interface: verbs in one form (all infinitive or all imperative), one style of capital letters.
4. **`width <TAG>`** lists menu texts that are much wider than the Ukrainian text, which fits its place on the screen.
   Shorten headings, buttons, options and ability names where a natural shorter wording exists. Long
   descriptions (`...Desc`, tips) break into lines, so there a little more width is no harm.
5. Finish with `check <TAG>` (1721 texts, 0 mistakes) and `terms <TAG>`.

Correct what is wrong or clumsy, not what is only a matter of taste. Edit the .tsv files (Edit tool, or a small script
of your own in the scratchpad); a number must exist only once in the whole folder. Do not touch anything outside
`localization/translations/<TAG>/`, do not start other agents.

Final answer, short: how many lines you changed and the typical kinds of mistakes; the main terms with the source you
trust for each doubtful one; what is still uncertain and needs a native speaker.
