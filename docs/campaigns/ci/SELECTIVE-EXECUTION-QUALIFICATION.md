# Selective execution on pull requests: hosted qualification

Founder direction, 2026-12-27: measure real hosted runs on representative pull requests
before any other repository is changed. Core pin under test: `Quantum-L9/l9-ci-core`
`a2f480c3`, which contains its #808 (at most 40 test files) and #807 (receipt reuse).

Before: #2404 selected 901 of 901 test files and #2399 410 of 900. Both were stopped at
about 124 s by the 120 s limit (runs 52042639830, 52054177564).

Results are added when the runs finish.
