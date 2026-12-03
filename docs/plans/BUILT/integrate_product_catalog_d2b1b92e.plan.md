---
name: Integrate product catalog
overview: Copy every classified ERP product onto the phrase sheet, close the leftover
  transcript mappings, and prove each catalog line.
todos:
- id: add-missing
  content: Add the 46 catalog lines whose keys are absent, skipping unseeded tokens
  status: completed
- id: map-six
  content: Map the 6 unknown or ambiguous lines from their catalog fields
  status: completed
- id: fill-blanks
  content: Fill the 43 blank cells listed in the ledger and keep the five sheet disagreements
  status: completed
- id: leftovers
  content: Ignore the nine named phrases, add knockdown bins, fix the two crate grades,
    and set nylon 6 regrind to post-industrial gaylords
  status: completed
- id: notes-needco
  content: Append operator sheet notes onto freeform notes, and drop a NEED CO side
  status: completed
- id: phrase-brief
  content: Add the phrase-sheet status brief to the material-profile README
  status: completed
- id: sort-dedupe
  content: Collapse identical field-role and match-key rows, then sort by role, descending
    count, and match key
  status: completed
- id: validate-lines
  content: Check all 197 catalog lines, the leftover keys, and the master-code test
  status: completed
isProject: false
built: true
status: built
---

# Integrate the ERP product catalog into the phrase sheet

The loader in [`plasticos_transaction/models/erp_material_profile_loader.py`](plasticos_transaction/models/erp_material_profile_loader.py) classifies an Alternate from [`plasticos_material_profile/data/material_mapping.csv`](plasticos_material_profile/data/material_mapping.csv) first. [`plasticos_material_profile/data/ERP-Products.csv`](plasticos_material_profile/data/ERP-Products.csv) is read only when that lookup misses. After this change the sheet carries the catalog's classification. The catalog file stays in place as the fallback.

Match key is the collapsed, casefolded `source_value`. Line numbers below are data lines in `ERP-Products.csv` (line 1 is the header, so the first product is L2). The ledger is the whole integration. A catalog line that is not in the ledger is not applied.

## File whitelist

Write only:

- [`plasticos_material_profile/data/material_mapping.csv`](plasticos_material_profile/data/material_mapping.csv)
- [`plasticos_transaction/models/erp_material_profile_loader.py`](plasticos_transaction/models/erp_material_profile_loader.py) for the note append and the NEED CO skip
- [`plasticos_transaction/tests/test_erp_material_profile_loader.py`](plasticos_transaction/tests/test_erp_material_profile_loader.py) for those two behaviors
- [`plasticos_transaction/__manifest__.py`](plasticos_transaction/__manifest__.py) and its README `module_version`, from `19.0.2.4.37` to `19.0.2.4.38`
- [`plasticos_material_profile/README.md`](plasticos_material_profile/README.md) for the phrase-sheet brief only. That README edit does not take another version bump.

Read only:

- [`plasticos_material_profile/data/ERP-Products.csv`](plasticos_material_profile/data/ERP-Products.csv)
- the seed XML under `plasticos_material_profile/data/` that [`tests/test_material_mapping_masters.py`](tests/test_material_mapping_masters.py) uses for codes
- [`plasticos_material_profile/quality_tier_codes.py`](plasticos_material_profile/quality_tier_codes.py) for the A/B/C letter map
- [`scripts/build_material_mapping.py`](scripts/build_material_mapping.py) for the existing sort key only. Do not run the builder.

Do not write `ERP-Products.csv`, `ERP-Products-unmapped.csv`, `ERP-Products-non-material.csv`, the normalizer, the loader, evidence, or `AGENTS.md`. [`plasticos_material_profile/__manifest__.py`](plasticos_material_profile/__manifest__.py) and the README `module_version` are already `19.0.5.14.10` in this uncommitted tree. Leave them unless that version was committed before this edit, in which case bump the PATCH to `19.0.5.14.11` on those two files only.

## Merge rules

