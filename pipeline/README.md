# pipeline/ — Agent 2 (Indus) network stage

Every network/API job for GK HACKTER runs here on GitHub Actions, never in the agent sandbox.

## pipeline-voice (`.github/workflows/pipeline-voice.yml`)

Triggered by any change inside `pipeline/`.

1. Reads `pipeline/script.txt` (word-for-word copy of Drive `incoming/<slug>/02-script`).
2. Calls ElevenLabs `text-to-speech` with voice **Aarush** `PGnJCOJM679NpBwi71JI`.
   Model order: `eleven_v4` -> `eleven_v3` -> `eleven_multilingual_v2` (tags stripped for v2).
   Key order: `ELEVEN_KEY_1` -> `ELEVEN_KEY_2`. If the shared voice is missing from the
   account it is added via `voices/add/{public_owner_id}/{voice_id}`.
3. Writes `audio.mp3` (mp3_44100_128) + `voice-meta.json` to the repo root and commits them.
4. Log: `pipeline/RUN.txt` (includes the model list and a Composio Drive capability probe).

## voice-meta.json

`voice_id`, `model_id`, `history_item_id`, `duration_sec`, `account_used`, plus
`chars`, `bytes`, `output_format`, `generated_at`.

## Download recovery

If a signed audio URL 403s, pull the audio again from
`GET https://api.elevenlabs.io/v1/history/<history_item_id>/audio` — the id is in `voice-meta.json`.
