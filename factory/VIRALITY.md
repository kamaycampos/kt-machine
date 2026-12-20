# WHAT REALLY MAKES A CLIP GO VIRAL - research notes (3 Nov 2026)

<!-- CLIP-RULES:START v1 (20 Dec 2026) - this block is IDENTICAL in every file that plans or builds clips, in every repo. Change it everywhere at once or not at all. -->
## CLIP RULES - one team, one standard (read first; they win over any older line below)
1. **The hook is only words spoken in the clip.** Every word of the hook is said by the speaker between start_words and end_words. Only a / an / the / and / of / to may be added. Never add a number, a sum, a claim or a phrase he does not say there ("rich", "secret", "never" only if he says them). Where the free planner runs, `factory/gh_planner.py` drops any hook that breaks this.
2. **The proven style, made from his words.** Choose moments where he himself says a winning opener (The secret to / This is why you should / How to / Never / Stop / You need to / If you want ...). Cut his own sentence into two short lines that fit the 780px safe zone. If no honest hook fits the moment, it is not a clip.
3. **Second zero is the hook.** Start on the sentence where he says it, never on a wind-up. End on the payoff, on a finished sentence.
4. **The caption says only what the clip says.** His words and his facts from inside this clip. No added facts, names, numbers or promises.
5. **Health and earnings claims wait for a person.** Our own words never claim a cure, a health result or an income. If the speaker says one (cleanse, detox, testosterone, burn fat, vitamins, supplements, heal, cure, cancer, disease, "you will make $..."), mark the clip `"compliance_review": "<why>"` in the plan. It is held before posting (`done` + `held` in state/manifest.json) until Kamay clears it.
6. **The brand's speaker on camera, clean words, the brand's lane.**
7. **A posted clip is never re-cut. A queued clip with a wrong hook is held and rebuilt** (a plan with `"replaces"`), never posted as it is.
8. **Every planner (Claude, the free planner, a member's copy) follows this same block.** The code gates enforce it. Nobody works around another's gate.
<!-- CLIP-RULES:END -->


Kamay, 3 Nov: "same way you research it, why can't we do it for going viral? what are the real
deep hidden causes of going stratospheric viral? all this is so we can go viral and hit our numbers."

Confidence: [Certain] = the platform said it / peer-reviewed. [Likely] = consistent across many
sources. [Guessing] = inference for us.

## 1. THE HIDDEN GATE: originality (could be capping us right now)
- **[Certain] April 2026, Instagram (Mosseri):** accounts that MAINLY post content they did not
  create, or did not meaningfully transform, are **no longer recommended to non-followers** -
  Reels, feed, Explore. Followers still see them. Virality IS non-follower reach, so an account
  under this rule cannot go viral no matter how good the clip is.
  ([TechCrunch](https://techcrunch.com/2026/04/30/instagram-restricts-reach-of-content-aggregators-in-new-crackdown/),
  [PetaPixel](https://petapixel.com/2026/04/30/new-instagram-policies-target-reposted-content/))
- What does NOT count as original: minor edits, watermarks, credits. What keeps reach: remixing,
  real commentary, Instagram's repost tools, **collab posts**, and accounts with a licence or the
  creator's permission. [Likely, secondary coverage]
- **[Guessing] Why this matters for us:** KT, WB and AR post Kevin Trudeau's own footage. Our
  hooks, captions and grade may count as "minor edits". Trial reels go ONLY to non-followers, so
  if an account is flagged they show nothing at all.
- **CHECK FIRST:** each account's reach split followers vs non-followers (Insights / API). If
  non-follower reach collapsed after late April 2026, this is the cause, not the hooks.
- Ways out, in order: (1) written permission or licence from Kevin's side (GIN affiliate terms?);
  (2) collab posts with his account; (3) real transformation: our own voice-over or on-screen
  commentary, a lesson card, a reaction format - not just a caption.

### MEASURED 3 Nov 2026 (reach_audit.yml, Instagram's own numbers) - WE ARE NOT CAPPED [Certain]
| Account | Followers | Reach, last 14 days | From non-followers |
|---|---|---|---|
| KT @kevin_trudeau_student | 4,593 | 18,601 | 96% |
| AR @theawakenedrise | 215 | 8,661 | 99% (growing every window: 1.1K -> 8.7K) |
| WB @wb_organics | 16 | 2,118 | 100% (growing: 762 -> 2,118) |
Instagram IS recommending all three to strangers. The originality rule is not the problem today.
**The real KT problem:** reach per 14 days 77K -> **103K** (9-23 Sept) -> 30K -> 16K -> 19K, with the
non-follower share unchanged. Fewer clips get pushed, not a block. Over the same weeks **shares per
reel fell from 9.4 to ~3** (state/metrics.json) while skip rate stayed ~48-50% - the drop is in
SENDS, Mosseri's strongest signal with non-followers. [Likely] The next lever is clips people send.

## 2. The three signals Instagram ranks by [Certain - Mosseri, Jan 2025]
- **Watch time** (matters on every surface), **likes per reach**, **sends per reach**.
- Likes weigh slightly more with followers; **sends weigh more with non-followers**. Mosseri:
  sends per reach "correlate more ... with overall reach than anything else."
  ([Social Media Today](https://www.socialmediatoday.com/news/instagram-shares-algorithm-insights-2025/738034/))
- So the viral clip is the one people **DM to a friend**. Ask of every clip: who would someone
  send this to, and why? ("this is so you", "we need to do this", "told you so").

## 3. Why people share: high-arousal emotion [Certain - Berger & Milkman, J. Marketing Research]
- Content that triggers **high-arousal** emotions spreads most: **awe** (positive), **anger** and
  **anxiety** (negative). Low-arousal emotions (sadness, contentment) spread least. Arousal, not
  positive vs negative, decides it.
  ([paper](https://www.blueclaw.co.uk/aboutama/documents/jmr_forthcoming/online_content_viral.pdf),
  [APA podcast](https://www.apa.org/news/podcasts/speaking-of-psychology/viral))
- Berger's STEPPS: **Social currency** (sharing makes ME look smart), **Triggers** (everyday cues
  bring it back), **Emotion** (high arousal), **Public**, **Practical value** (useful = shared),
  **Stories** (the lesson rides inside a story).
- For Kevin: awe = "a billionaire did THIS"; anger = "they hid this from you"; anxiety = "you are
  losing money every day you don't know this"; practical value = a step the viewer can do today.

## 4. The first seconds and the finish [Likely - consistent across creator analyses; no official spec]
- The first 2-3 seconds are the main filter (swipe-away). Completion rate and **rewatches** are
  the strongest positive signals on TikTok and Shorts. Endings that loop back to the start get
  rewatched. ([summary](https://dev.to/kyle_clipspeedai/youtube-shorts-algorithm-in-2026-what-actually-determines-whether-your-clip-gets-pushed-1g3g))
- Our own numbers already say it (FIRST_3_SECONDS.md): top clips skip 36.8%, the rest 47.8%.

## 5. What this means for the machine - candidate builds, none started
1. **Measure the gate:** non-follower reach % per account per week, before/after April 2026.
2. **Score clips by sends, not likes:** sends per reach from Insights into the scoreboard and
   the trial-reel winner (today trials score views only).
3. **Planner rule:** every clip names its share reason (who would you send it to) and its
   high-arousal emotion (awe / anger / anxiety) - same as the hook test, one level deeper.
4. **Transformation:** prototype a format with our own commentary (voice or on-screen lesson),
   shown to Kamay first, for the originality rule.
5. **Loops:** end on a line that sends the viewer back to the hook.

## 6. CAPTION STYLES ON SCREEN - the study (14 Nov 2026; Kamay: "study viral caption styles across platforms and keep adding them")
**How strong the evidence is: weak.** No independent 2026 study isolates one caption style and
measures retention. What exists is caption-tool sellers' own analyses (they sell the styles) and
our own measurements. Treat every percentage below as a seller's number.
| Claim | Source | Weight |
|---|---|---|
| 80.2% of "viral-tier" clips carry burned-in captions; 78.6% of those are animated (13.5M clips, Jan-Mar 2026) | OpusClip (sells captions) | correlation, vendor |
| Word-by-word / 2-3 word bursts, the word being said marked, beat a static sentence | several vendor guides, all agreeing | [Likely], not controlled |
| Fast content: pop / flash. Teaching and stories: karaoke or BUILD (the line fills in with the voice) | vendor guides | [Guessing] |
| One accent colour, never five; heavy typeface (Montserrat Black / Bebas); a small scale-up on the key word | vendor guides | [Likely] |
| Time-synchronised word highlighting improves comprehension | 2023 arXiv paper (language learning) | indirect |
| The five reels Kamay sent (EPISODE_PATTERN.md 6d): tiny plain words, ONE big word, colour on the money line, words stacked around the head in a list, words behind the head | measured by us, frame by frame | [Certain] they do it; not proof it is why they went viral |

**What our clips already do** (`play_ass`): 2-3 word bursts; the leaned-on word big, gold, popping in
on its own sound; two-word captions split left / right of his face.
**Added 14 Nov:** PLAIN captions are BUILT word by word - the line is readable ahead, each word turns
full when he says it (`KT_PLAY_BUILD=0` switches it off). It is the one style every source agrees on
and it is his own rule ("land on the exact second").
**Next, in order, each proven on a real-words test clip before it goes live:**
1. STACK - when he lists three things, the three words stack beside his head, each on its sound (his "Private Jet" reference).
2. COLOUR ON THE MONEY LINE - a whole sum ("$250,000") in one colour, large, alone on screen.
3. BEHIND THE HEAD - one huge word passing behind him (needs a cut-out of Kevin; Episodes first).
**How we will know:** the daily strategist already ranks by skip rate and watch time; clips built
from 15 Nov carry the build. Compare the 20 standard clips after it with the 20 before (same look).
Not a look test: one look, one change at a time.

Sources: opus.pro/blog/why-viral-tiktoks-use-captions · blitzcutai.com/blog/video-caption-styles-ranked ·
blitzcutai.com/blog/word-by-word-captions-vs-full-sentence-captions · clipspeed.ai/blog/11-caption-styles-ranked-viral-performance-2026.html ·
captions.ai/help/guides/engagement/caption-styles-by-platform · bytecap.io/blog/science-of-silent-viewing-short-form-video-retention