- A new row is `field_role=material`, `status=mapped`, `rule=names_one_polymer`. Copy `sources`, `erp_lines`, and `vanillasoft_contacts` from the catalog line. A blank count is stored as `0`.
- Copy `polymer`, `material_grade`, `form`, `source_type`, `color`, `filler_type`, `process_type`, and `packaging_type` only when the sheet cell is empty. A cell that already has a value stays.
- Split `attributes` and `color` on commas and spaces. Attribute tokens are lowercase. Write a token only when it is a seeded master. `OPAQUE` and `TRANSLUCENT` have no attribute master and are not written. Color `BLUE, WHITE` is written `BLUE WHITE`.
- `quality_tier` `GRADE_A`, `GRADE_B`, and `GRADE_C` fill a blank `grade` letter `A`, `B`, or `C`. `REUSABLE` fills a blank `attributes` cell with `reusable`. `STANDARD` is skipped. `is_plastic`, `confidence`, and the catalog `note` are not copied.
- The five disagreements stay on the sheet: L31 `HDPE Bucket Lids` stays `BUCKETS`, L42 `HDPE Drums` stays `loose`, L68 `HDPE Postal Trays / Pallets` stays `PALLETS`, L117 `Old Corrugated Cardboard` stays polymer `FIBER`, L119 `Pallets With Metal/Fiberglass` stays polymer `FIBERGLASS`. Blank cells on those rows are still filled.
- A catalog line with an empty polymer is not applied. Where that key already exists, the sheet row stays as it is, including its polymer and status.

## Leftovers from the earlier transcript

These are not catalog lines. The water-pipe row stays as it is: PP, form `SHRED`, packaging `supersacks`. Nylon gets no filler, because none was named.

Set these nine keys to `status=not_material`, `rule=not_material`, with the master columns empty and the note `ignored (2026-11-25 decision)`:

- `(6) cleanair technologies 9 sock`
- `ice and snow`
- `ice/snow`
- `foil lined material`
- `all clear only - no color as per pics`
- `contaminated material`
- `contaminated w/metal`
- `contamination with grease & paper`
- `downgraded material`

Add `knockdown bins` as HDPE, grade `KNOCKDOWN_BINS`, packaging `stacked`. Change only these two existing rows from grade `CRATES` to `KNOCKDOWN_BINS` and packaging `stacked`: `pp knockdowns w/ metal` and `hd parts and knockdowns`. Knockdown phrases that also name crates, totes, or pallets stay on those grades.

`nylon 6 regrind` keeps polymer `NYLON` and form `REGRIND`, and gains source `POST_INDUSTRIAL` and packaging `gaylords`.

A mapped sheet `note` is appended to the profile's freeform notes when it is not already inside the classified text and it is not a status comment (`names `, `ignored`, `not a material`, `do not map`). That is how `High Heat` and `Sheet Grade` reach the profile. A `with …` note that is already in the Alternate is not written twice. `Fold.add` in the loader is where the extra line is stored.

A side whose resolved address name (`Addr1`, else the address label) casefolds to `need co` is dropped. The other side of that line is still written. The id `1115` is not hardcoded.

The material-profile README gains a **Phrase sheet** section: `material_mapping.csv` is read from disk by `normalize_material`; only `field_role=material` rows are used; the key is the whole `match_key`. `mapped` with a polymer resolves. `not_material` and `note_not_material` are skipped. `unknown`, `ambiguous`, a mapped row with an empty polymer, and an absent phrase stay unresolved. The sheet `note` is not a profile field by itself. The worksheet loader appends the operator notes described above. The ERP catalog is tried only after the sheet misses.

## Order and duplicates

After the merge, write the whole file in the order [`scripts/build_material_mapping.py`](scripts/build_material_mapping.py) already uses: `field_role` material, form, type, color; then `erp_lines + vanillasoft_contacts` descending; then `match_key`. A blank count counts as zero. Rows appended after the color section, including the four Alternates already on the sheet, move back into the material section at the place their counts give them.

A duplicate is two rows with the same `field_role` and the same `match_key`. Collapse those to one row: keep a filled cell, fill a blank cell from the other row, and keep the larger count. Do not add the counts. The same `match_key` under a different `field_role` stays.

