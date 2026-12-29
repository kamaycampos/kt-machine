# Wealth moments test: real Kevin lifestyle cutaways vs plain clips (from 29 Dec 2026)

Kamay's plan (his "Yes, start it", 28 Dec): "a library of images and short little video moments of KT living his
wealthy life to add to the clips". Rules: real Kevin footage only (never AI), professional footage (never stills cut
from his YouTube talks), never cut Kevin off.

- What: while Kevin talks, the picture cuts away for 1.6 s to his real life and comes back. His voice runs under it;
  the hook card, headline and captions stay on top. About one moment every 16 s (1 to 4 per clip), never in the first
  5.5 s (the hook) or the last 4 s, each starting on one of his words, a different video each time.
- Footage: `shared/kt_broll.py` LIB, 25 spans from 10 Telegram gold videos (factory/TELEGRAM_GOLD.md), all 1040 px wide
  and up, picked from contact sheets (workflow broll-preview, ids) with no burned-in text or end cards: private jet,
  Bentley, The Dolder Grand, G-wagon, Ferrari, Patek Philippe, KT luggage, gala, standing ovations.
- Which clips: KT_ brands only (never AR_). KT_BROLL=test gives half the KT clips the moments, by
  sha1("broll:" + file name) - independent of the cover test's half. KT_BROLL=all = every KT clip. KT_BROLL=off or
  unset = none. Repo variable KT_BROLL, read by factory.yml; the code default is in kt_broll.mode().
- Record: each clip with moments has `<clip>__broll.json` beside it (times, video, what it shows).
- Gates: the moments stay clear of the frames the face gates sample (speaker_in_frame, kevin_share), so those gates
  still judge Kevin as before. Proof render: workflow broll-preview with vid/t_in/t_out (factory/broll_test.py), files
  BROLL_TEST_* in the 'previews' release, with a control render without moments.
- Score (read after 7 days, at least 20 posts per arm): Instagram views per post, ig_reels_avg_watch_time,
  reels_skip_rate and keyword DMs per 1,000 views (state/metrics.json + state/dms.json), grouped by
  kt_broll.arm(file). The winner becomes every clip.
