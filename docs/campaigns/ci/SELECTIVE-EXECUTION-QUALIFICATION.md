# Selective execution on pull requests: hosted qualification

Founder direction, 2026-12-27: measure real hosted runs on representative pull requests
before any other repository is changed.

**Verdict, 2026-12-29: not yet qualified.** One case, a dependency or configuration change,
still reaches the 120 s test stop. The cause is found and the fix is open in
`Quantum-L9/l9-ci-core`: tests that only mention `pyproject.toml` took the places of those that
read it. The same change then runs 9 files in 25 s locally.

Each case is a comment-only edit pushed to pull request #2410 and removed again. Times are
Core's required check, "Analyze (central Core)", on GitHub's runners.

| Change | Test files selected | Before | Now | Tests finished | Run |
|---|---|---|---|---|---|
| Documentation only | 0 | 18 s | 18 s | none to run | 52071790313 |
| Small Python | 2 of 1,137 | 184 s, stopped | 95 s | yes | 52245797534 |
| Shared test helper | 20 | 174 s, stopped | 108 s | yes | 52472909280 |
| Decision contract | 36 | 179 s, stopped | 156 s | yes | 52246141407 |
| Broad, 30 files | 20 | 161 s | 141 s | yes | 52473726269 |
| Selection unresolvable | 3 | 98 s | 97 s | yes | 52474288263 |
| Dependency or configuration | 20 | 191 s, stopped | 187 s | **no, stopped** | 52472315026 |

- No case selects the whole suite; the most is 40 files of 1,137 (3.5%). Before this work
  #2404 selected 901 of 901 and #2399 410 of 900.
- About 45 s of every code run is setup before the first test, so a small change does not reach 60 s.
- An identical tree in a merge queue is reused: `Quantum-L9/.github` run 52069932642 took
  15 s. This repository has no merge queue. A re-run of the same run repeats the work.
- CodeQL runs beside this check and took 197 to 338 s on the Python changes measured.
- What a pull request leaves out runs in the nightly full suite. Nothing here counts it as passed.
