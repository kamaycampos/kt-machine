# THE FIRST 3 SECONDS

Kamay, 30 Sept 2026:

> "what really determines if a clip goes viral it really is the FIRST 3 SECONDS, THATS ALL THAT
> MATTERS... if the first 3 seconds has the most impactful hook affecting the viewer in the most of
> their senses possible in all ways possible, they will stay, they will get hypnotized."

He is right, and our own numbers say it in a colder way: the clips in the top decile hold people
(skip rate **36.8%**, watch **39.4s**); the rest lose half the audience immediately (**47.8%**,
**22.9s**). Same account, same man, same lighting. **The difference is the opening.**

This file governs the opening. Everything else in the pipeline serves it.

## The law
Three seconds decide the clip. They must hit **more than one sense at once**: something to read,
something to hear, something that moves. A clip that opens with a static line of white text on a
frame of a man talking is asking the viewer to volunteer attention. Nobody volunteers.

## Rule 2 - THE HOOK IS WHAT HE SAYS (10 Dec 2026, enforced in code)
Kamay, 10 Dec: the reels that get views start at the exact moment Kevin says the hook line, and the
text on screen IS that line, clear, hitting the viewer at second zero.

**The rule:** the clip starts on the sentence where Kevin says the claim, number or question, and the
on-screen hook names what he says in those first ~3 s (~12 words). Hook and voice say the same thing
at the same moment. If his sharpest line is at 0:40, start at 0:40.

**Evidence** (87 posted KT clips whose real first words are on the Mac; views vs. their month's median):
- 63% of our clips showed a hook whose subject Kevin never says in his first ~12 words.
- Top third by views: 45% had the hook in his words. Bottom third: 28%.
- Hook spoken: 1.01x median / 1.93x mean views. Not spoken: 0.88x / 1.38x.
- The two biggest (13K each) open on it: "What would you recommend" [with $5,000] under "$5,000 became
  $5 billion"; "The people, the institutions are putting..." under "The rich get in before you".
- Honest limits: skip rate did NOT differ (52.7% vs 51.6%), and "story opener vs. cold claim" did not
  separate winners from losers ("I went to the casino" = 3.2K). The same cut and hook (TWO-EARS-ONE-MOUTH)
  got 719 and 62 views on two posts: distribution noise is ~10x, so this is a [Likely], not a law.

**Code:** `check_plan.py` refuses a KT clip whose hook shares no subject word or number with his first
~12 words (`factory/hook_spoken.py`, run on `work/<id>.srt` during planning) and prints his words so the
planner moves the start or rewrites the hook in one pass. Before/after, 3 real clips:
| Clip | Before | After |
|---|---|---|
| COUNTING-CARDS (3.2K) | "I went to the casino..." / *He counted every card, won $250,000* | same start / *How he beat the casino for $250,000* |
| MICHAEL-JORDAN (68) | "everyone was born to win..." / *Michael Jordan missed the most shots* | starts on "You were born to win, but you were conditioned and programmed to..." / *Why you were programmed to lose* |
| TOXIC-WORK (53) | "I'm in a toxic work environment..." / *Why you're weak in that office* | same start / *Why you're weak in a toxic job* |

## What the first 3 seconds must carry
1. **A sentence that cannot be scrolled past.** The most arresting line in the whole clip belongs at
   second zero - not the start of the story, the sharpest moment of it. If the best line is at 0:40,
   the clip starts at 0:40 and the story fills in after.
2. **A hook card that belongs to THIS clip.** Colour taken from the clip's own first frame - its
   accent from the strongest colour in the picture, never a house colour dropped on top. Kamay's
   reference: "the captions are congruent and in alignment colour and cinematics... every clip has
   different edits because it's in accordance with the nature of the visual clip."
3. **Movement.** A slow push-in across the three seconds, or the words arriving one beat after
   another. Stillness reads as a still image and a still image gets scrolled.
4. **Sound.** A short sting under the hook - a low hit or a rising sweep, mixed under his voice, not
   over it. This is the sense we have never used at all, and it is the one every viral account uses.
5. **The promise paid.** Whatever the three seconds claim, the clip delivers - see HOOK_PATTERNS.md.
   A hook that lies buys one view and costs the account.

## What decides which moment gets cut
Not the topic. Kamay, 30 Sept: *"basically all of KT videos have value... it's not much about the
type of video like houses, yes it is but not much. What it really is about is the first 3 sec hooks
and the quality of the video. Think about people's emotions and what their needs are and how to
influence them positively."*

So the cut is chosen by **the strength of its opening moment and the emotion underneath it**:
fear of being left behind, the shame of being broke, wanting to be the person who knows, wanting to
protect a family, wanting to be free of a job. Pick the moment where Kevin says something that lands
on one of those, and open exactly there.

House and property clips still carry a real edge in the numbers (every breakout this account has had
is one), so prefer them **when the moment is equally strong** - never over a stronger opening.

## The scoreboard
**Skip rate, per clip, from Instagram insights.** It is the only number that measures the first
seconds directly. Median today: 47%. Target: under 40%. Every change to the opening is judged on it,
not on taste and not on likes.

## Status - what is built and what is not
| Piece | State |
|---|---|
| Hook is one arresting line, 6 words, concrete | BUILT (hook lint + planner rules) |
| Clip starts on a real sentence, ends on the payoff | BUILT (named words + gates) |
| Hook = what he says in the first ~3 s | BUILT 10 Dec (check_plan + hook_spoken.py) |
| Captions pinned to the sound | BUILT (vsc_v2_time) |
| Hook card colour from the clip's own frame | **NOT BUILT** |
| Push-in / motion across the first 3s | **NOT BUILT** |
| Sound sting under the hook | **NOT BUILT** |
| Skip rate tracked per clip and ranked | Collected, not yet ranked automatically |

The three unbuilt pieces are the next build, in that order. They change what every clip looks and
sounds like in its first three seconds, so each one gets rendered on a real clip and SHOWN to Kamay
before it is allowed near the queue.
