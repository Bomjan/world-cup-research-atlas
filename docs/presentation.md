# Tutor presentation guide

Start the app using the README. Check `/healthz`, then reset all filters.

## Walkthrough

1. **Scope:** 964 matches, 22 tournaments, 1930–2022. Exclude 2026 and the
   unplayed 1938 walkover. Goals include extra time, but exclude shootout kicks.
2. **Scoring trends:** Average goals fell by 0.228 per match per decade.
   Early high-scoring tournaments drive the trend. Recent results vary.
3. **Home advantage:** Mean outcome score: hosts 67.0%; non-hosts 48.1%.
   Difference: 18.8 **percentage points**. Each tournament has equal weight.
4. **Competitive balance:** Average absolute goal difference fell by 0.115
   per decade. Smaller margins mean closer scorelines.
5. **Filters:** Select 2022, Argentina, Final. Show the 3–3 score and download
   the CSV. Charts follow filters; tests use all 22 tournaments. Reset afterwards.
6. **Methods:** Show data definitions and limitations. Use the notebook for
   hypothesis tests and confidence intervals.

## Key explanations

**Outcome score:** Win = 1, draw = 0.5, loss = 0. Shootout games count as draws.

**Unit of analysis:** One tournament (n = 22). The test weights tournaments
equally; the outcome bars pool team appearances.

**Trend tests:** Two-sided permutation tests of Pearson correlation. Skewed
residuals motivate this method. Linear slopes describe change per decade.

**Host test:** One-sided paired t-test of host minus non-host outcome scores.

**p-value:** How unusual the result is under the null model. It is not the
probability that the hypothesis is true. Holm correction covers three tests
at α = 0.05.

**95% confidence intervals:** BCa bootstrap for trends; paired-difference t
interval for hosts. All intervals are unadjusted. Resampling uses seed 2026.

**Limits:** Association does not prove causation. Team strength, opponents,
and host selection are uncontrolled. Repeated teams and changing formats may
violate independence or exchangeability.

**Source:** Kaggle version 2, with a startup checksum. The 2022 total matches
FIFA's 172 goals in 64 matches. Not every historical result is independently
verified.

The final report should name the implemented **Dash + Plotly** stack in place
of the proposal's conflicting FastAPI/Streamlit references.
