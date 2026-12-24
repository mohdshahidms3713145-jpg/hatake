# Auto YouTube Shorts Pipeline (n8n + GitHub Actions)

Zero local PC needed! Upload ONLY your ElevenLabs `voice.mp3` to your n8n link, and everything else runs automatically:
1. **faster-whisper** extracts exact word-level timestamps (±20 ms sync).
2. **mix_audio.py** layers 3-mood auto-ducked BGM + frame-synced viral SFX under your untouched voiceover.
3. **render_short.py** renders a 1080×1920 @ 30fps MP4 with karaoke word-highlighted captions.
4. Finished `short.mp4` is POSTed straight back to your n8n webhook → `Attach Metadata` → `Schedule on YouTube1`.

## 5-Minute Setup
1. Create a new **GitHub repo** (private or public) and upload all files from this ZIP.
2. In your **n8n workflow**:
   - Change `Wait for Finished Video1` so you upload your **ElevenLabs `voice.mp3`** (save it to Google Drive/S3/R2 and get a direct download URL).
   - Add a **Gemini node** using `n8n_gemini_prompt.txt` to generate `scenes_json`.
   - Add an **HTTP Request node** (`POST`):
     - URL: `https://api.github.com/repos/<USER>/<REPO>/actions/workflows/render.yml/dispatches`
     - Headers: `Authorization: Bearer <GITHUB_TOKEN>`, `Accept: application/vnd.github+json`
     - Body JSON:
       ```json
       {
         "ref": "main",
         "inputs": {
           "voice_url": "{{ $json.voice_url }}",
           "scenes_json": "{{ JSON.stringify($json.scenes) }}",
           "webhook_url": "https://<YOUR-N8N-DOMAIN>/webhook/finished-short",
           "whisper_lang": "hi"
         }
       }
       ```
   - Add a **Webhook Trigger** (`/webhook/finished-short`) wired straight into `Attach Metadata to Video1` → `Schedule on YouTube1`!

## Test Syntax Locally (Optional)
```bash
python3 -m py_compile align_words.py mix_audio.py render_short.py
```
