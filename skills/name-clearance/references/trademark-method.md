# Trademark screen: how to search and how to light it

The legal test is **likelihood of confusion**: would a buyer think the two names come from the
same company? Two things carry most of the weight: how similar the marks are (sound, look,
meaning) and how related the goods or services are. An exact-match search answers neither.

## What to search

`probe` lists `variants` per name (also under `trademark_stems`). They come from one engine in
the script: `sound_key` (ph/f, c/k/q, x/ks, z/s, y/i, kw/qu, doubled letters, plural s) and
`look_key` (0/o, 1/l/I, rn/m, vv/w, 5/s). Two names are confusable when a key matches, or the
sound keys differ by one sound and start alike. Search each, live marks first:

1. **The exact name**, joined and spaced: `draftyou`, `draft you`.
2. **Each distinctive word** with a wildcard: `draft*` in the classes. Skip words that only
   describe the product (`talent`, `job`, `app`); a mark's strength sits in its unusual part.
3. **Every confusable spelling** in `variants`: `Drafted` and `Draftd` are the same mark to
   the ear. Add any other sound-alike you can think of (a dropped final vowel, a number for a
   word).
4. **Marks that contain the name, and marks the name contains**: `Draft` inside `DraftYou`.
5. **Abbreviations** when the name has three or more words.
6. **Meaning**: a translation or a plain synonym in the same field.

In USPTO Trademark Search the field tags `CM:` (the mark's words), `IC:` (class, three digits)
and `LD:true` (live) narrow a search: `CM:(draft* OR draphd*) AND IC:(009 OR 035 OR 042) AND
LD:true`. Check the tags against the search's own help page before relying on them; if a tagged
query errors, fall back to the plain box plus the Live and Class filters.

## Where to search (all manual)

| Source | Covers | Recorded in `searched` as |
|---|---|---|
| USPTO Trademark Search | US federal marks. Needed for green | `"source": "USPTO Trademark Search"` |
| TMview | EU and partner offices | `"source": "TMview"` |
| WIPO Global Brand Database | international registrations | `"source": "WIPO Global Brand Database"` |

Each item also needs `query` and `date`. The coverage ledger lists the three by name: one that
is missing reads "not checked". A green with no USPTO item is shown as "not checked".

## Record every hit

Put each mark that decided a red or yellow in `areas.trademarks.records`:

```json
{"mark": "DRAFTED", "owner": "Example Holdings LLC", "status": "live, reg. 5046157",
 "goods": "downloadable software for recruiting; online job-matching services",
 "date": "2016-09-20"}
```

All five fields: `mark`, `owner`, `status`, `goods`, `date`. `render` prints the records and
lists a record with a missing field under "could not verify".

## Compare the goods, not only the classes

A class is a filing drawer, not the test. Two marks in the same class can sell unrelated things
(class 9 holds both sunglasses and job-search apps), and two marks in different classes can sell
the same thing to the same buyer (class 9 downloadable app, class 42 hosted app, class 35 the
recruiting service it delivers). So:

1. Read the **goods and services text** of each hit and write it in `goods`.
2. Ask: same buyers, same channel, would one company plausibly sell both? Then the goods are
   related, whatever the class numbers say.
3. Search the classes the product is in **and the related ones**: for software, 9 and 42 go
   together, plus the class of the service it sells (35 recruiting and advertising, 36 finance,
   41 education and entertainment, 44 health, 45 social).
4. A live identical mark for unrelated goods is yellow, not red, unless it is a famous brand.

## Lights

| Light | When |
|---|---|
| 🔴 conflict | a live registration or pending application for the same or a confusable name, for the same or related goods; or a famous mark for any goods |
| 🟡 review | a live mark that shares only the distinctive word, or the same name for unrelated goods, or a dead mark whose owner still trades, or many third-party marks on the same word (a crowded field: weaker conflict, weaker protection for the owner too) |
| 🟢 no hit in listed searches | every variant searched on USPTO for the related goods, no live mark close in sound, look or meaning, and the searches are recorded |
| ⚪ not checked | the official search could not be run; reference sites alone never make green |

Put in the note what decided it: the mark, the number, live or dead, the goods. Example:
`DRAFTED reg. 5046157 live, recruiting software`.

Red here discards the name: trademarks and real use are the only two areas that can.

## Limits to say out loud

- State registrations and unregistered use are not in the federal search (area 8 covers part).
- Applications filed in the last few days may not be searchable yet.
- A green here means "no hit in the listed searches", never "registrable".
- Before major spending on the name, the owner needs a professional search and opinion.

## Reference sites and search results

Justia, Trademarkia and similar sites copy the USPTO record, sometimes months late. A live mark
seen there, with its number and owner, is enough for red or yellow: write the record and add
"Trademarks: confirm status and goods for <number> at USPTO" to `could_not_verify`. They are
never enough for green: "no results" on a copy is not "no mark".
