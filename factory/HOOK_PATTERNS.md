# Hooks and story - the patterns the planner works from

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


## THE HOOK RULE - READ BEFORE ANYTHING ELSE (9 Nov 2026, every brand of Kamay's)
Kamay, 9 Nov: "the hooks are still very weak... come up with a rule that ALWAYS gives the best,
most efficient hooks." What 258 KT clips with real Instagram numbers say (posted before 7 Nov):

1. **THE TOPIC IS THE HOOK'S FUEL. Pick the moment for it.** Clips about something the viewer
   OWNS or lives with every day - their mortgage, house, credit card, car, debt, bank, taxes,
   paycheck (WB: their food, their cholesterol, their skin, their water) - got a median **727
   views vs 302** for everything else (n=17, LOW but the biggest effect we have; the all-time
   tops are all this: mortgage 8,545 · your house 7,497 · rich cards can't carry debt 2,460 IG +
   **107,500 TikTok**). Abstract self-help (pain, suffering, excuses, habits, mindset, manifesting
   steps, "two ears one mouth") median 273. **Every day, at least 2 of KT's clips are
   owned-money-object moments when the episodes have them; say so in the plan note when they do not.**
2. **The hook names THEIR thing and says the opposite of what they believe**, or a specific sum
   with a twist: `Why your house is keeping you broke` · `Why a mortgage is a scam` · `He lost
   $65M. Then this` (skip 24%, best hold) · `How $300 million was never real`.
3. **Never a famous name without stakes for the viewer** (`How this book made Liberace rich` 57,
   `What Michael Jordan missed the most` 66). A name only next to a sum or an outcome.
4. **Words are judged by Trial Reels, not by us.** Word rules separate weakly: the strictest
   word gate we tested would have blocked 14 of the top 30 clips; "you/your" makes no difference
   (306 vs 327). So every day one clip goes out with 7 hooks to non-followers (fixed 9 Nov: the
   7-in-a-burst posting was being refused by Instagram) and `state/variants.json` keeps the
   winners. **Before writing hooks, read the last scored winners and copy their SHAPE.** The growth
   strategist rewrites this section's examples from those winners - the rule updates itself.
5. **Per platform:** TikTok and Instagram reward the hook; YouTube is capped by retention (the
   hook barely matters there). Never judge a hook by one platform's numbers.

