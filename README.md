<p align="center">
  <img src="logo.jpg" alt="Megumi Whisper" width="240" />
</p>

# Megumi Whisper

A voice companion bot for Discord. Join a voice channel, talk, and the bot listens, thinks, and answers out loud with an expressive voice. Everything is configured from a local control panel in your browser.

Megumi Whisper runs on your own PC. The brain and the expressive voice use the Gemini API (free tier works), and everything else (listening, voice changer, control panel) runs locally.

## Features

- **Talk in voice chat.** The bot hears you (Whisper), thinks (Gemini or a local llama.cpp model), and speaks back.
- **Feels like a real conversation.** It starts speaking the first sentence while the rest is still being made, says "hmm" while it thinks, stops when you interrupt (and remembers what it was saying), and keeps what you say while it's thinking.
- **Feels alive.** Reacts to what you say ("hmm", "oh, I see", "wait, really?"), laughs along when you laugh, says "mm-hm" while you tell a long story, has its own mood, matches your energy, knows how long it's been since you last talked, and says goodbye and leaves when you do.
- **Follows your language.** Indonesian, Japanese, or English, depending on what you speak.
- **Expressive voice.** Gemini TTS with a per-reply speaking style plus your own fixed intonation.
- **Automatic fallback.** When a model hits its rate limit, the bot moves to the next brain or voice model by itself, ending with a paid OpenRouter fallback (optional) and a free backup voice.
- **Voice changer (optional).** Run the reply through your own RVC model, with stability options.
- **Personality you write.** Plain-text personality file, a reminder on every reply, adjustable creativity.
- **Memory per user.** Each Discord account gets its own chat history. Recent messages are remembered word for word, older ones become long-term notes, and old conversations can be searched when you bring them up.
- **Grows with you.** It learns your relationship from your conversations (with quotes as proof), shows it as a relationship hexagon, and builds a consistent life story of its own.
- **Cares about you.** Keeps reminders and its own promises, remembers birthdays, can message you first when you've been away, and talks more softly at night.
- **Talks casually.** Everyday informal Indonesian (or slang) instead of textbook language, and you can also chat with it by DM.
- **Group mode.** Listens to everyone in the voice channel and answers when its name is called.
- **Access control.** Let everyone, only the owner, or a list of people use `!join`.
- **Control panel.** `http://localhost:8000`: one page per topic in a sidebar, with a dashboard, system check, voice test, rate-limit view and live log. Changes apply without restarting. English and Indonesian.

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
5. Check **System check** on the **Dashboard**. Every red item tells you what's missing (hover it for the fix).

The sidebar groups the pages: **General** (Dashboard, Presets), **About the bot** (Character, Human touch, Care, Memory), **Speaking** (Voice, Voice changer), **Listening** (Conversation, Ears) and **System** (Brain, Access & group, Discord). A page with unsaved changes shows an orange number next to its name. The **Dashboard** puts the important things in one place: status, system check, your relationship and the bot's current feeling, what's coming up (reminders, promises, plans it will ask about, the next important date), its own day, rate limits and the log.

