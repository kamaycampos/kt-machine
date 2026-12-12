"""KT's lane by episode title - one rule for the planner prep (routine_prep.py) and the Mac's YouTube drop (yt_drop.py).

13 Nov 2026: off-lane titles (WB health, relationships, politics) no longer take a KT reading slot.
12 Dec 2026: mindset titles added - four solo Kevin shows ("The TRUTH About Letting Go", "Surround Yourself
with Positive Words", "The Past is a Cancelled Check", "The Importance of a Support Network") sat stocked and
transcribed, never offered, while the planner re-read mined shows for 2 clips. PLANNING.md still judges each one.
"""
import re

KT_LANE = re.compile(
    r"money|rich|wealth|million|billion|success|manifest|wish|goal|secret|brotherhood|"
    r"attraction|mind|dream|desire|business|debt|credit|invest|estate|income|broke|"
    r"abundan|prosper|vibrat|frequen|subconscious|belie|habit|entrepreneur|luck|happ|"
    r"let(ting)? (it )?go|positive|support|mindset|think|thought|confiden|fear|motivat|purpose|"
    r"focus|disciplin|potential|limitless|creation|intention|super ?power|winner|achiev", re.I)