This applies to KT and WB (Kamay's). Yaren's AR and VSC follow it only after her yes.


Adapted for Kamay from the master content prompt he was taught (Daniel's workshop, Sept 2026),
plus what this account's own numbers have proven. Our hook is **two short lines, six words total**,
burned on the clip for the first 3 seconds, so every pattern below is compressed to that size.

## NEWEST: what 204 KT clips say (25 Dec 2026, Instagram, posted 15 Nov-24 Dec, latest sample per clip)
- The first seconds decide everything: Dec 1-22, the 14 reels with skip rate under 40% got a median 2,399 views and 42% of all KT Instagram views; the other 102 got a median 394.
- Opener, median views: How to 1,872 / Rich people 1,790 / The secret to 1,550 / The rich 1,167 / Stop 565 / Never 451 / This is why 326 / Why 268 / anything else 239 (76 of 204 reels opened with "anything else").
- Wide "movie" look: 14 reels, median skip 62.7%, none under 40%, median 216 views. The archive look did better (median 323).
- Length made no difference (45-60 s, 61-90 s, 90+ s all within 270-490 median).
- So: when a source has more than one honest moment, take the one Kevin opens with "How to", "The secret to", "Rich people" or "The rich". His words only, always (CLIP RULES above).

## READ FIRST: what 259 KT clips say (1 Nov 2026, Instagram views, latest sample per clip)
Kamay on 1 Nov: "our hooks and quality still are not as high as I want... something is missing."
The numbers agree. Median 344 views. The winners are BOLD, CONTRARIAN MONEY CLAIMS with stakes:
`$5,000 became $5 billion` 12,930 · `Why a mortgage is a scam` 8,543 · `Why your house is keeping
you broke` 7,494 · `How winners earn their scars` 3,828 · `Why land rich means cash poor` 3,660 ·
`How he won $250,000 at blackjack` 3,091. October drifted into a safe template and it died:
`Why Charlie Munger never loses control` 95 · `Why winners act without being told` 85 ·
`What Michael Jordan missed the most` 65 · `How your mind beats 20-degree cold` 65.
**So, from now on:**
1. **Say the boldest TRUE thing in the clip, the way Kevin would say it.** A villain (the bank, the
   mortgage, school, your house), a big number, or a reversal ($5,000 -> $5 billion). Not a summary.
2. **Never the `Why <famous person> never/always <verb>` template.** A famous name only with a sum or
   an outcome next to it (`What Rockefeller said about getting rich` worked; `Why Edison never went to
   bed` was luck).
3. **Picture + stakes for the VIEWER**: your house, your money, your kids, you broke. "Self-help
   abstracts" (control, mindset, warrior, winners act) fail every time.
4. **Six words, two lines, and the first line alone must already stop the thumb.**
5. **Trial Reels decide the words** (PLANNING.md "TRIAL HOOKS"): every day one clip is posted with 7
   hooks to non-followers; `state/variants.json` records the winner. Read the last winners before
   writing hooks, and use the winning SHAPES.

## What the numbers said on 23 Sept 2026 (n=62, see MASTERY.md)
- On TikTok, `What...` openers beat `Why...` beat `How...` by a wide margin. On Instagram "How" still works. YouTube ignores the hook entirely - it is capped by retention.
- Saying **rich / wealthy** (when Kevin really is talking about them) is the single strongest word we have measured.
- A **number** in the hook helps: the best hook to date is "The 30% rule every wealthy person follows".
- A hook with no concrete subject ("Why your beliefs are not yours") is the weakest shape there is.

## The rule under all of them
- **A hook must name something the viewer can PICTURE - a number, an age, an amount.** 24 Sept 2026,
  Kamay killed two of my three suggestions: `One word made him millions` and `He changed one word in
  a newspaper ad` - "its BS, it dosnt tell anything". Only `A million dollars before he turned 18`
  survived. A mechanism tease ("one word", "this trick", "a stranger") is not a promise; it is a
  riddle wearing a promise's clothes. If the hook has no concrete thing in it, it is not finished.
**Concrete is not enough - it needs stakes.** 5 Oct 2026: `Why it took her / 3 hours` had a
number and a Why and said nothing: whose 3 hours, and why would I care? A picture with no stake in it
is trivia. Tie the concrete thing to what the viewer wants, fears or recognises (`She enjoyed it / because she'd lose it`
is still weak; `How to own things / without fear of losing them` pays the clip). `check_plan.py` enforces it.
**Hook the biggest concrete fact the clip actually pays.** Write the facts out first - the
number, the name, the mechanism - and hook the strongest. An incidental detail (a stranger, a
place, a day of the week) is never the promise.
A hook promises; the clip must pay. Never write a hook Kevin does not deliver inside the clip.
Pick the pattern that matches the clip's psychological trigger. **Never use the same pattern
twice in one episode** - six clips should pull six different levers.

## The bank

**RESULT** - the thing they get
- `How rich people actually buy houses` (the 180K winner: a method, stated plainly)
- `What billionaires do differently`
- `The one thing that ends [problem]`
- `Three things that changed when he stopped [habit]`

**TIME** - speed or delay
- `How he made $1M before 18`
- `What 30 days of this did`
- `Why you're still broke after [years]`

**EFFORT** - it is easier than they fear
- `You don't need capital. You need this.`
- `No degree, no staff, no office`
- `It isn't discipline. It's a system.`

**CALLOUT** - names the exact person watching
- `If you're working and still broke`
- `For anyone who read every money book`
- `If you're over 30 with no savings`

**CONTRARIAN** - flips a belief they hold
- `Live within your means is a lie`
- `Positive thinking isn't enough`
- `Saving money keeps you poor`

**PAIN** - the cost of staying the same
- `Why your paycheck disappears`
- `The day he realised he was broke`
- `Busy is not the same as rich`

**MECHANISM** - the how, the system, the trick
- `The formula he used for $100K`
- `Three steps, in this order`
- `The question that exposes your problem`

**TRANSFORMATION** - the before and after
- `From prison to $100K months`
- `He lost $65M. Then this.`
- `Broke at 40, rich at 45`

**CURIOSITY** - the gap they must close
- `What nobody tells you about debt`
- `The one word that cost him millions`
- `What a bank teller told Ray Kroc`

**CONTROVERSY** - the polite lie, named
- `"Do what you love" is a trap`
- `Your mortgage was designed this way`
- `The advice that keeps you working`


## The Format Book (100 viral reels, read 23 Sept 2026)
Kamay was given a book of 100 real reels with their hooks, captions and scripts (Advice, Easy-to-use,
Opinion, Relatable, Storytelling). Their niches are lifestyle, not money, and most need someone on
camera - but these shapes transfer to a clip of Kevin talking. The full book is on the Mac at
`~/Kamay/work/format_book.json`; it is other people's work and never goes in this repo.

**Shapes worth stealing**
- **The quoted objection, answered.** Hook is what they say; the clip is the answer.
  `"I don't have money to invest"` -> Kevin's answer. (Relatable #8, #9, #21, #23)
- **The numbered promise.** `3 things that keep you broke in your 20s`, `13 things every traveller regrets`.
  Only use it when the clip really does list them, and put the number in the hook.
- **"If I had to start over"** - the expert replaying the beginning. (Advice #21)
- **"N signs you're ..."** - recognition before advice. (Relatable #22, #25)
- **"Steal my ..."** - permission framing, makes a method feel like contraband. (Advice #12)
- **The age/authority stamp**: `Advice I'd give as a sleep doctor for a decade`. For us that is Kevin's
  own record: `What 40 years of selling taught him`. Never invent a credential.
- **"(read caption)"** - the hook sends them to the caption, where the real list lives. Works on
  Instagram only, and only when the caption pays it off. (Advice #3, Opinion #14)
- **The counted life**: timestamps or prices as the whole overlay (`6:54PM ... 7:44PM`, `Rent 16,000`).
  We cannot film this, but the same trick works over Kevin's numbers.

**What we cannot use** (needs a face on camera or a filmed bit): POV day-in-the-life, the dirty-lens
pattern interrupt, reaction cutaways, the 10/10 rating bit. Do not write hooks that promise them.

## The story, inside the clip
The same arc decides WHERE a clip starts and ends:
**hook -> minimum context -> tension -> the turn -> the payoff.**
- **Start at the tension, not the beginning.** Cut the wind-up. A clip may start on the problem,
  the stranger's question, the number - never on Kevin clearing his throat toward a topic.
- **One open loop.** The first sentence should make the viewer need the last one.
- **Specific beats general** - a number, a name, a place. "$65 million overnight" holds; "a lot of
  money" does not. Prefer segments where Kevin names something real.
- **End on the turn**, the line that pays the promise. Never on a setup for the next question.

## The caption, same discipline
- The first line is all most people read: it must work alone, and it must NOT repeat the hook word for word.
- One idea per paragraph. Benefit before explanation. Contrast makes value visible (before/after, their way/his way).
- Answer the obvious objection inside the caption ("this only works with money to start" - say why it doesn't).
- **One** call to action, never two.