| Command | What it does |
|---|---|
| `!join` / `!masuk` | The bot joins your voice channel and listens to you |
| `!leave` / `!keluar` | The bot leaves |
| `!forget` / `!lupa` | Deletes your chat memory (in group mode, the owner also clears the group's memory) |
| Any DM to the bot | Chat by text in private (owner, or people allowed by **Who can !join**) |

The bot only listens to the person who typed `!join`. The first person to use `!join` is saved as the owner.

## Recommended setups

The **Presets** page in the control panel fills these in for you. Presets never touch your keys, token, personality or model paths, and they replace the **Brain model order** (re-add `lokal` if you use a local model).

| Preset | Best for | What it sets |
|---|---|---|
| **Free only** | Spending nothing | Free Gemini voices then the backup voice, OpenRouter off, no sentence splitting (saves quota) |
| **Fast** | The shortest wait | Fastest brain first, `base` ears on the GPU, sentence-by-sentence speech, quicker end-of-speech pause |
| **Balanced** | Most people with an NVIDIA GPU | `small` ears on the GPU, three brains as fallback, 30 messages of memory plus long-term notes |
| **Best quality** | A decent GPU, a little extra wait is fine | Smarter brain first, `medium` ears, `rmvpe+` pitch detection with more smoothing, 50 messages of memory |
| **No GPU** | Laptops or PCs without NVIDIA | `base` ears on the CPU, voice changer off |

Rough guide for the ears on a 6 GB GPU: `small` or `medium` on `cuda` both fit next to the voice changer. A local llama.cpp brain on the same GPU usually doesn't fit comfortably; move the ears to `cpu` or use a smaller ears model if you try it.

## Personality

There is no default personality: you write your own. On first start an empty `personality.txt` is created; edit it in the control panel (**Character** page) or in any text editor. Tips:

- Describe who the bot is, its traits, way of talking, reply length, and limits, in plain words (English or Indonesian).
- Add a few example lines in your own words. This helps the most.
- Lower **Creativity** (around 0.5 to 0.6) for more consistent behavior.

No model follows a personality perfectly every time, but clear, concrete descriptions get close.

A built-in safety rule always applies on top of any personality: if someone says they want to hurt themselves or are in danger, the bot stops joking and encourages them to reach out to someone they trust or local emergency services.

## Human touch

These make the bot feel less like a bot. They're all on the **Human touch** page, and each one can be turned off.

**Reactions**
- **Spontaneous reactions.** Right after you finish talking, the bot reacts to what you said: "hmm..." for a question, "ohh, I see..." for a story, "wait, really?!" for something surprising. Then the real answer continues without repeating it.
- **Laughs along.** When you laugh ("haha", "wkwk"), the bot laughs a little before answering. Needs **Laughs & sighs** on.
- **Listening sounds.** When you tell a long story and pause briefly in the middle, the bot quietly says "mm-hm" or "and then?" without cutting in. Use headphones, otherwise its voice can leak into your mic.
- **Reacts to actions.** Feed it, pat its head, poke or tickle it in words ("aaah, here's a bite") and it answers with spoken sounds that fit its personality ("aaaah~ ...nom, nom. Mm!", "ehehe~", "hey! stop it~"), never with narration like *opens mouth*. Any narration that slips through is removed before it's spoken.

All these clips are generated once in the bot's own voice and saved in `data/filler/`. Changing the voice changer settings only re-runs RVC on the saved clips, and turning a type off and on again doesn't remake anything, so neither uses voice quota. Clips are never made from the flat backup voice.

**Mood & way of talking**
- **Mood.** The bot has a mood of its own: sleepy when it just woke up or late at night, fresh in the morning, some days happy or a bit grumpy, and a little sulky for a few replies if you haven't talked in days. It shows in what it says and in how its voice sounds.
- **Feelings that linger.** If it sulks, gets annoyed, sad or happy, the feeling carries into the next replies instead of resetting, and fades slowly (sulking about 10-30 minutes, happiness a few hours). Saying sorry makes it soften sooner. The feeling is read from the speaking style the brain already picks, so it costs nothing extra. The dashboard shows how it feels right now.
- **Matches your energy.** Speak fast and excited and the bot sounds livelier. Speak slowly and quietly and it gets softer. Needs **Reads your tone** on.
- **Imperfect speech** (off by default). Now and then the bot hesitates or corrects one word in the middle of a sentence. It's rare (about one in six replies), never at the start of a reply and never twice in a row. Some people find it natural, others find it odd, so try it and decide.
- **Its own day.** Once a day the bot makes up a plan for its own day that fits its personality (class in the morning, cooking in the evening, reading before bed). Ask "what are you doing?" and the answer matches the time and stays consistent all day. When you're role-playing together, the conversation wins over the plan. Uses one brain request a day.
- **Doesn't nag.** The same warning, joke or advice ("don't fall asleep") is said once per conversation, not five times. The bot is also told which of its sentences it already repeated.

**Awareness**
- **Knows the time.** The bot knows the day and time on the PC running it, and how long it's been since you last talked ("haven't seen you in three days"). Every message in its memory has the time it was sent, and the brain sees a time marker whenever there was a gap of more than an hour or a new day, so it says "yesterday" instead of "earlier" for things that happened yesterday.
- **Knows your Discord activity.** The bot knows if you're playing a game or listening to Spotify, and can bring up a game you just started when it breaks a silence. Turn on **Presence Intent** in the Developer Portal first, then turn this on and restart the bot.
- **Reads your tone.** From each recording the bot measures how loud, fast, high or low you speak, how much your pitch moves, how many pauses there are, and whether you're laughing, and compares that with your own usual way of talking (learned over time and saved in `data/voice_profile.json`). The brain only gets a hint when something differs, like "quieter, slower and lower than usual (sounds tired or sad)", and is told not to comment on it every time. It runs on your PC in a few milliseconds and is free. Laughs it hears also count for the **laughs** side of the relationship hexagon.
- **Gemini listens too** (off by default, on the **Ears** page). Your recording is sent to the Gemini brain together with the transcript, so it really hears your tone, emotion and laughter, and fixes words the ears misheard. About 0.5-1 s slower and uses quota faster. Brains that don't accept audio get the text only.
- **Sees photos.** Send a photo in the chat channel or by DM and it looks at it and reacts like a friend would. Photos aren't stored; the memory just notes that you sent one.

**Coming & going**
- **Auto join & leave.** When the owner (or someone on the allowed list) joins a voice channel, the bot joins too. If the person it's talking with moves to another channel, it follows. It leaves when everyone is gone.
- **Says hi when joining.** The greeting depends on how long you've been gone: "back already?" after a few minutes, a relaxed hello after a few hours, "where have you been..." after days, and a sleepy voice early in the morning. Also after `!join`.
- **Says goodbye and leaves.** Say "I'm off to bed" or "bye for now" and the bot says goodbye in its own style, then leaves the voice channel by itself. The brain decides whether you're really leaving, so "I didn't sleep last night" doesn't count. Not used in group mode.
- **Stepping away.** Say "I'm going to shower", "brb, eating" or "I'll be quiet for a bit" and the bot answers warmly and stays in the channel. While you're away it won't start conversations (promises it made are still kept). When you're back it knows how long you were gone and greets you, maybe with a playful "that took forever, what were you doing?".
- **Start talking after silence.** After the chosen number of seconds of silence, the bot starts talking on its own, always tied to what you last talked about: if you were eating, "so, is it good?"; if you were gaming, "did you win?". The way it does it changes each time: warm, a remark, a little story, muttering to itself, or teasing. New topics only come up when the last one is clearly finished, and it doesn't guess things it can't know (like "you fell asleep, didn't you"). It waits while it has a promise to keep soon. If you're still silent it tries again, up to **Times per silence**, waiting a bit longer each time. Set the seconds to 0 to turn it off.

**Learning & growing** (both can be turned off on the **Human touch** page)
- **Growing personality.** The bot slowly changes from your conversations, a bit like training it, but you can see exactly what it learned. Every ~10 messages (or right away when you correct it) it reflects on the conversation and learns your closeness level, nicknames, inside jokes, favorite topics, how you like replies, and rules you give it ("don't call me that", "less formal"). Replies you clearly enjoyed are kept as style examples. Your `personality.txt` and the safety rules always stay the core.

  To keep it accurate:
  - every item must come with a **word-for-word quote** of what you said, and the quote must exist in the chat, come from you, and actually share words with the item;
  - "sure" items need a clear request in the quote; everything else is a **guess** that only counts after a **second, different proof**;
  - quotes where you said you were joking are ignored, and a second AI check reviews every item;
  - closeness moves at most one step at a time, with at least 20 messages between steps;
  - everything is shown on the **Memory** page with its proof and date. Items you delete are never learned again.

  It's still an AI judgment, so check the Memory page now and then.
- **About itself.** Ask about its past (school, family, childhood), its tastes (food, music, films) or its opinions and, if nothing is written yet, the bot makes up an answer that fits the personality you wrote. Whatever it tells you is recorded (with the quote it came from), so it stays consistent next week and with everyone. What it's doing right now ("I'm tidying the kitchen") is not recorded as its life story. Your personality always wins, and you can edit the list on the **Memory** page.
- **Inside jokes.** Jokes, nicknames and words that keep coming back between you are learned like the other items (with proof), and the bot reuses them now and then when they fit.

**Language style** (on the **Character** page)
- **Baku / Santai / Gaul.** *Santai* (default) makes it talk like a friend in everyday Indonesian: gak, udah, aja, banget, kok, sih. *Gaul* adds slang (anjir, mager, gabut, baper). English and Japanese become casual too. It never writes chat abbreviations like "wkwk" or "btw", because those sound odd when read aloud. If your personality clearly sets the language style, the personality wins.

**Care** (its own page in the control panel)
- **Reminders & promises.** "Remind me at 9 to take my medicine" or "ask me about my exam tomorrow evening": the bot saves it (in `data/reminders.json`, so it survives restarts) and, at that time, says it out loud if you're in voice with it, or sends you a DM (or posts in your last channel if your DMs are closed). Its own promises ("I'll ask you later") are kept the same way. Short promises count too: "I'll call you when the fried rice is ready" becomes a promise a few minutes later, kept where you're talking (voice, or the same chat channel). You can see, add and delete reminders on the **Care** page. Reminders missed because the bot was off for more than 12 hours (15 minutes for short promises) are skipped.
- **Asks how it went.** Plans you mention ("I have an exam tomorrow", "job interview on Thursday") are saved with your own words as proof and a date. After that day, the bot asks once how it went, when the moment fits. The list is on the **Care** page, where you can tell it not to ask.
- **Birthdays & important dates.** Mention your birthday or an important date and it's saved (repeats every year). On the day it congratulates you when you talk, or sends a DM in the morning if you haven't shown up.
- **Missing you** (off by default). If the owner hasn't shown up for the chosen number of hours, the bot sends one short DM first, warm and never pushy. At most once per absence, and never at night.
- **Night mode.** During the hours you choose (default 23:00-05:00) its voice is quieter and softer and its replies shorter. **Real whisper** is optional, but whispering often sounds robotic through the voice changer.
- **DM chat.** The owner (and people allowed by **Who can !join**) can chat with the bot by DM. It answers in text, using the same memory.

**Games**
- Ask it to play: riddles, word chain, 20 questions, would you rather, truth or dare (kept polite), or guess-the-song (it hums songs it makes up). It explains the rules, takes turns, keeps the score in the chat, sometimes cheats playfully and admits it, and admits when it loses.

**Relationship hexagon**
- The **Dashboard** shows the hexagon for the owner, the current closeness and feeling, what it recently learned about you, the next reminders and promises, plans it will ask about, the next important date, and what the bot is doing in its own day.
- The **Memory** page draws a hexagon per person with six sides, all counted from your chats (not guessed by AI): **closeness**, **openness** (how often you talk about feelings), **laughs** (how often you laugh, in text or heard in your voice), **activity** (messages in the last 7 days), **routine** (days you talked in the last 14), and **knows you** (notes and things it learned). Messages from before this feature have no time saved, so activity and routine only count newer ones.
- **Learn from the whole history** reads every old message with that person in parts of 40 (same proof rules) and recalculates closeness from the start, so it only rises as far as your whole history proves. About 2 brain requests per 40 messages, once.
- **Lock closeness** keeps it where you set it.

**Stories and songs**
- **Storytelling.** Ask for a story and the bot tells a longer one, three to six paragraphs, with a short pause between paragraphs like someone reading aloud. You can still interrupt. Long text is split over several Discord messages.
- **Singing.** Ask it to sing and it sings a short song it makes up on the spot, in a sing-song voice. It's not real singing with a melody (the voice models can't do that), but it does it happily. It doesn't sing other people's songs.

