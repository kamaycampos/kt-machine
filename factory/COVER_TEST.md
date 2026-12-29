# Cover test: professional Kevin photo vs frame from the clip (from 28 Dec 2026)

Kamay's plan (his yes Dec 28): "a real Kevin wealth shot plus a 3-5 word hook in Kevin's words, half new cover and
half old, winner becomes default". Dec 29 his words on stills cut from videos: "it looks so improvised".

- Arm "pro": `shared/kt_cover.pro` builds the cover on one of 10 professional Kevin photos in `factory/assets/kt_pro`
  (jet stairs, Swiss Alps, terrace, cap, stage and gala; Telegram gold set), the clip's own hook as the headline.
- Arm "frame": the cover from the clean source frame of the clip (`kt_cover.make`, since 13 Nov).
- Which arm: sha1 of the clip's file name (`kt_cover.look_for`), KT_ brands only; written beside the clip as
  `<clip>__cover_look.txt`. Only clips rendered from 29 Dec on are in the test.
- Off switch: `KT_PRO_COVER=off`.
- Score (read after 7 days, at least 20 posts per arm): Instagram views per post and keyword DMs per 1,000 views
  (state/metrics.json + state/dms.json), grouped by look_for(file). Winner becomes the only cover.
- Preview of the pro arm: workflow cover-preview -> release 'previews' / cover_pro_sheet.jpg.
