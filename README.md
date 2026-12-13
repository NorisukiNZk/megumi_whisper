<p align="center">
  <img src="logo.jpg" alt="Megumi Whisper" width="240" />
</p>

# Megumi Whisper

A voice companion bot for Discord. Join a voice channel, talk, and the bot listens, thinks, and answers out loud with an expressive voice. Everything is configured from a local control panel in your browser.

Megumi Whisper runs on your own PC. The brain and the expressive voice use the Gemini API (free tier works), and everything else (listening, voice changer, control panel) runs locally.

## Features

- **Talk in voice chat.** The bot hears you (Whisper), thinks (Gemini or a local llama.cpp model), and speaks back.
- **Feels like a real conversation.** It starts speaking the first sentence while the rest is still being made, says "hmm" while it thinks, stops when you interrupt (and remembers what it was saying), and keeps what you say while it's thinking.
- **Feels alive.** Knows the time, notices when you sound quieter or faster than usual, can see what you're playing on Discord, joins and greets you when you enter voice, and starts a conversation after a long silence.
- **Follows your language.** Indonesian, Japanese, or English, depending on what you speak.
- **Expressive voice.** Gemini TTS with a per-reply speaking style plus your own fixed intonation.
- **Automatic fallback.** When a model hits its rate limit, the bot moves to the next brain or voice model by itself, ending with a paid OpenRouter fallback (optional) and a free backup voice.
- **Voice changer (optional).** Run the reply through your own RVC model, with stability options.
- **Personality you write.** Plain-text personality file, a reminder on every reply, adjustable creativity.
- **Memory per user.** Each Discord account gets its own chat history. Choose how many messages the bot remembers, and older chats are summarized into long-term notes.
- **Group mode.** Listens to everyone in the voice channel and answers when its name is called.
- **Access control.** Let everyone, only the owner, or a list of people use `!join`.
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

## Setup walkthrough

### 0. Install the tools

**Windows**