## Line ledger

`add` means the key is absent and the row is created with the seeded fields shown. `promote` means the key exists but is not mapped, and those fields are written. `fill` lists only the blank cells to write. `keep` lists the sheet value that stays. `present` means the key is already mapped and every seeded catalog field already matches, so the row is not edited. `skip` means the only catalog token has no master, so the row is not edited. `leave` means the catalog polymer is empty: do not add the key, and do not change the sheet row when the key already exists.

### Add (46)

- L9 ABS Utility Grade: polymer `ABS`
- L10 Acrylic (PMMA): polymer `PMMA`
- L13 BOPP Film - Clear: polymer `BOPP`, form `FILM`, color `CLEAR`
- L14 BOPP Film - White: polymer `BOPP`, form `FILM`, color `WHITE`
- L15 BOPP Film - White W/ Print (Label Stock): polymer `BOPP`, form `FILM`, attributes `printed`, color `WHITE`
- L19 Electronic Plastic Housing - Grade A (Light Colors): polymer `EWASTE`, packaging `bales`, grade `A`
- L20 Electronic Plastic Housing - Grade B (Mixed Color): polymer `EWASTE`, color `MIXED`, packaging `bales`, grade `B`
- L32 HDPE Buckets - Black: polymer `HDPE`, grade `BUCKETS`, color `BLACK`
- L35 HDPE Caps: polymer `HDPE`
- L36 HDPE Carts - NO METAL: polymer `HDPE`, attributes `no_metal`
- L39 HDPE Corrugated Sheet: polymer `HDPE`, form `SHEET`
- L57 HDPE Injection Regrind - Wash: polymer `HDPE`, form `REGRIND`, attributes `washed`, process `injection`
- L59 HDPE Kicker Box Lids: polymer `HDPE`, grade `LIDS`
- L61 HDPE Mixed: polymer `HDPE`, attributes `mixed`
- L62 HDPE Mixed Color Pre Consumer Frac Melt Sheet: polymer `HDPE`, form `SHEET`, attributes `frac_melt`, color `MIXED`
- L63 HDPE Mixed Injection Grade: polymer `HDPE`, attributes `mixed`, process `injection`
- L73 HDPE Slip Sheets - Black: polymer `HDPE`, form `SHEET`, color `BLACK`
- L76 HDPE Totes W/ Labels: polymer `HDPE`, grade `TOTES`
- L82 HDPE-HMW Syrup Jugs (Blue/White): polymer `HDPE_HMW`, grade `BOTTLES`, color `BLUE WHITE`, packaging `bales`
- L84 HIPS Sign Scrap Cut Outs: polymer `HIPS`, source `POST_INDUSTRIAL`
- L92 LDPE 97% Clear Stretch Film: polymer `LDPE`, grade `STRETCH_FILM`, form `FILM`, color `CLEAR`, packaging `bales`
- L95 LDPE Crates / Totes: polymer `LDPE`, grade `CRATES`, packaging `bales`
- L101 LDPE Foamed Film: polymer `LDPE`, form `FILM`, packaging `bales`
- L103 LDPE Purge - Clear: polymer `LDPE`, form `PURGE`, color `CLEAR`
- L104 LDPE Purge - Green: polymer `LDPE`, form `PURGE`, color `GREEN`
- L109 LDPE/LLDPE Film: polymer `LDPE_LLDPE`, form `FILM`
- L118 PA Parts: polymer `NYLON`, form `PARTS`
- L121 PC & PMMA Post Industrial: polymer `PC_PMMA`, source `POST_INDUSTRIAL`
- L129 PET / PP Trays: polymer `PP`, grade `TRAYS`
- L132 PET Bottles - 5 Gallon (Blue Tint): polymer `PET`, grade `BOTTLES`, color `BLUE`, packaging `bales`
- L138 PET Monofilament: polymer `PET`, form `OTHER`
- L140 PET PELLETS: polymer `PET`, form `PELLETS`
- L142 PET Rolls - Clear: polymer `PET`, form `ROLLSTOCK`, color `CLEAR`
- L145 PET Strapping (Translucent/Opaque): polymer `PET`, grade `STRAPPING`. Skip attributes `OPAQUE` and `TRANSLUCENT`.
- L149 PETE Trays: polymer `PET`, grade `TRAYS`
- L156 PP / HP PURGE & PARTS: polymer `PP`, form `PURGE`
- L157 PP Boxes: polymer `PP`
- L166 PP Film: polymer `PP`, form `FILM`
- L169 PP Pallets 5+ Melt: polymer `PP`, grade `PALLETS`
- L171 PP Pellets: polymer `PP`, form `PELLETS`
- L174 PP Seed Sacs: polymer `PP`
- L175 PP Silhouettes: polymer `PP`
- L181 PP Woven: polymer `PP`, attributes `woven`
- L182 PPHP (#5): polymer `PP`, attributes `homopolymer`
- L186 PVC Blister Pack: polymer `PVC`, form `OTHER`
- L193 SCRAP METAL - MISC: polymer `METAL`

### Promote (6)

- L6 2-7 Co-Mingles Bottles (Post Consumer): now `unknown`. Write polymer `MIXED`, grade `BOTTLES`, source `POST_CONSUMER`, packaging `bales`.
- L11 Aluminum Cans: now `unknown`. Write polymer `UBC`.
- L12 Automotive Parts - Mixed: now `unknown`. Write polymer `AUTO_PARTS`, attributes `mixed`.
- L24 HD / LD Barrels / Purges: now `ambiguous`. Write polymer `HDPE`, grade `DRUMS`, form `PURGE`.
- L64 HDPE Natural - Dairy Milk Jugs/Purge (In LDPE Bags): now `ambiguous`. Write polymer `HDPE`, grade `BOTTLES`, form `PURGE`, color `NATURAL`, packaging `other`.
- L108 LDPE/ PP Pallets: now `ambiguous`. Write polymer `PP_PE`, grade `PALLETS`, form `OTHER`.

### Fill blanks (43), including two keeps

- L5 1-7 Co-Mingled Bottles (Post Consumer): packaging `bales`
- L7 3-7 Post Consumer Bottles: packaging `bales`
- L17 Compression Molded Pallets: process `compression_mold`
- L18 Compression Molded Regrind: grade `PALLETS`, packaging `gaylords`
- L22 Gaylord Boxes: attributes `reusable`
- L27 HDPE Bottle Regrind: packaging `bales`
- L28 HDPE Bottles: packaging `bales`
- L29 HDPE Bottles - Mixed Color: packaging `bales`
- L30 HDPE Bottles - Natural Milk Jugs: packaging `bales`
- L37 HDPE Compression Molded Pallets: process `compression_mold`
- L40 HDPE Crate Grade Regrind: packaging `gaylords`
- L43 HDPE Dunnage Trays: grade `TRAYS`
- L52 HDPE IGPS Pallets Recovered: attributes `igps`
- L55 HDPE Injection Grade B: grade `B`
- L58 HDPE Jugs: packaging `bales`
- L74 HDPE Toters - Roll Out Bins (Wheels/Axles Removed): form `OTHER`
- L80 HDPE-HMW Drums & Totes (No Sticky Residue): grade `DRUMS`, attributes `clean`, packaging `bales`
- L81 HDPE-HMW Drums (No Sticky Residue): attributes `clean`, packaging `bales`
- L87 HMW Gas Tank Regrind: packaging `gaylords`
- L89 HMW Repro: attributes `repro`
- L91 LDPE: packaging `bales`
- L93 LDPE Bags: packaging `bales`
- L94 LDPE Camelback Film: packaging `bales`
- L98 LDPE Film - Grade B: packaging `bales`, grade `B`
- L99 LDPE Film - Grade C: packaging `bales`, grade `C`
- L100 LDPE Film W/ Print: packaging `bales`
- L110 LLDPE Roto: process `rotomold`
- L112 Mixed Pallets #7: attributes `mixed`
- L113 Mixed Plastic Pallets: attributes `mixed`
- L114 Mixed Rigid Plastics - Grade A: attributes `rigid`, grade `A`
- L115 MRP - Bulky Rigid Plastic: attributes `rigid`
- L117 Old Corrugated Cardboard: form `CORRUGATED`. Keep polymer `FIBER`.
- L119 Pallets With Metal/Fiberglass: filler `glass`. Keep polymer `FIBERGLASS`.
- L127 PE Resin: grade `RESIN`
- L131 PET Bottle Regrind: packaging `bales`
- L141 PET Preforms: form `OTHER`
- L165 PP Filler / Compression: process `compression_mold`
- L176 PP Supersacs: packaging `bales`
- L178 PP Supersacs - REUSEABLE: packaging `bales`
- L189 PVC Regrind: packaging `gaylords`
- L190 PVC Regrind - Mixed Color: packaging `gaylords`
- L196 TPO Bumpers: packaging `bales`
- L197 TPV Regrind: packaging `gaylords`

### Keep the sheet value, no blank to fill (3)

- L31 HDPE Bucket Lids: keep grade `BUCKETS`
- L42 HDPE Drums: keep packaging `loose`
- L68 HDPE Postal Trays / Pallets: keep grade `PALLETS`

### Present, no edit (83)

L4, L8, L21, L23, L25, L33, L34, L38, L41, L44, L45, L46, L47, L48, L49, L50, L51, L53, L54, L56, L60, L65, L66, L67, L69, L70, L71, L72, L75, L77, L78, L79, L83, L85, L86, L88, L96, L97, L102, L105, L106, L107, L116, L120, L122, L123, L124, L126, L128, L133, L134, L135, L136, L137, L139, L146, L147, L148, L150, L151, L158, L159, L160, L161, L162, L163, L164, L167, L168, L170, L172, L173, L177, L179, L180, L184, L185, L187, L188, L191, L192, L195, L198.

Names, in that line order: `1 & 2 PET & HDPE Co-Mingled Bottles (Post Consumer)`, `ABS`, `EPS Densified`, `GPPS`, `HDPE`, `HDPE Buckets - Mixed Color`, `HDPE Buckets - White`, `HDPE Corner Boards`, `HDPE Crates`, `HDPE Frac Melt Loose`, `HDPE Frac Melt Regrind`, `HDPE Frac Melt Shred`, `HDPE HMW Drum Regrind`, `HDPE HMW Frac Melt Pallets`, `HDPE HMW Pallets (No Metal Re-Bar)`, `HDPE HMW Pipe Regrind`, `HDPE HMW Regrind`, `HDPE Injection - Crate Grade`, `HDPE Injection (Low Melt)`, `HDPE Injection Pallets`, `HDPE Knockdown Bins`, `HDPE Pallets`, `HDPE PARTS`, `HDPE Pipe`, `HDPE Purge - Black`, `HDPE Purge - Natural`, `HDPE Rolls`, `HDPE S/F Injection (5 Melt Minimum)`, `HDPE Totes Injection (Crate Grade)`, `HDPE Trays`, `HDPE-HMW Drum Regrind (Dirty)`, `HDPE-HMW Drum Regrind CLEAN - MIN MELT 0.04`, `HIPS`, `HIPS Trays`, `HMW Dunnage`, `HMW Pallets`, `LDPE Film`, `LDPE Film - Grade A`, `LDPE Mixed Color Film`, `LDPE Resin`, `LDPE Rolls`, `LDPE W/Surlyn - Natural Purge Blocks`, `Nylon`, `PC`, `PC Regrind`, `PC Sheet - Clear General Purpose`, `PC Sheet - Color`, `PE / PP Regrind Mixed`, `PET`, `PET Bottles - Post Consumer Bales`, `PET Clamshells`, `PET Clear Film`, `PET Flake`, `PET Floorsweep`, `PET Pellet - Bottle Grade`, `PET Trays`, `PET Trays - DIRTY`, `PET Trays (CLEAR)`, `PETG Trays`, `Plastic Pallets - No Metal`, `PP Co-Polymer Purge Scrap`, `PP Co-Polymer Scrap`, `PP Corner Boards`, `PP Corrugated`, `PP Corrugated - COLOR`, `PP Crates`, `PP Cups (Post Industrial)`, `PP NonWoven`, `PP Pallets - Clean`, `PP Parts`, `PP Purge`, `PP Regrind`, `PP Supersacs - NO LINERS`, `PP Trays`, `PP Tubs & Lids`, `PS Trays`, `PVC`, `PVC Fencing`, `PVC Flexible`, `PVC Siding`, `PVC Trays`, `TPE Runners`, `Wood Pallets – Reusable Standard`.

### Skip the unseeded token, no other field to copy (2)

- L143 PET Strapping - Opaque: attribute `opaque` has no master
- L144 PET Strapping (Translucent): attribute `translucent` has no master

### Leave, catalog names no polymer (14)

Existing sheet rows stay. Absent keys stay absent.

- L2 `#7 Mixed Pallets` stays mapped `PLASTIC_PALLETS`
- L3 `#7 Mixed Resin` stays mapped `MIXED`
- L16 `Clean Bales` stays `unknown`
- L26 `HDPE / LDPE Regrind` stays mapped `MIXED`
- L90 `IBC Totes` stays mapped `HDPE_HMW`
- L111 `Medical Gowns - NEW` stays absent
- L125 `PE / PET Regrind Mixed` stays absent
- L130 `PET / PVC / TRASH / OTHER - NO VALUE` stays absent
- L152 `Plastic Rolls` stays `not_material`
- L153 `Post Industrial Film - Clear` stays absent
- L154 `Post Office Pallets` stays mapped `PLASTIC_PALLETS`
- L155 `PP` stays mapped `PP`
- L183 `PS` stays mapped `PS`
- L194 `SPC-A (Small Plastic Containers: Grade A)` stays absent

Ledger total: 46 + 6 + 43 + 3 + 83 + 2 + 14 = 197.

## Validation

After the write, check every data line of `ERP-Products.csv` against this ledger. The step fails on the first missing or wrong line, and it prints one result per line: the catalog line number, the `source_value`, and `pass` or the field that differs.

- `add` and `promote`: one material row, `status=mapped`, and each seeded field in the ledger equals the sheet cell. Skipped tokens are absent.
- `fill`: each listed field equals the catalog value, and each `keep` field still equals the sheet value named above.
- `keep`, `present`, and `skip`: the key exists, `status=mapped`, the polymer is non-empty, and no filled cell was replaced.
- `leave`: an absent key is still absent. A key that exists still has the status and polymer named above.
- No `field_role` plus `match_key` pair appears twice. The file is in role, descending-count, match-key order.
- [`tests/test_material_mapping_masters.py`](tests/test_material_mapping_masters.py) passes.
- The nine keys above are `not_material`. `knockdown bins` is HDPE, `KNOCKDOWN_BINS`, stacked. `pp knockdowns w/ metal` and `hd parts and knockdowns` are the same grade and packaging. `nylon 6 regrind` is `NYLON`, `REGRIND`, `POST_INDUSTRIAL`, `gaylords`, with an empty filler.
- The loader test covers a NEED CO side dropped while the other side remains, and a `High Heat` note appended once beside the Alternate.

The check reads the two CSVs. It does not write a report file.

## Build evidence (auto)

- detected_at: `2026-11-25T21:23:36Z`
- conversation_id: `3faaf71a-aaf6-4a5b-b73e-6454eb3ad4f9`
- generation_id: `84ca3874-d1f7-4e55-983a-f3a5c7f05687`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-IB-Odoo-19-LOCAL-IB-Odoo-19/agent-transcripts/3faaf71a-aaf6-4a5b-b73e-6454eb3ad4f9/3faaf71a-aaf6-4a5b-b73e-6454eb3ad4f9.jsonl`
- todos at build time:
- `add-missing`: completed
- `map-six`: completed
- `fill-blanks`: completed
- `leftovers`: completed
- `notes-needco`: completed
- `phrase-brief`: completed
- `sort-dedupe`: completed
- `validate-lines`: completed

