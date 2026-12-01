Status: ACCEPTED-DESIGN — 2026-12-01. Split verbatim from [MASTER_LEDGER.md](../MASTER_LEDGER.md) §5.3.

### 5.3 Match viability, `query.viability` schema `plasticos.viability/v2`
- Ordered tiers `{load_lbs, max_miles, full_score_miles?}`; linear interpolation between tiers; pack defaults when absent; a refused key never refuses the match; outcome reported under `parameter_groups.viability`.
- Operator tiers: 12,000 lbs -> 200 mi; 20,000 lbs -> 300 mi; 40,000 lbs -> full score to 300 mi, hard limit 500 mi. Weight only ("Let's just assume We only use 53' Trailers"). Tunable inside the PlasticOS tile, System Admin only ("PlasticOs is for admin only").
- Later (design note only): net-back per lb ranking: "the perfect buyer pays .05/lb higher than everyone else and is .03/lb freight further still netting .02/lb more".