1. **Python 3.10:** download the *Windows installer (64-bit)* from the [Python 3.10.11 page](https://www.python.org/downloads/release/python-31011/). On the first screen, tick **Add python.exe to PATH**, then **Install Now**. Check with `py -3.10 --version`.
2. **FFmpeg:** open Command Prompt and run `winget install ffmpeg`. Close and reopen Command Prompt, then check with `ffmpeg -version`.
3. **Git** (or GitHub Desktop): `winget install Git.Git`.
4. **NVIDIA GPU (optional):** update your graphics driver so PyTorch can use CUDA.

**Linux / macOS**

Install Python 3.10, FFmpeg and Git with your package manager (for example `sudo apt install python3.10 python3.10-venv ffmpeg git`, or `brew install python@3.10 ffmpeg git`).

### 1. Create the Discord bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) and create an application.
2. **Bot** tab: turn on **Message Content Intent**, then **Reset Token** and copy the token.
3. Optional: also turn on **Presence Intent** if you want the bot to know what you're playing or listening to.
4. **OAuth2 → URL Generator**: tick **bot**, then the permissions **View Channels**, **Send Messages**, **Read Message History**, **Connect**, **Speak**. Open the generated link and add the bot to your server. Administrator is not needed.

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

### 5. First-time settings

In the control panel:

1. **Presets:** pick the one that matches your PC (see below), review the orange fields, then **Save**.
2. **Character:** set **What to call you**, and write the personality.
3. **Voice:** pick a **Gemini voice** and use **Voice test → Play** to hear it in the voice channel.
4. Optional: add an **OpenRouter key** so the bot never falls back to the flat backup voice when the free quota runs out.
5. Check **System check** in the Overview. Every red item tells you what's missing (hover it for the fix).

| Command | What it does |
|---|---|
| `!join` / `!masuk` | The bot joins your voice channel and listens to you |
| `!leave` / `!keluar` | The bot leaves |
| `!forget` / `!lupa` | Deletes your chat memory (in group mode, the owner also clears the group's memory) |

The bot only listens to the person who typed `!join`. The first person to use `!join` is saved as the owner.

## Recommended setups

The **Presets** section in the control panel fills these in for you. Presets never touch your keys, token, personality or model paths, and they replace the **Brain model order** (re-add `lokal` if you use a local model).

| Preset | Best for | What it sets |
|---|---|---|
| **Free only** | Spending nothing | Free Gemini voices then the backup voice, OpenRouter off, no sentence splitting (saves quota) |
| **Fast** | The shortest wait | Fastest brain first, `base` ears on the GPU, sentence-by-sentence speech, quicker end-of-speech pause |
| **Balanced** | Most people with an NVIDIA GPU | `small` ears on the GPU, three brains as fallback, 30 messages of memory plus long-term notes |
| **Best quality** | A decent GPU, a little extra wait is fine | Smarter brain first, `medium` ears, `rmvpe+` pitch detection with more smoothing, 50 messages of memory |
| **No GPU** | Laptops or PCs without NVIDIA | `base` ears on the CPU, voice changer off |

Rough guide for the ears on a 6 GB GPU: `small` or `medium` on `cuda` both fit next to the voice changer. A local llama.cpp brain on the same GPU usually doesn't fit comfortably; move the ears to `cpu` or use a smaller ears model if you try it.

## Personality

There is no default personality: you write your own. On first start an empty `personality.txt` is created; edit it in the control panel (**Character** section) or in any text editor. Tips:

- Describe who the bot is, its traits, way of talking, reply length, and limits, in plain words (English or Indonesian).
- Add a few example lines in your own words. This helps the most.
- Lower **Creativity** (around 0.5 to 0.6) for more consistent behavior.

No model follows a personality perfectly every time, but clear, concrete descriptions get close.

A built-in safety rule always applies on top of any personality: if someone says they want to hurt themselves or are in danger, the bot stops joking and encourages them to reach out to someone they trust or local emergency services.

## Human touch

These make the bot feel less like a bot. All are in the control panel (**Human touch** section):

- **Spontaneous reactions.** Right after you finish talking, the bot says a short reaction that fits what you said: "hmm..." for a question, "oh, I see..." for a story, "huh?" for something surprising. Then the real answer continues without repeating it. The clips are generated once in its own voice and saved in `data/filler/`. Changing the voice changer settings only re-runs RVC on the saved clips, so it doesn't use any voice quota. They're never made from the flat backup voice. Turn it off or set how often it happens.
- **Start talking after silence.** After the chosen number of seconds of silence, the bot starts a light conversation on its own, sometimes asking about something from its memory notes. Once per silence; set it to 0 to turn it off.
- **Auto join & leave.** When the owner (or someone on the allowed list) joins a voice channel, the bot joins too and says hi. If the person it's talking with moves to another channel, it follows. It leaves when everyone is gone.
- **Knows the time.** The bot knows the day and time on the PC running it.
- **Reads your tone.** The bot compares how loud and how fast you speak with your usual and gets a hint like "speaking more quietly than usual".
- **Knows your Discord activity.** The bot knows if you're playing a game or listening to Spotify. Turn on **Presence Intent** in the Developer Portal first, then turn this on and restart the bot.

The bot also follows built-in conversation rules: it doesn't talk like an assistant, varies reply length, doesn't always end with a question, and when it's interrupted it reacts first ("huh, yeah?") before deciding whether to finish what it was saying.

## Conversation, memory and groups

All of these are in the control panel:

- **Speak sentence by sentence.** The first sentence plays right away while the next one is generated. This roughly halves the wait before the bot starts talking, but uses more voice requests (it burns the free Gemini quota faster).
- **Can be interrupted.** Start talking while the bot speaks and it stops to listen. Use headphones so the bot's own voice doesn't trigger it.
- **End-of-speech pause.** How long you can pause before your sentence counts as finished.
- **Long-term summary.** Messages that fall outside **Messages remembered** are summarized into short notes (stored in `data/notes_*.json`), so the bot keeps important facts without sending the whole history every time. You can read and fix the notes in the **Memory** section.
- **Group mode.** The bot hears everyone in the channel (each Discord account separately) and answers when someone says its name or a nickname from **Bot nicknames**. After it answers, that person can keep talking for a few seconds without repeating the name. Group chats share one memory per server.
- **Who can !join.** `everyone`, `owner`, or `list` (owner plus the Discord IDs you add).

## Voice sources and limits

Voices are tried in this order:

1. **Free Gemini TTS models.** Expressive. Each model has a small daily quota on the free tier (around 10 requests per model per day at the time of writing). Check yours on the [AI Studio rate limit page](https://aistudio.google.com/rate-limit).
2. **OpenRouter (optional, paid).** Same Gemini voices, no daily cap. Add `OR_KEY` to use it. Very cheap for short replies. The control panel shows how much the key has used and how much of its limit is left.
3. **Google Cloud Chirp 3 HD / ElevenLabs (optional).**
4. **Backup voice (edge-tts).** Free and unlimited, but without expression.

The brain works the same way: put several models in **Brain model order** and the bot moves on when one is busy or rate-limited.

## Voice changer (RVC, optional)

Put your own RVC model (`.pth` and optionally `.index`) in `models/rvc/`, then set the paths in the control panel, for example `models/rvc/voice.pth`. Turn it on or off with the **RVC** switch.

Only use voices you have the right to use: your own, someone who gave you permission, or a model whose license allows it. Do not clone real people's voices without their consent.

If the pitch sometimes sounds off, try another **Pitch detection method** (`rmvpe+` or `crepe`), raise **Pitch smoothing**, or lower **Similarity**. Calm, steady base voices convert most cleanly; whispery or breathy styles tend to cause artifacts.

On GTX 16-series cards the voice changer automatically runs in full precision.

## Local brain (optional)

You can run the brain on your own GPU with [llama.cpp](https://github.com/ggml-org/llama.cpp):

1. Set `LOKAL_LLAMA` (path to `llama-server`) and `LOKAL_MODEL` (path to a `.gguf` model) in `.env`.
2. Run `local-brain.bat` or `./local-brain.sh`.
3. Put `lokal` first in **Brain model order**, for example `lokal,gemini-3.5-flash-lite`. If the local server is off, the bot falls back to Gemini.

A 4B model fits on a 6 GB GPU, but sharing the GPU with Whisper and RVC can make everything slower. Small models also follow the personality less closely.

## Privacy and safety

- **Chat memory is stored as plain text** in the `data/` folder on the PC running the bot. Whoever runs the bot can read the chats of everyone who talks to it. Tell your friends.
- **Gemini free tier:** Google may use free-tier prompts and responses to improve its products, and human reviewers may read them. Don't share very sensitive information, or use a paid tier or a local model.
- The control panel only listens on `127.0.0.1`, so other devices on your network can't open it.
- Never commit or share your `.env` file. It contains your tokens and keys.
- A built-in safety rule makes the bot take it seriously and point to real help if someone says they want to hurt themselves, whatever personality you write.

## Tips

- **Use headphones.** Without them, the bot's voice can leak into your microphone and count as you interrupting it.
- **Write the personality concretely.** "Short, calm replies, teases gently, never gets excited" works better than "nice and friendly". A few example lines in your own words help the most.
- **Keep the intonation calm if you use RVC.** Whispery, breathy or sleepy styles are the hardest for the voice changer and cause most of the strange-sounding output.
- **Watch the Overview and Log.** They show which brain answered, which voice source was used (free, paid or backup), and which models are rate-limited.
- **Back up your personal files.** `.env`, `personality.txt`, `models/rvc/` and `data/` are not on GitHub, by design. Copy them somewhere safe now and then.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ffmpeg was not found` | Install FFmpeg and restart the terminal (or the PC). |
| `numpy.dtype size changed` | `venv\Scripts\python -m pip install numpy==1.26.4` |
| `PrivilegedIntentsRequired` | Turn on **Message Content Intent** in the Developer Portal. If you turned on **Knows your Discord activity**, also turn on **Presence Intent** (or turn the setting off). |
| Control panel won't open (port in use) | Another copy of the bot may still be running. Close it, or set `GUI_PORT=8001`. |
| Bot freezes when you click the console window (Windows) | Fixed in the code: logging runs on its own thread. Use the control panel log instead of selecting text in the console. |
| The bot answers things nobody said ("thanks for watching") | That's the listening model hearing noise. Known phrases like that are filtered out automatically. If it still happens, use headphones or raise **End-of-speech pause** a little. |
| Replies are slow | Put a fast model first (`gemini-3.5-flash-lite`), use `small` or `base` for the ears, and avoid running a local model on the same small GPU. |

## Disclaimer

Megumi Whisper is an independent open-source project. "Megumi" is used as a common Japanese given name. This project is not affiliated with, endorsed by, or connected to any anime, novel, studio, or publisher. Don't add copyrighted characters, images, or voices you don't have rights to.

`edge-tts` uses an unofficial Microsoft endpoint that may change or stop working at any time.

## License

[MIT](LICENSE)
