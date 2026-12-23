# Smart Farming Assistant: design (approved 2026-12-23)

**Why:** take a low-literacy Indian farmer from soil test to crop choice to harvest, in their language, on patchy signal. Priority: a reliable complete flow over scale.

**Goals:** onboarding + plots; soil card/photo/manual entry; top-5 crop ranking with reasons; crop cycle; photo health timeline with trend; stage-wise advice; offline-first sync.
**Non-goals:** paid SMS OTP, on-device AI, iOS release, marketplace.
**Must never happen:** an invented diagnosis; a chemical dose written by the AI; a lost or duplicated offline record.

**Approaches considered:** own FastAPI + PostgreSQL server (chosen); Supabase (AI and advice still need a home); on-device AI (needs a trained model, weak on soil cards).

**Decisions**
- Flutter + Riverpod; sqflite outbox; client-generated UUIDs make every sync idempotent.
- Local profile with name + phone; the server issues a device token. The phone number is NOT verified, so a number never unlocks existing data.
- Weather: Open-Meteo, cached per ~1 km cell. If it is down, advice says forecast unavailable and never assumes "no rain".
- Crop ranking and advice are deterministic rules. AI only reads images. The farmer confirms soil values before ranking.
- Scan pipeline: upload -> queued -> analysed/failed. No AI credentials -> stays queued, retried later.
- Treatment text comes from `treatments` table by issue code; unknown code -> contact KVK.
- Unconfirmed: spec text after "Server-side AI" was cut off in the paste.
- Agronomy tables are drafts and need an agronomist's review; translations need native review.
