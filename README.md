<p align="center">
  <img src="logo.jpg" alt="Megumi Whisper" width="240" />
</p>

# Megumi Whisper

A voice companion bot for Discord. Join a voice channel, talk, and the bot listens, thinks, and answers out loud with an expressive voice. Everything is configured from a local control panel in your browser.

Megumi Whisper runs on your own PC. The brain and the expressive voice use the Gemini API (free tier works), and everything else (listening, voice changer, control panel) runs locally.

## Features

- **Talk in voice chat.** The bot hears you (Whisper), thinks (Gemini or a local llama.cpp model), and speaks back.
- **Follows your language.** Indonesian, Japanese, or English, depending on what you speak.
- **Expressive voice.** Gemini TTS with a per-reply speaking style plus your own fixed intonation.
- **Automatic fallback.** When a model hits its rate limit, the bot moves to the next brain or voice model by itself, ending with a paid OpenRouter fallback (optional) and a free backup voice.
- **Voice changer (optional).** Run the reply through your own RVC model, with stability options.
- **Personality you write.** Plain-text personality file, a reminder on every reply, adjustable creativity.
- **Memory per user.** Each Discord account gets its own chat history. Choose how many messages the bot remembers.
- **Control panel.** `http://localhost:8000`: switches, sliders, voice test, rate-limit view, live log. Changes apply without restarting. English and Indonesian.

## How it works

```
Your voice ──► Whisper (local) ──► Brain (Gemini / llama.cpp) ──► Voice (Gemini TTS) ──► RVC (optional, local) ──► Discord
```

## Requirements

- **Python 3.10** (some voice-changer libraries don't support newer versions yet)
- **FFmpeg** on your PATH (Windows: `winget install ffmpeg`)
- **NVIDIA GPU recommended** for the voice changer and faster listening. Everything also works on CPU, just slower.
- A **Discord bot** and a **Gemini API key** (free)

## Quick start

### 1. Create the Discord bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) and create an application.
2. **Bot** tab: turn on **Message Content Intent**, then **Reset Token** and copy the token.
3. **OAuth2 → URL Generator**: tick **bot**, then the permissions **View Channels**, **Send Messages**, **Read Message History**, **Connect**, **Speak**. Open the generated link and add the bot to your server. Administrator is not needed.

### 2. Get a Gemini API key

Create a key at [Google AI Studio](https://aistudio.google.com/apikey). No credit card is needed for the free tier.

### 3. Install

**Windows**

```
git clone https://github.com/anyariz02/megumi-whisper.git
cd megumi-whisper
install.bat
```

**Linux / macOS**

```
git clone https://github.com/anyariz02/megumi-whisper.git
cd megumi-whisper
./install.sh
```

The installer creates `.env` from `.env.example`. Open `.env` and fill in at least `DISCORD_TOKEN` and `LLM_KEY`.

### 4. Run

Run `start.bat` (Windows) or `./start.sh`. The first start downloads the listening model, which can take a few minutes. The control panel opens at **http://localhost:8000**.

In Discord, join a voice channel and type `!join`. Then just talk.

| Command | What it does |
|---|---|
| `!join` / `!masuk` | The bot joins your voice channel and listens to you |
| `!leave` / `!keluar` | The bot leaves |
| `!forget` / `!lupa` | Deletes your chat memory |

The bot only listens to the person who typed `!join`. The first person to use `!join` is saved as the owner.

## Personality

On first start, `personality.example.txt` is copied to `personality.txt`. Edit it in the control panel (**Character** section) or in any text editor. Tips:

- Describe traits, way of talking, reply length, and limits in plain words.
- Add a few example lines in your own words. This helps the most.
- Lower **Creativity** (around 0.5 to 0.6) for more consistent behavior.

No model follows a personality perfectly every time, but clear, concrete descriptions get close.

## Voice sources and limits

Voices are tried in this order:

1. **Free Gemini TTS models.** Expressive. Each model has a small daily quota on the free tier (around 10 requests per model per day at the time of writing). Check yours on the [AI Studio rate limit page](https://aistudio.google.com/rate-limit).
2. **OpenRouter (optional, paid).** Same Gemini voices, no daily cap. Add `OR_KEY` to use it. Very cheap for short replies.
3. **Google Cloud Chirp 3 HD / ElevenLabs (optional).**
4. **Backup voice (edge-tts).** Free and unlimited, but without expression.

The brain works the same way: put several models in **Brain model order** and the bot moves on when one is busy or rate-limited.

## Voice changer (RVC, optional)

Put your own RVC model (`.pth` and optionally `.index`) in `models/rvc/`, then set the paths in the control panel, for example `models/rvc/voice.pth`. Turn it on or off with the **RVC** switch.

Only use voices you have the right to use: your own, someone who gave you permission, or a model whose license allows it. Do not clone real people's voices without their consent.

On GTX 16-series cards the voice changer automatically runs in full precision.

## Local brain (optional)

You can run the brain on your own GPU with [llama.cpp](https://github.com/ggml-org/llama.cpp):

1. Set `LOKAL_LLAMA` (path to `llama-server`) and `LOKAL_MODEL` (path to a `.gguf` model) in `.env`.
2. Run `local-brain.bat` or `./local-brain.sh`.
3. Put `lokal` first in **Brain model order**, for example `lokal,gemini-3.5-flash-lite`. If the local server is off, the bot falls back to Gemini.

A 4B model fits on a 6 GB GPU, but sharing the GPU with Whisper and RVC can make everything slower. Small models also follow the personality less closely.

## Custom logo

Put a `logo.png` or `logo.jpg` in the bot folder and it appears in the top-left of the control panel. Logo files are ignored by git.

## Privacy and safety

- **Chat memory is stored as plain text** in the `data/` folder on the PC running the bot. Whoever runs the bot can read the chats of everyone who talks to it. Tell your friends.
- **Gemini free tier:** Google may use free-tier prompts and responses to improve its products, and human reviewers may read them. Don't share very sensitive information, or use a paid tier or a local model.
- The control panel only listens on `127.0.0.1`, so other devices on your network can't open it.
- Never commit or share your `.env` file. It contains your tokens and keys.
- The default personality tells the bot to take it seriously and point to real help if someone says they want to hurt themselves. Keep that kind of rule in your own personality.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ffmpeg was not found` | Install FFmpeg and restart the terminal (or the PC). |
| `numpy.dtype size changed` | `venv\Scripts\python -m pip install numpy==1.26.4` |
| `PrivilegedIntentsRequired` | Turn on **Message Content Intent** in the Developer Portal. |
| Control panel won't open (port in use) | Another copy of the bot may still be running. Close it, or set `GUI_PORT=8001`. |
| Bot freezes when you click the console window (Windows) | Fixed in the code: logging runs on its own thread. Use the control panel log instead of selecting text in the console. |
| Replies are slow | Put a fast model first (`gemini-3.5-flash-lite`), use `small` or `base` for the ears, and avoid running a local model on the same small GPU. |

## Disclaimer

Megumi Whisper is an independent open-source project. "Megumi" is used as a common Japanese given name. This project is not affiliated with, endorsed by, or connected to any anime, novel, studio, or publisher. The default personality is original. Don't add copyrighted characters, images, or voices you don't have rights to.

`edge-tts` uses an unofficial Microsoft endpoint that may change or stop working at any time.

## License

[MIT](LICENSE)
