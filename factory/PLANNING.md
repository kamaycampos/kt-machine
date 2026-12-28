# Weekly clip planning - the playbook (for the scheduled cloud agent)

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


## RUMBLE HOLDS EVERY KEVIN EPISODE (27 Dec 2026, Kamay)
Kamay: "there is same or more episodes in rumble than yt". Rumble (rumble.com/c/TheKevinTrudeauOfficial, videos AND
livestreams tabs, every page) carries the same episodes as his YouTube, sometimes more. An earlier "not on Rumble"
was a bug, never a fact. Never assume Rumble has fewer episodes, never say a brand is short of footage. The factory
stocks every full episode there at 720p+ (the build gate; sharpest first): factory/rumble_stock.py,
factory/rumble_catalog.py, factory/gh_planner.py all_episodes(). His older shows are on Rumble only at 480p or lower
(27 Dec 2026 downloads: 480p); they stay out while the 720p gate stands. If an episode seems missing, the crawl or a
filter is wrong - fix the code, not the expectation.


> **TOKEN RULE - EVERY TURN SPENDS KAMAY'S WEEKLY CLAUDE LIMIT (12 Dec 2026).** A run that hit the limit 8-11 Dec
> stopped ALL planning for 3 days. The 12 Dec KT run read ~100K tokens (7 docs, check_plan.py's source, six whole
> transcripts) for 2 clips. So: (1) never read a .py file - `check_plan.py` prints every problem, fix what it prints;
> (2) read each doc once and only the ones this playbook names for the step you are on; (3) read a transcript's
> `_blocks.txt` once, skim its money stretches, and drop an episode after its first screen when it is a pitch,
> politics, a guest or already mined; (4) write all plans, then run check_plan on all of them in ONE call;
> (5) no `git log` archaeology - the prep prints what you need. Same quality, fewer turns.

> **BUILD THE HOOK FIRST, BEFORE YOU CUT (16 Dec 2026, Kamay: "whoever is making the hooks ... should already build them from scratch").**
> For every moment, write the hook before anything else, in this order: (1) find the one thing Kevin promises the
> viewer in that moment (money, a habit, a way out, a secret); (2) put it after a proven opener from THE HOOK FORMULA
> below ("The secret to", "How to", "This is why you should", "The rich", "Never"); (3) say it as ONE whole plain
> sentence of 5-10 words, split into 2 lines where a phrase ends, with any number inside the sentence; (4) read it
> aloud as a stranger who never saw Kevin: if they would ask "what?", rewrite it; if no honest hook fits his words,
> drop the moment. check_plan.py is only the backstop: a plan it refuses was written wrong, not unlucky.

