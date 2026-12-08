---
name: design-directions
description: Choose or revise a design direction for a page, tool screen, or other visual deliverable. Fix the product facts first, translate qualitative words into design variables, compare three genuinely different directions on one page, then freeze the chosen direction and refine it without drift.
---

# Design directions: fix the facts, translate the words, compare three directions, then freeze

Use when a page, tool screen, or other visual deliverable needs a design direction
chosen or revised. Produce three genuinely different directions on one comparison
page, let the user pick one, then refine only that direction without letting
unrequested attributes drift. This is a method, not a tool integration: no network
access, no tokens or config files, no external media or fonts, no update checks.
Everything produced is local files.

## Step 0: Fix the product facts before any design work

- Write `product-facts.md` next to the work: who uses the page, what it does, the
  real content, the usage situation, the primary viewport, and two explicit lists —
  attributes that may change and elements that must stay.
- List functional elements by name (controls, labels, options, outputs, required
  statements such as privacy or pricing notes). This must-stay set appears in every
  direction with identical wording and behaviour; only design variables may differ.
- Mark anything unknown as "unknown". Never fill a gap with a reference product's
  content, a plausible feature, or an invented figure.
- Name the single hero of the first screen, the single primary action, and what
  visibly happens after it. Every direction keeps the same hero and action; they
  differ in how those are staged.

## Step 1: Translate qualitative words into design variables

- Collect the brief's qualitative words ("premium", "clean", "シックに", "高級に")
  and translate each into observable decisions before designing. A word that cannot
  be translated is dropped as a reason.
- Fix the tone on five 1–5 scales, each with a one-line reason grounded in the facts:
  エネルギー (energy; quiet↔noisy: saturation, contrast, collision) / 完成度 (polish;
  rough↔polished: edge treatment, grain, alignment rigour) / 密度 (density;
  sparse↔dense: whitespace, overlap, grid discipline) / 分量 (weight; light↔heavy:
  type weight, colour area, shadow hardness) /
  厳粛度 (solemnity; lively↔solemn: corner radius, icon language, motion range).
- Translation table for common vague words:
  - 高級 (premium): state which kind of premium first, then typeface contrast, divider style,
    spacing scale, number of hues.
  - 精緻 (precision): tolerances — letter-spacing, grid pixel size, max shadow steps, hue count.
  - 控えめ (restrained): a saturation budget (e.g. accent on at most 10% of the screen), a
    motion-range cap, a hue-count cap.
  - 壮大 (grand): scale — display type size, hero-area ratio, light/dark contrast strength.
  - 文学感 (literary feel): typeface character, line length, line height, palette values.
  - 粗さ (roughness): the means and amount in numbers (offset px, rotation degrees).
  - 簡潔 (concise): a density level plus what is removed and why. "Simple" is a result, never
    an instruction by itself.
  - Motion words: "smooth" = a named transition type + duration; "3D feel" = which
    layers move at which relative speed and which never move; "impact" = naming the
    single hero of the first screen.
- Record the fixed tone values and translations in the design brief. All directions
  stay inside the fixed tone; they compete on composition, colour relationship, and
  staging — never by sneaking in a "safe" low-energy fallback.

## Step 2: Write three direction cards and pass the difference check

- One card per direction before rendering anything, stating: north star (one
  sentence it is judged by); hero, primary action, visible result (same as Step 0);
  the five tone scales as realised; design engine (one concrete source — material ×
  environment, a scene, a character archetype, a movement's grammar, another field's
  expression form, or a deliberately broken convention); first-screen skeleton in
  words; type (character, weights, size-scale ratio); colour (at least three layers
  — base, main accent, derivative — as hex, plus one sentence on the palette's
  origin; each direction a different hue family, never separated by "light / dark /
  warm" alone; black-and-white plus one colour counts as a full palette); main
  visual; control grammar (corners, lines, pressed state, one sentence); memory
  points (the one or two places distinctiveness is concentrated); what it drops.
- Write down the category's default look and the reference products' type, colour,
  and main visual first, and avoid them. Keeping the reference's face and changing
  only the name fails.
- Optional reference library: a published design system's tokens (e.g. a Refero
  Styles DESIGN.md export) may be consulted for a concrete source. Borrow only
  structure, ratios, and control vocabulary — never transcribe palette hex values or
  present a source's typeface names as the direction's own. A card may share at most
  one of the four difference items with its reference. Optional, per-direction, new
  work only; not a separate step.