The bot also follows built-in conversation rules: it doesn't talk like an assistant, varies reply length, doesn't always end with a question, and when it's interrupted it reacts first ("huh, yeah?") before deciding whether to finish what it was saying.

## Conversation, memory and groups

All of these are in the control panel:

- **Speak sentence by sentence.** The first sentence plays right away while the next one is generated. This roughly halves the wait before the bot starts talking, but uses more voice requests (it burns the free Gemini quota faster).
- **Can be interrupted.** Start talking while the bot speaks and it stops to listen. Use headphones so the bot's own voice doesn't trigger it.
- **End-of-speech pause.** How long you can pause before your sentence counts as finished.
- **Speak while the brain writes.** The bot starts speaking the first finished sentence while the brain is still writing the rest of the answer, which saves 1-2 seconds (more on long stories). Needs **Speak sentence by sentence**. If your brain server doesn't support streaming, the bot notices and uses the normal way.
- **Smart pause.** The bot peeks at what you said during a short pause. A finished question gets answered sooner; a sentence that trails off ("and then...", "so...") gets more time before the bot jumps in. Works best with the ears on the GPU.
- **Long-term summary.** Every 6 messages that fall outside **Messages remembered** are summarized into notes grouped by topic (about them, likes, important events, promises & plans, your relationship), up to 40 points, stored in `data/notes_*.json`. Names, birthdays and unfinished promises are never dropped. The log shows how many messages are left before the next summary. On the **Memory** page you can read and fix the notes, or press **Summarize & reflect now**.
- **Remembers old conversations.** When you bring up something from long ago ("remember what my cat is called?"), the bot searches your **whole** chat history on your PC (fast and free) and gives the brain the matching bits, even if they're far outside the memory window.
- **Export.** The **Memory** page can export every conversation as JSONL (fine-tuning format), in case you ever want to train a real model.
- **Group mode.** The bot hears everyone in the channel (each Discord account separately) and answers when someone says its name or a nickname from **Bot nicknames**. After it answers, that person can keep talking for a few seconds without repeating the name. In that window the bot judges whether what they said was meant for it, and stays quiet when they're clearly talking to someone else. Group chats share one memory per server.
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