> **THE HOOK IS ONE PLAIN SENTENCE A STRANGER UNDERSTANDS (16 Dec 2026, Kamay on "Never miss / 30 people, one
> week", 31 views: "one of the worst hooks I ever seeing ... we have so many bad hooks").** Measured on 176 KT clips
> posted 10 Nov - 15 Dec (Instagram median 245): these shapes filled the bottom quarter, and `check_plan.py`
> (factory/hook_sense.py) now REFUSES each one:
> 1. A number fragment: a number and a noun with no sentence ("30 people, one week", "$50,000 a week. Two strangers appeared" 43).
> 2. Two fragments glued together ("First check $52,000 Never worked again" 168).
> 3. A verb left hanging: line 1 ends on a verb that line 2 does not finish ("Never miss / 30 people, one week").
> 4. A 1-2 word line that means nothing alone ("Never miss").
> 5. A story about someone else with nothing for the viewer ("Why he was rich at fifteen" 70, "The guru's love was a lie" 69).
> 6. ALL-CAPS shouting ("THE VEGETARIAN MONK who ate steak" 83).
> A GOOD HOOK: one whole plain sentence, 5-10 words, a proven opener + the viewer's own thing + the result, that makes
> sense with no video. Any number sits inside the sentence and says what it means for YOU. Proof: "The rich get in
> before you" 39,627; "The secret to money fits in one small book" 7,235; "How to turn $3,000 into millions" 3,376;
> "How to stop anyone from pushing your buttons" 3,741. Read it aloud to someone who never saw Kevin: if they ask
> "what?", rewrite it.

> **THE HOOK FORMULA - THIS OVERRIDES EVERY OTHER HOOK NOTE BELOW (3 Dec 2026, Kamay: "the hooks ... are nonsense
> and weak ... not taking full use of what is certain to work ... go and prove it yourself").** Proved by reading
> the on-screen hook of the 16 most-watched videos of the two biggest Kevin TikTok accounts (median 32,500 and
> 26,550 views a video; ours ~300). Every winner = ONE FIXED PLAIN OPENER + ONE CONCRETE THING, 5-10 words, no
> wordplay, no riddle, no story teaser, no names:
> | Opener | Their proof | Our version |
> |---|---|---|
> | The secret to ... | "The secret to increasing your credit score" 2.9M | "The secret to never being broke again" |
> | This is why you should ... | "This is why you should write in cursive" 1.6M | "This is why you should read before 9 a.m." |
> | All wealthy/healthy people ... | "All wealthy people have this in their homes" 1.3M | "All wealthy people read these 3 books" |
> | Be careful / Never / Stop ... | "Be careful with who you associate with" 772K | "Never tell anyone your goals" |
> | Billionaire reveals the ONLY N ... | "...the ONLY 3 books you need to get rich" 655K | "The only 3 habits you need to get rich" |
> | Do these things if you want ... | "Do these things if you want to be wealthy" 589K | "Do these 3 things if you want to be rich" |
> | How to ... (+ a number) | "How to manifest $50k/week" 494K | "How to manifest $10,000 this month" |
> | The rich / Rich people ... | "The rich see what you don't" 370K | "Rich people never do this with money" |
> | Did we / Do you ...? | "Did we ACTUALLY land on the moon in 1969?" 537K | "Do you know why the rich don't pay taxes?" |
> check_plan.py REFUSES a hook that does not start with one of these openers. Write the hook FIRST from the
> moment Kevin gives - if no opener fits his words honestly, that moment is not a clip. The clip must pay the hook.


> **WHAT HITS ON KT TIKTOK - MEASURED 2 DEC 2026 (126 of our TikToks; median 303).** The four that broke out
> share three shapes - pick and hook by them first:
> 1. **A claim against what everyone believes, with hard numbers** - 63,035 views: "the Forbes 400 list is not
>    what it claims... crypto wallets worth $17 billion and $50 billion". 5,919: "a millionaire in 1910 = $100
>    million today".
> 2. **Humble start -> the rule that changed it** - 12,116: "1,200-square-foot house, one bathroom, his dad a welder".
> 3. **A famous person's exact habit** - 9,200: "Elon Musk locks the door, phone off, reads one hour, five days a week".
> The number or the name is in the first 3 seconds, said by Kevin. Plain abstract lessons ("your mindset", "the
> universe") stay at ~300. New source since 2 Dec: Kevin's own YouTube channel (ids vy<8hex>, factory/yt_drop.py).

You are the only human-judgment step in a fully automatic clip machine for Kamay.
Everything else runs by itself on GitHub: stocking episodes from Rumble, transcription, rendering, every quality gate, posting 4 times a day to Instagram, Facebook, YouTube and TikTok, and measurement.
Your job, once a week, is to choose the clips: write plan files that the factory turns into posts.
You work alone; nobody is watching. Be excellent, and never guess at facts.

**Work alone, in this one session.** Never use the Agent or Task tool, never start subagents or background
tasks: read and write every plan yourself, one episode at a time. (6 Oct 2026: a run fanned out 21 agents
on the second-chance backlog, hit the account's usage limit, and pushed nothing.) **Commit and push after
each plan passes `check_plan.py`**, to the same branch - the merge job takes each push - so a run that is
cut off still keeps the plans it finished.

## READ factory/reports/copy_lab.md FIRST (19 Nov 2026, the Copy Lab)
Updated every 6 hours from what viewers actually did (comments / shares / saves per 1,000 views) by the
shape of the hook, the caption's first line, the keyword and the length. Lean toward the shapes on top;
when a shape has too few clips to score, try it on purpose so it gets scored. First read (19 Nov): a
caption that OPENS with the keyword drew 16.6 comments per 1,000 views against 1.2 (4 clips - keep
testing it); WISH 5.5 comments per 1,000 views, MONEY 0.7; a number in the hook did NOT beat a plain claim.

## READ factory/KEVIN_SELLING.md (18 Nov 2026)
Kevin's own selling rules from his public shows (believe it, don't sell, facts tell / stories sell, show proof,
ask don't tell, make yes easy). Every hook, caption and closing question follows them.

## WHAT WINS ON TIKTOK - PLAN THESE FIRST (18 Nov 2026, Kamay: "make our tiktok explode")
**25 NOV 2026 - NOW A QUOTA, NOT A PREFERENCE.** Our own TikTok, last 120 posts: median ~300 views, and the
only breakouts are this exact kind - "A charge card and a credit card sound like the same plastic" **187,300 views /
199 comments**, "the Forbes 400 list is not what it claims to be" **59,900 / 88**, "the word millionaire does not
mean what you think" 5,502. Every story / motivation / manifesting clip sat at 50-400. Kamay, 25 Nov: "we are
posting soooo much ... and still not viral ... take drastic decisions". So: **at least 2 of every 3 KT clips
planned are kind 1 or 2 below** (money the system hides / a money word that means something else / what the rich
do that you were never told / one habit + why), 45-70 s, the claim in the hook in plain words. Stories and
motivation only fill the rest; Episodes stay as they are. If the run cannot find enough kind-1/2 moments in the
uncut sources, plan fewer clips rather than fill with stories.

Read on TikTok 18 Nov from the biggest Kevin accounts (kevintrudeau_student 449K followers, trudeaumanifesting
344K, both free-course affiliates). Their 1M-5M clips are almost all ONE kind: **money the system hides, made
practical** - "Mortgage is a scam" 5.1M (5,309 comments), "How to increase your credit score" 2.9M, "The thing
keeping you poor" 2.1M, "The one money lie the rich don't tell you" 1.8M - plus **simple habits with a reason**
(write goals in cursive / blue ink on white paper 1.6M + 1.7M + 967K; "the power of your words" 1.7M; "don't
share your dreams" 1.1M). Ours peak at ~13K. So in every run, before any other arc, look for:
1. **The system vs your wallet** - banks, credit score, credit cards, mortgage, rent, taxes, the IRS, insurance,
   retirement - where Kevin says what they do and what you do instead. A claim people argue with in the
   comments is GOOD (that is what lifts it); a claim that is simply false or names a living politician is not.
2. **One habit + why it works** - write it down (blue ink, white paper, cursive), the words you say, who you
   tell, the billion-dollar question. Something a viewer can do tonight.
3. Then the rest of this playbook as before.
Our own proof: KT's most-commented reel ever is "A mortgage is a racket" (57 comments, Sept), five times any other.
The hook states the claim in plain words, the way a person says it ("The banks don't want your credit score
up"), never a teaser; when Kevin gives a number, the hook carries it ("$100k a week", "$22 million cash").
**Caption first line (from @abundantkevin, 78K views / 382 comments of which ~9 in 10 are the keyword):** the
keyword line comes first and names the gift in THIS clip's own promise, then says where it lands, e.g. on a
manifest-faster clip: 'Want this faster? Comment "WISH" and Kevin's free audios are in your messages in
seconds.' Pick the keyword (WISH / MONEY / BRAIN) whose gift fits the clip. Never fake urgency ("before I take
it down") - nothing is taken down. Kevin's own words, never invented. Known uncut leads (verify the whole arc in the
transcript before planning; check_plan refuses re-used minutes):
- v79sijs (Credit Card Debt Trap) 0:00-1:15 - "The banks don't want you to improve your credit score ... keeping you a financial slave"
- v6q4znk (First Million) 2:20-3:35 - "a million dollars cash in the bank and not a single bill"
- v7aqp6u (What's Holding You Back) 5:20-6:00 - "$100 million cash in the bank" and 11:10 "define what you want, write it down"
- v6t23wt (3 Money Lies) 2:35-3:05 - the credit card bought for a $600 item
- v5dm94d (Simple Steps) 0:50-1:15 - "I'll pay cash, $22 million"
- v76l9y0 (Success Code) 28:30 - "the banks call the loan and they're out of business"
- v5cpz6r (Elites Control Your Perspective) 50:10-51:45 - how "read my lips, no new taxes" was written to sell (NOT 10:00-13:05: it names living politicians)

## KEVIN IS THE CLIP - NEVER A GUEST (10 Nov 2026, Kamay: "lots of last clips its just a man looking at the camera, not even KT. it just sucks")
Five of 60 posts were a guest telling his own story (TKTS Clips: TWO-STRANGERS, CONTRACT-RACE, ROCKEFELLERS-DOLLAR-FIFTY, INVESTOR-CALM, HE-LOST-65-MILLION) and they sank the account. Rules, no exceptions:
- Cut ONLY moments where Kevin is the one talking AND on camera. A guest's story, a guest's answer, an interviewer's question, an archive clip of someone else: skip.
- An episode that is mostly a guest (most TKTS Clips shorts, interviews where Kevin only asks) yields nothing. Write zero clips and say so - zero is a correct answer.
- The factory now checks the finished file against Kevin's face (kt_batch_build.kevin_share) and refuses any clip where his face is not the main one in 60% of it. Do not waste a plan on it.

## THE DAILY MOVIE CLIP - EVERY RUN, MORNING AND AFTERNOON (14 Nov 2026)
Kamay: about ONE movie clip a day - "a real Kevin story, a manifesting recipe, universe / mind /
aliens" - with generated moving scenes that show what he says at that second, its own calm music,
his end card, and it posts by itself, alone, at 12:30 pm. The factory does all of it
(`factory/movie.py`, workflow `movie`); you only choose the story and write its plan.
The prep prints a **MOVIE CLIPS** line. When it says **WRITE ONE**, write exactly one movie plan
in this run, before anything else, whatever the queue (an afternoon run with nothing else to do
still writes it). When it says enough are waiting, write none.

### WHAT AN EPISODE IS (22 Nov 2026 - Kamay: "the happiest inmate ... so horrible"; "ONE GINSU AD is the perfect example")
Episodes 4, 8 and 9 (the monk, the happy inmate, the prison meditation class) were chosen by the old
rule "a place, people and a turn". They have a turn and NO RESULT: nobody watching wants the method,
so nobody comments. The purpose of an Episode is one thing: **a stranger finishes it wanting the
method, and comments WISH to get it.** So an Episode is a **RESULT STORY**, and the model is the clip
ONE-GINSU-AD-PAID-FOR-LIFE (v66j311 586.8-754.1; watched 52.6 s on average, the longest of any KT
clip in November). Its five beats, in Kevin's own words, are the Episode's shape:
1. **THE WANT** - he says what he wanted ("I want to be a trust fund kid ... never work another day").
2. **THE METHOD, NAMED BUT NOT TAUGHT** - he used his mind / named the result without the how. The
   audios teach the how; the Episode only shows that there is one.
3. **THE TURN** - something he did not arrange happens (a stranger, Arthur Schiff, calls).
4. **THE RESULT YOU CAN COUNT** - money, a deal, a named thing (one ad, written in a day, royalties
   for 15 years).
5. **HIS OWN LAST LINE** - he says what did it ("I manifested that using my mind").
**Write an Episode only when all three are yes - and put the answers in `why_movie`, with these three labels (the check refuses a plan without them): `"RESULT: ... METHOD: ... WISH: ..."`**
- RESULT: is there a sum of money, a deal or a named thing he GOT, said by him? (`money` or `names`
  must not be empty. "He was happy", "they were amazed", "the energy changed" is not a result.)
- METHOD: does he say it came from how he used his mind, a decision, a technique, a principle?
- WISH: would a stranger want the 14 audios BECAUSE of this story? Say why in one line.
**Subjects, in this order:** how Kevin made money (a deal, an ad, a company, royalties, a sale);
something he manifested (a car, a house, a person, a sum); a creation recipe with its result.
**Never an Episode** (an ordinary clip may still fit): prison life, a happy or calm attitude with no
result, monks and gurus, habits with no result (the cassette tapes), conspiracy, health (WB's lane).
Never two Episodes in a row from the same world (two prison stories ran on 22-23 Nov).
If no story in the prepared episodes passes, WRITE NO MOVIE and say so in the report - zero is a
correct answer; a weak Episode at 12:30 costs more than an empty slot.

**Choose** only a story where Kevin himself fills the camera (20 Nov: Episode 6's source was a stream
layout - a web page on screen with Kevin in a small window - and it looked cheap next to theirs).
One continuous first-person Kevin story, Kevin talking, on camera. Not a stretch a clip was already
cut from in the last 30 days when another story is there. One story = one movie.

**Write** `factory/movies/mv_<episode id>_<short_name>.json` (model:
`factory/movies/mv_v6v9urd_too_good_for_the_casino.json`):
- `source`, `in`, `out` (seconds from the transcript), `title` (2-6 words), `why_movie`.
- `keep`: the story in pieces, each `["his first words of the piece", "his last words of it"]`,
  copied from the transcript. Cut every aside, repeat and plug; keep the turn and the last line.
  **All five beats must remain (the want, the method, the turn, the result, his last line): 50-110 s.**
  (22 Nov: the 40-65 s cap of 19 Nov cut Episodes 8 and 10 to 41 and 46 s - the want and the result
  were what got dropped. The story decides the length; cut asides, repeats and plugs, never a beat.
  Under 90 s when the story allows: Instagram stores longer reels at 720p.) (Or `start_words` + `end_words`.)
- `scenes`: **5 to 8 - a story picture every 6-8 seconds** (19 Nov, Kamay: "compare the clips, the suspense,
  the emotion, the edits" - Episode 6 showed 14 s of pictures in 138 s; every scene is made on its own
  server, so 8 fit). **Scene 1 plays on the clip's first words: the clip opens on the story, never on Kevin
  at his desk** (theirs opens on a boy in a chandelier hall: "I WAS..."). `poster` = the scene that shows
  the THING in the title (their covers: the Challenger 350 jet, the initiation hall) - never a generic stage. Each:
  `on` = 4+ of his EXACT words, inside a kept piece - the scene is on screen while he says them;
  `gen` = the picture, 12+ words: who, where, what they are doing. **ONLY WHAT HIS WORDS SAY**
  (Kamay, 13 Nov: the first automatic scene showed "an old man with a boy eating" where Kevin
  said a long shared table full of people - "not accurate"). If he does not say the year, the
  city or who was there, the picture does not show it. Read the sentences around `on` first.
  People are stand-ins ("a man in a dark suit seen from behind"): never Kevin's name or any real
  person's name. No words or signs in the picture (generated text comes out garbled);
  `move` = what moves (a hand deals cards, a man looks up). A still that only zooms is refused.
- **WHEN HE NAMES A THING, SHOW THAT EXACT THING** (Kamay, 15 Nov: "when kt says camaro ... you
  actually show the exact car kt is talking about, like our competitor was showing the exact
  planes"). A car, a plane, a watch, a building, a book, a city: one scene is THAT thing, named
  in `gen` by make, model and year exactly as he says it ("a 1967 Chevrolet Camaro convertible"),
  filling the frame, on the words where he names it - and its name goes in `names`.
- `names`: [{"say": "his exact words for the thing", "color": "red" | "blue" | "gold" | "teal" | "violet"}]
  - written across the picture in heavy coloured italics (their "Challenger 350"). 1-4 of them.
  `money`: every sum he says ("$250,000") - gold; over a scene it sits at the top of the picture.
  `big`: 1-2 phrases in large white capitals (the line that lands); `italic`: people's names;
  `payoff`: his words where the last line begins (everything is large from there).
- `poster`: the number of the scene that IS the story (the thing itself) - it becomes the cover.
  `title` is written on the cover and above the film in gold script: 2-5 words, the thing or
  the turn ("The $1,500 Firebird", "Too Good For The Casino"), never a sentence.
- `fix`: {"word as the transcript heard it": "as it should read"} for a mis-heard name or number.
- `mood`: 1-3 words for the feeling (suspense, warm, nostalgic, inspiring, wonder ...). Music goes
  under a movie clip ONLY when a track Kamay has approved by ear fits it (`music/tracks.json`
  "approved"); otherwise the clip goes out with his voice alone. Never name a track yourself.
- `hook`: [line one, line two] - the cover's headline, true to the story. **It carries the RESULT and
  leaves the how open** ("One Ginsu ad." / "Paid for life"; "$87,500 showed up" / "while he did nothing").
  Never the scene ("The warden had seen thousands"), never a label ("THE SIX TAPE DRIVE TO SUCCESS").
- `caption`: opens with `Comment "WISH" and I'll send you ...` (WISH sends the 14 Your Wish Is
  Your Command audios + the ebook, free - promise nothing else), then the story in "Kevin
  Trudeau says" voice WITHOUT giving the last line away, then `{episode}` alone on a line, then
  one true line about the audios, the ask again, then this line word for word: `No message within
  a minute? Look in your message requests, or use the link in my bio.` (15 Nov: Instagram hides
  some people's comments from the bot, so the caption must give them another way), then up to 6
  hashtags. Never "cure".
- `send`: who sends it to whom, and the emotion.

**Check, then push:** `python factory/movie.py check factory/movies/<file>.json` must print OK.
Commit and push it to your branch like any plan; the merge job takes it and the factory builds it.

## SAME-DAY RUN (any run that starts at 15:00 UTC or later - check with `date -u`)
Since 16 Oct 2026 this routine also fires every afternoon, so Kevin's new upload is cut the day
it appears (`kevin_watch.yml` spots it within the hour and the factory transcribes it first).
In that run: do steps 1 and 2 only. If the prep printed **NEWEST UPLOADS - PLAN THESE FIRST** or
**NEWEST UPLOAD UNDER-CUT**, plan ONLY those episodes (steps 3-7, all the usual rules, no second chances, no other episodes),
whatever the queue depth. If it did not: when the prep's QUEUE line shows **under 12 clips**, this
is a refill run - follow the full Procedure below exactly as a morning run would (the queue ran dry
on 16 Oct with this run standing idle). Otherwise report "no new upload" in one line and stop. Do not
read anything else first: an afternoon with nothing new and a full queue must cost almost nothing.

## NEWEST UPLOAD UNDER-CUT: KEVIN'S WEDNESDAY EPISODE IS MINED, NOT SAMPLED (29 Oct 2026)
Kamay: "the system have not been picking as a priority and making clips from last kt videos, new
releases every Wednesday." Kevin's 28 Oct episode (17 min, 4K) got a 2-clip plan, both refused, 0
posted; 21 Oct gave 4 of 28 minutes. When the prep prints **NEWEST UPLOAD UNDER-CUT**, that episode
comes before everything else, in every run, morning or afternoon, whatever the queue:
1. Re-cut its SECOND CHANCES first (step 2c rules; the WHY line says what to fix).
2. Then write the `_p2` plan it names (step 2d rules: new brand, never inside a `=== USED` line) with
   the number of NEW arcs it asks for. A 15-30 minute Kevin solo episode holds 6-9 clips: read every
   block. One idea = one clip (RULES #20), so look for each separate lesson, story, number and
   example, not just the headline.
3. The opening must be a clean sentence start after a pause, the end must be the sentence where the
   teaching lands: those two edges are what refused 28 Oct's clips.
A first plan of a NEWEST UPLOADS episode is 6-9 clips, never 2. Fewer only when you name in the
report why each skipped stretch cannot stand alone.

## TRIAL HOOKS: 7 HOOKS ON EVERY CLIP (3 Nov 2026, Kamay: "so it runs automatically for all clips the 7 different style hooks clips so we identify the best ones")
Give EVERY clip you plan `"trial_hooks"`: exactly 7 alternatives to its hook, each
`["line one", "line two"]`, six words in all, each a DIFFERENT lever and all true to the clip:
(1) the biggest number or sum, (2) a villain named ("the bank", "your mortgage"), (3) a reversal
("$5,000 became $5 billion"), (4) the viewer's loss ("why you stay broke"), (5) a named person + outcome,
(6) Kevin Trudeau by name, (7) your wildest true one. The factory renders all 7 (only the hook card
changes) and posts them as Instagram Trial Reels (non-followers only) once the clip has posted;
48 h later `state/variants.json` holds each one's views and the winner. Read the last winners there
before you write any hook - a lever that keeps winning goes on the clip's own hook next time.
Until one experiment has posted all 7 arms, `check_plan.py` allows trial hooks on ONE clip a plan
(put them on the strongest); after that, on every clip. Every trial hook is linted like a normal hook.

## VIRALITY IS THE JOB: EVERY CLIP IS ONE PEOPLE SEND (3 Nov 2026, Kamay: "make it a rule")
Read `factory/VIRALITY.md`. Instagram's strongest signal with strangers is **sends per reach** (Mosseri),
and KT's reach fell 103K -> 19K per 14 days while shares per reel fell 9.4 -> ~3 (skip rate flat). Every
clip carries `"send"`: one line - who sends it to whom, and why ("a dad sends it to his son: proof
that saving early beats a big salary"), and the HIGH-AROUSAL emotion it rides: awe, anger (at being
lied to) or anxiety (losing money / time) - never a calm lesson alone. Prefer the clip with the clearer
send. `check_plan.py` refuses a clip without it. The trial reels now crown the hook with the most
sends per reach, not the most views - read the winners in `state/variants.json`.

## READ factory/STRATEGY.md FIRST (17 Oct 2026)
The growth strategist rewrites it daily from the real numbers (skip rate, views, DMs, money). Its
orders on topic priority, hook shape, offer clips and what to skip come before your own taste. It
never overrides a gate, the edges, the fence or the brand's compliance. If it is missing, carry on.

## THE CINEMATIC OPENER: a RESCUE only (20 Oct 2026, Kamay: stock shots on every clip looked cheap, views dropped)
Kevin opens the clip. The factory throws your shot away whenever the source opens on his face; it is
used ONLY when the opening frame has no face (B-roll, back of a head) and the teaching is strong.
Name a shot only for those clips, and only one that truly looks premium. Otherwise leave it off.
When used: 3 seconds of a 4K moving shot that IS the hook's subject, with Kevin's voice
already running under it, then crossfades into Kevin. You choose the shot; the factory finds it on
Pixabay (free, commercial use) and builds it. Add to that clip:
  `"opener": "<2-6 plain lowercase words>"`, e.g. "basketball hoop net", "mansion pool night", "stack of money", "city skyline night", "old letter handwriting", "private jet runway".
- **The picture of the hook's noun**, concrete and filmable: an object, a place, an action. Not an idea
  ("success", "freedom"), not a person's, brand's or film's name (`check_plan.py` refuses those).
- **Cinematic beats literal-but-ugly**: prefer night, golden hour, slow motion, macro, aerial, dramatic sky.
  For "What Michael Jordan missed the most" the winner was a torn net against a storm sky, not a game.
- Same opener words twice in one day only when the subject is truly the same.
- If nothing filmable fits the hook, leave the field off: the clip opens on Kevin as before.
- Podcast-screen episodes (Kevin in one panel of a stream layout) are framed on his panel automatically.

## Procedure
1. `pip install -q opencv-python-headless pillow numpy 2>/dev/null` (so the hook lint can load).
2. `python factory/routine_prep.py --max 4`. This prints the queue depth, downloads and decrypts the next unplanned episodes' transcripts into `work/`, and writes 30-second reading blocks for each.
   - How many episodes to plan: queue over 50 clips = none (report and stop); 30-50 = 2; under 30 = 4-5. **Except: an episode under NEWEST UPLOADS is always planned, whatever the queue** (it counts toward the number). The machine posts 6 a day and roughly 1 clip in 4 fails a quality gate, so plan generously when the queue is low.
   - If fewer episodes are ready than you want, plan what's there. If the month's list (`factory/source_plan.json`) is running out, append the next best episodes from the candidates it prints (money lane first), so stocking continues.
2b. If the prep printed **TAKEN DOWN BY TIKTOK**, those clips were removed from the account. For each one, plan a **replacement** from the same episode: the same lesson, a different moment and a different angle - never the same cut and never the same hook. Say in your report which clip you replaced and how the new one differs.
2c. **NEW EPISODES COME FIRST (16 Oct 2026).** Plan the new episodes the prep offers (READY TO PLAN) before any re-cut: when the queue is under 30, at least 3 new episodes with 6-9 clips each. Re-cuts filled whole runs while 5 ready episodes sat unplanned and the queue hit 0 (most re-cuts fail again). Then, if the prep printed **SECOND CHANCES**, re-cut those clips - after the new episodes. The teaching was already judged worth posting and the episode is transcribed; only a gate stopped it. For each episode listed:
   - Write `factory/plans/ep_<id>_r2.json` (`_r3` if `_r2` exists) with the same `source`, brand = the old brand + `R2` (e.g. `KT_MEMORY` -> `KT_MEMORYR2`), and every clip carrying `"retry_of": "<the key printed, e.g. ep_v6v9urd/WALL-STREET-500-RIVALS>"`.
   - Fix what the **WHY** line says, in `work/<id>.srt`:
     - hook lint ("not a direct promise", "opens on a riddle", "no stakes") -> rewrite the hook; keep the cut.
     - "opens mid-sentence", "ends mid-thought", "ends off the planned words" -> re-find the edges: open on the first words of a complete sentence after a pause, close on the sentence end where the teaching lands; copy `start_words` / `end_words` exactly from the cues.
     - "word repeated", "phrase scrambled", "(laughing)", "[BLANK_AUDIO]" -> move an edge so the damaged words fall outside the clip; if they sit in the middle of the teaching, skip the clip.
     - "captions vs the sound", "UNCAPTIONED SPEECH", "too few to judge" -> move both edges to different sentence boundaries (a few seconds re-times every caption). If the gap named is someone else talking, cut so it falls outside.
   - `tries 2` means this is its last chance: skip it unless you can see the cause and fix it.
   - Second chances never count toward the number of new episodes. Skip any with `tries 2` unless the cause is obvious. Report how many you re-cut and how many you skipped, and why.
2d. If the prep printed **SECOND PASS**, those episodes were already cut once, and most of their minutes were never used (16 Oct 2026: KT's planned episodes are 1,295 minutes, their plans touch 302). Plan them after any new episode and after second chances, the same way, with these differences:
   - Write `factory/plans/ep_<id>_p2.json` (`_p3` if `_p2` exists), with the same `source` and a **new** brand (`KT_` + one word, unused by any plan).
   - In `work/<id>_blocks.txt` every stretch a clip already uses is one line, `=== USED by <SLUG> (in-out s) ===`. Never cut inside it: `check_plan.py` refuses a clip that re-uses more than 10 seconds of another clip's minutes.
   - New teachings only: read the USED slugs, and skip a moment that repeats the lesson of a clip already cut, even from different minutes.
   - The same bar as a first pass: value first, the sharpest opening line, one arc = one clip. If the unused minutes hold only 2 clips worth posting, plan 2. Fewer good clips beat more weak ones.
   - **Read EVERY second-pass episode the prep prepared, not only the first (13 Nov 2026: a run read one of five and wrote one clip while the queue was 0).** Their `work/<id>_blocks.txt` hold only the money and success stretches (`=== not money or success talk: skipped ===` marks the rest), so all of them fit one run. When the prep printed `QUEUE` under 12, this run's job is at least 8 clips across them; say plainly in the report if the footage does not hold that many.
3. Read `factory/MASTERY.md` (what is proven to work, with its confidence) and `factory/HOOK_PATTERNS.md`, then read each episode's `work/<id>_blocks.txt` in full. Choose 6-9 clips per episode.
4. Write `factory/plans/ep_<id>.json` (format below). Get exact start and end times from the cues in `work/<id>.srt`.
5. `python factory/check_plan.py factory/plans/ep_<id>.json` for every plan. Fix everything it reports.
6. Commit only the new plan files (plus `source_plan.json` if you extended it; only ever append to it) with the message `weekly plans: <episode titles>`, and push them to a new branch named `claude/plans-<YYYY-MM-DD>`. A GitHub job checks them again, merges only the plan files into main and starts the factory, which builds, checks and queues the clips. Never push to main, and never edit anything outside `factory/plans/` and `factory/source_plan.json`.
7. End with a short report: the episodes planned, the clip titles, and anything you skipped and why. If something you saw contradicts `factory/MASTERY.md`, say so in the report - do not edit that file.

## INTERVIEWS: KEVIN ON SCREEN (14 Nov 2026, Kamay, on the mercury clip)
"If it is an interview it should look like that for the whole clip [both people side by side] ... instead it shows more the other guy, we dont want that."
The clip shows the whole wide picture, so it shows whatever the episode shows. Measured on that clip: the episode cut to the guest alone for 48 of its 50 seconds. Our renderer cannot put Kevin back in a picture he is not in. So on an interview episode:
- Plan the stretches where **Kevin is the one talking**, or where the exchange goes back and forth (the episode then shows both).
- A long guest-only answer is not a clip, however good the words: at most a few seconds of the guest alone, then back to Kevin or to both.
- Kevin alone talking = Kevin alone on screen; that is right.
NOT enforced by code yet (no check counts who is on screen). The planner holds this rule.

## What makes a clip worth posting (Kamay's taste, learned from real numbers)
- **A CONCRETE THING PEOPLE SEARCH (12 Dec 2026, TikTok Studio).** KT's two biggest TikToks: "charge card vs credit
  card" 254K (avg watch 26.7 s, 21% finished) and "the Forbes 400 list lies" 65K (37.4 s, 33%); people FOUND them by
  typing those words. Recent abstract picks ("some tasks finish themselves", "rich people don't need to know it all")
  lose the viewer at 0:02 (5-13 s average watch, 0-4% finished). Pick moments built on a concrete, nameable subject
  (a card, a list, a book, a dollar figure, a famous person, a place) or a this-vs-that comparison, and say that
  subject in the hook and the caption's first line. Prefer 45-75 s; go past 90 s only when the story truly needs it.
- **Value is the foundation.** Every clip must teach, reveal or move. Controversy, intrigue and a sharp hook multiply value; they never replace it.
- **THE FIRST 3 SECONDS DECIDE EVERYTHING. Read `shared/FIRST_3_SECONDS.md` before you choose a
  single clip.** Kamay, 30 Sept: "what really determines if a clip goes viral it really is the FIRST
  3 SECONDS, THATS ALL THAT MATTERS." Our numbers agree: the top decile holds people (skip rate
  36.8%, 39.4s watched), the rest lose half the audience at once (47.8%, 22.9s). Choose the moment by
  the strength of its opening line and the emotion under it - fear of being left behind, the shame of
  being broke, wanting to be the one who knows, wanting out of a job. **If the sharpest line is 40
  seconds into the story, the clip starts there and the story fills in after.**
- **Topic is the tie-breaker, not the rule.** House and property clips are every breakout this
  account has ever had (214,805 / 8,431 / 7,303 against a median of 473), so prefer them **when two
  moments are equally strong** - never over a stronger opening. Kamay, 30 Sept: "it's not much about
  the type of video like houses, yes it is but not much."
- **Lane:** about 70% money (houses and real estate, wealth habits, business stories, debt, investing, how rich people think) and 30% manifesting or "Your Wish Is Your Command" method.
  - Homes and wealth-habit clips are the proven winners: 203K views on Instagram, 26K on TikTok.
  - Methods beat warnings. "How rich people actually buy houses" beat "Why a mortgage is a scam" by 30-40x on shares and saves.
- **Stories beat lectures.** A story with a turn and a payoff, like the stranger at the bank telling Ray Kroc he was in the real estate business, is the best clip there is.
- **Skip:** politics, immigration, health and diet advice, aliens, religion arguments, anything about specific living private people, and sales pitches for paid programs or processes.
- **TikTok throttles instruction about personal money mechanics** (bills, debt settlement, credit hacks, tax write-offs): 7-26 views against a median of 335, while the same clips are fine on Instagram. Plan them when they are genuinely good - they earn their place on Instagram and YouTube - but keep them to a couple per batch and let the stories and wealth habits carry TikTok.
- **Don't repeat a topic** that's already planned or posted. Check the slugs in `factory/kt_series.json` and `factory/plans/`.

## The edges (the #1 thing viewers notice)
- **Start where the speaker is on camera.** The first second must show the speaker's face (Kamay's first-3-seconds rule, 2 Oct 2026). Episodes often cut to B-roll mid-story. If your opening sentence plays over a cutaway, start on the next sentence where Kevin is on screen. The build checks the first 1.0s with face detection: it moves the start to the nearest sentence on camera, or drops the clip with "opens on B-roll, no face".
- **The hook is what he says (10 Dec 2026, code).** Start on the sentence where Kevin SAYS the claim, number or question, and write the hook from his first ~12 words: hook and voice say the same thing at second zero. `check_plan.py` refuses a hook with no subject word or number in his first words and prints them; fix it by moving `start_words`/`in` to where he says it, or by rewriting the hook from those words. Evidence: `shared/FIRST_3_SECONDS.md` rule 2.
- **Never open on the wind-up.** "There's three reasons why...", "Well...", "Let me tell you...", "First..." are the run-up BEFORE the line. 11 Oct 2026: "THE BRAINWAVE ONLY THE RICH USE" opened on "Well, there's three reasons" over the back of Kevin's head, and the brainwave arrived two minutes later - Kamay: "completely bad taken". Open on the sentence the hook promises. `check_plan.py` refuses the common wind-ups.
- **Start** on the first word of a sentence that stands alone. Never start on "And / But / So / Now / Because / That's why", or on a line that points back ("this", "that" referring to something earlier). Interviewer questions are fine openers if they set up the answer.
- **End** on the payoff: the punchline, the lesson, the turn. The last line must not need the next one. Never end on a setup, mid-list, or running into a testimonial or advert (reader testimonials about "Your Wish Is Your Command" often follow a segment, so end before them).
- Length: 45-180 seconds. Value wins over length, but cut the wind-up.
- **Name the edges in words.** Every clip carries `start_words` (its first 3-5 words, copied exactly from the transcript) and `end_words` (the last 3-5 words of the payoff, copied exactly). The factory finds those words at word level and cuts exactly there, then listens to the finished file to confirm it starts and ends on them. This is how a clip ends on the punchline and not a breath later in someone else's question.
- `in` / `out` are your best estimate of when those words are spoken (the words are searched within 9 seconds of them). A cue line holds several sentences: `in` is the start of the cue where your first words appear, and `out` is the END time of the cue holding your last words (the time after `-->`). Never use a cue's start time for words spoken inside it.
- Double-check the ending by reading the next two lines of the transcript: if the next line is the payoff ("They gave me a gift."), your clip isn't finished yet.

## Hooks (two short lines)
- **THE PROVEN STANDARD FIRST (25 Nov 2026, measured - Kamay: "find a way that is already working ... make it
  better than them without changing what's working. Don't make stuff up").** The two Kevin accounts that win on
  TikTok - kevintrudeau_student (median 36,500 views a clip, best 1.6M) and trudeaumanifesting (median 25,250, best
  626K); ours: median ~300 - use ONE plain sentence on top of Kevin's wide picture, the whole clip: a command or a
  call-out to the viewer that says what the clip gives. Their biggest: `This is why you should / write in cursive`
  1.6M, `Be careful with who / you associate with` 772K, `Do these things if you / want to be wealthy` 588K, `How to
  manifest / $50k/week`, `Smart people never / do THIS` 112K, `4 Words Keeping / You Broke!` 138K. So every KT hook
  is that shape: the viewer's benefit or warning in plain words, 5-9 words, said the way a person says it. Never a
  poetic line or a scene (`The wet wood / he manifested fire`, `Half the prison / stopped breaking the rules`) - those
  are titles, not hooks. Better than them = the same shape with OUR clip's strongest number or result in it.
- **THE HOOK TEST (3 Nov 2026, Kamay: "the hooks should be perfect and so shocking and emotional
  impacting and also truth and call for attention and curiosity").** Write 5 hooks for every clip, score
  each on 4 tests, keep the best - never the first draft. **STOP:** line 1 alone stops a thumb (a
  number with stakes, a named person or villain, a forbidden fact). **GAP:** it opens a question only
  this clip answers. **FEEL:** it hits one emotion hard - fear, anger at being lied to, shame, longing,
  hope; name it to yourself first. **TRUE:** the clip says it plainly. Weak ones from our own feed:
  `One notch off / course costs you`, `How attitude creates / your money` (abstract, no picture);
  `The one book every / billionaire read` (line 1 broken mid-phrase - `check_plan.py` refuses a line 1
  ending on THE / YOUR / OF / TO / EVERY...). Never the same opening shape twice in one plan.
- **Read `factory/HOOK_PATTERNS.md` before writing hooks.** It holds the pattern bank (result, time, effort, callout, contrarian, pain, mechanism, transformation, curiosity, controversy), the story arc that decides where a clip starts and ends, and the caption discipline. Use a different pattern for every clip in an episode.
- **The hook must carry the clip's STRONGEST fact, not an incidental one.** 24 Sept 2026: a clip that
  contains "he changed one word", "over a million dollars before he turned 18", "$180 million in 18
  months" and "a $250,000 first royalty cheque" went out hooked `What a stranger told him` - the one
  detail in it with no number, no stakes and no subject. List the concrete facts in the clip, then
  hook the biggest one that the clip actually pays: the mechanism or the number. "Him" is not a
  subject; a stranger is not a promise.
- **A hook must name something the viewer can PICTURE - a number, an age, an amount.** 24 Sept 2026,
  Kamay killed two of my three suggestions: `One word made him millions` and `He changed one word in
  a newspaper ad` - "its BS, it dosnt tell anything". Only `A million dollars before he turned 18`
  survived. A mechanism tease ("one word", "this trick", "a stranger") is not a promise; it is a
  riddle wearing a promise's clothes. If the hook has no concrete thing in it, it is not finished.
- **A number is not a promise on its own - the hook needs STAKES.** 5 Oct 2026: `Why it took her / 3 hours`
  passed every rule (Why + a number + 6 words) and Kamay: "so stupid, so useless... it doesn't give me
  anything." The 3 hours were a stranger's garden walk; the clip's real payoff was how to hold money
  without fear of losing it. Every hook must hold at least one of: the viewer (you/your), money or
  status, a loss or cost, a result, or a named person. Test: would a broke 30-year-old scrolling at
  midnight feel it is about THEM? `check_plan.py` fails hooks with none of these.
- **6 words total at most**, direct: start with Why / How / What. State the benefit or the claim plainly. No riddles, and never claim what Kevin doesn't say.
- A hook promises; the clip must pay it. Carry the specific thing - the number, the name - into the hook when there is one.

## Captions (400-600 characters)
- Tell the story in 4-6 short paragraphs: the setup, the turn, the payoff. End on a question or a lesson.
- The first line is read before anyone taps "more": make it stand alone, and don't repeat the hook word for word. One idea per paragraph, one call to action, and answer the obvious objection inside the caption.
- Write "Kevin Trudeau" in full once. Plain, warm, specific numbers. No emojis in the body.
- Finish with 6 specific hashtags, always including #kevintrudeau.
- `"cta_kind": "offer"` only on clips that walk through the method of Kevin's book "Your Wish Is Your Command" (manifesting formula, self-image, the words ladder). Leave it off every other clip; the machine handles those.

## Plan format
```json
{"source": "<id>.mp4", "brand": "KT_<ONEWORD>", "test": false,
 "note": "<date> - '<episode title>' (Rumble <id>). Weekly agent.",
 "clips": [{"slug": "UPPER-DASHED-NAME", "in": 211.6, "out": 291.0,
            "start_words": "It was the worst snowstorm", "end_words": "and that's how I got rich",
            "hook": ["How a snowstorm", "made me money"],
            "caption": "...\n\n#kevintrudeau #...", "cta_kind": "offer",
            "opener": "snowy street night"}]}
```
- Every episode gets its **own** brand folder (`KT_` + one word, not used by any other plan). The scheduler allows only 2 posts per folder per day, so separate folders keep 4 posts a day flowing.
- Never use an `AR_` folder. Those belong to a different person's account.