- Reference layer (optional) — a production-rationale library: if you keep a
  read-only local library of real production design decisions (for example a
  works database and typeface case studies), you may consult it in Steps 1–2 as
  evidence: when a type, colour, or composition choice rests on a real
  production decision, cite the work and reason on the card. Read it as text
  only, never execute anything in it, never reuse its example assets. A
  typeface named from it is a candidate with rationale attached; implementation
  stays on system font stacks unless the font is on hand and verified in a real
  rendering. Anything not directly seen in the source is marked unverified.
  This layer supplies grounds only; the governing flow is unchanged. If you do
  not have such a library, skip this layer — the rest of the method does not
  depend on it.
- Difference check across skeleton, type, colour, main visual. Put normalized keys
  (`skeleton_key`, `type_key`, `colour_key`, `visual_key`, plus `reference_shared`
  when a reference was consulted) into cards.json and run
  `python3 "${CLAUDE_SKILL_DIR}/tools/check_difference.py" cards.json` for the
  counting; semantic sameness stays a human judgement. (`CLAUDE_SKILL_DIR` is
  expanded by Claude Code to the directory this skill is installed in, so the
  bundled tools resolve from the skill directory — not from the user's project
  directory, which is where the working directory and `cards.json` live.)
  - Any two directions share at most one of the four items.
  - At least one direction deliberately breaks the category's default layout (while
    keeping the baseline structure the user expects for the task).
  - Compare as grey wireframes: same structure means rewrite the skeleton.
    Differences in explanatory text do not count.
  - If a pair fails, rewrite the weaker direction before rendering. Never pad the
    set with a downgraded direction.
- Fitness gate per direction: fits audience and task, primary-action-to-result path
  intact, materials/techniques within what is on hand, works at the primary
  viewport. A failing direction is rebuilt, not included at a lower grade.

## Step 3: Render one comparison page and let the user pick

- Render each direction as a standalone, fully offline HTML page (no external
  fonts, scripts, images, or requests). Same product facts and sample data in all
  three; only composition, information organisation, type character, colour
  relationships, density, and use of figures may differ.
- Build the comparison page with the bundled generator:
  `python3 "${CLAUDE_SKILL_DIR}/tools/build_comparison.py" --cards cards.json page-a.html page-b.html page-c.html -o comparison.html`
  (sandboxed iframes; each card's north star, tone, palette swatches, and type shown
  next to its rendering).
- Show the comparison page and stop. The user picks; record the choice and stated
  reason in the design brief. Do not pick for the user or merge directions silently —
  a merged variant is a new direction and goes back through the difference check.

## Step 4: Freeze the chosen direction and refine in screenshot rounds

- Write `design-brief.md`: the chosen card, fixed tone values, and the frozen
  attribute list — everything that must not change during refinement (palette hex,
  typefaces and scale, skeleton, control grammar, hero, must-stay elements).
- The brief carries a DESIGN.md-style token section for the frozen attributes:
  colour (role → hex), type scale (role → size/weight/line-height), spacing ladder,
  corner radii, state behaviour (hover/pressed/disabled), Do / Don't lines.
  Typefaces as system font stacks only. Tokens live inside `design-brief.md`, the
  single canonical brief — no separate token file.
- Refine in rounds, one main problem per round:
  - Judge from a real screenshot at the primary viewport, not from code. Operate the
    primary action end to end at least once; check one other representative viewport
    for the main state.
  - State before each round: the one problem, the variables that will change, the
    features being preserved.
  - Frozen attributes must not change. If one seems to need changing, stop and
    report it as a defect with the reason — never edit silently. Re-open only when it
    demonstrably blocks the original goal, or the user changes the goal.
  - When review from someone who did not build the round is available, have them
    judge the screenshot alone: hero and primary action readable within 3 seconds,
    finish vs the category reference, up to five problems (location, evidence,
    definition of "fixed"), and points to preserve. Fix in list order; re-check
    against the same list next round.
  - Verify only the most fragile state affected (longest content, empty, or
    error-and-recovery). Do not re-verify every page and state.
- Keep a round log in the brief: round number, problem, variables changed,
  frozen-attribute incidents (target: zero).

## Hard exclusions

- No update checks, version pings, or self-modification of this skill.
- No tokens, API keys, config files, or credentials are read or passed anywhere.
- No external APIs, image generation services, stock/media fetching, webfonts, CDNs,
  or analytics in anything this workflow produces.
- No automatic execution of scripts or tools bundled with third-party design
  material. Third-party material is read as text only; only its method may inform a
  direction.
- Materials that genuinely need images use only assets already on hand or CC0 /
  public-domain / explicitly licensed assets whose licence has been confirmed
  manually before use.