- **Chat memory is stored as plain text** in the `data/` folder on the PC running the bot: chats (with the time each message was sent), notes, growth and plans (`growth_*.json`), the life story (`self_story.json`), reminders, important dates, its feelings (`feelings.json`), its day (`my_day.json`) and your voice habits (`voice_profile.json`: numbers only, no audio). Voice recordings and photos are never saved; with **Gemini listens too** or a photo, they're sent to Gemini for that one reply. Whoever runs the bot can read the chats of everyone who talks to it. Tell your friends. `!forget` deletes your own chat, notes and growth.
- **Gemini free tier:** Google may use free-tier prompts and responses to improve its products, and human reviewers may read them. Don't share very sensitive information, or use a paid tier or a local model.
- The control panel only listens on `127.0.0.1`, so other devices on your network can't open it.
- Never commit or share your `.env` file. It contains your tokens and keys.
- A built-in safety rule makes the bot take it seriously and point to real help if someone says they want to hurt themselves, whatever personality you write.

## Tips

- **Use headphones.** Without them, the bot's voice can leak into your microphone and count as you interrupting it.
- **Write the personality concretely.** "Short, calm replies, teases gently, never gets excited" works better than "nice and friendly". A few example lines in your own words help the most.
- **Keep the intonation calm if you use RVC.** Whispery, breathy or sleepy styles are the hardest for the voice changer and cause most of the strange-sounding output.
- **Watch the Dashboard.** They show which brain answered, which voice source was used (free, paid or backup), and which models are rate-limited.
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
| The bot is too sensitive (reacts to breathing, typing or background noise, keeps waiting, or stops talking for no reason) | Lower **Mic sensitivity** on the **Ears** page. Only speech louder than the chosen level counts, and anything shorter than about 0.4 seconds is ignored. If your voice is often missed, raise it. |
| Each sentence takes a long time to start | The free Gemini voices can take 6-9 seconds per sentence. Turn on **Prefer speed** on the **Voice** page to use OpenRouter first (usually 1.5-2.5 seconds, paid but cheap). Voice models that hit their daily limit or respond too slowly are skipped automatically, and the last one that worked is tried first. |
| The bot mishears words and misunderstands you | Pick **large-v3-turbo** as the **Model** on the **Ears** page (fits a 6 GB GPU and mishears the least), or turn on **Gemini listens too**. Words the ears get wrong are shown in the chat as the quoted line, so you can see what it heard. |
| Replies are slow | Put a fast model first (`gemini-3.5-flash-lite`), use `small` or `base` for the ears, and avoid running a local model on the same small GPU. |

## Disclaimer

Megumi Whisper is an independent open-source project. "Megumi" is used as a common Japanese given name. This project is not affiliated with, endorsed by, or connected to any anime, novel, studio, or publisher. Don't add copyrighted characters, images, or voices you don't have rights to.

`edge-tts` uses an unofficial Microsoft endpoint that may change or stop working at any time.

## License

[MIT](LICENSE)
