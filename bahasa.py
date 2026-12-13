"""Teks log, pesan Discord, dan pesan GUI dalam bahasa Inggris (bawaan) dan Indonesia.

Bahasa dipilih lewat BAHASA_UI di .env atau tombol EN/ID di GUI.
"""
import os

T = {
    # ---- otak ----
    "brain_limit": {"en": "Rate limited.", "id": "Kena limit."},
    "brain_busy": {"en": "server busy ({status})", "id": "server sibuk ({status})"},
    "brain_error": {"en": "Brain error {status}: {detail}", "id": "Otak error {status}: {detail}"},
    "brain_answered": {"en": "  brain answered by {model} ({sec} s)", "id": "  otak dijawab {model} ({sec} detik)"},
    "brain_unreachable": {"en": "Brain {model} unreachable (local server off?), trying next",
                          "id": "Otak {model} tidak bisa dihubungi (server lokal mati?), coba berikutnya"},
    "brain_slow": {"en": "Brain {model} too slow, trying next", "id": "Otak {model} terlalu lama, coba berikutnya"},
    "brain_failed": {"en": "Brain {model} failed, trying next:", "id": "Otak {model} gagal, coba berikutnya:"},
    "brain_all_limited": {"en": "all brains are rate limited", "id": "semua otak sedang kena limit"},
    "brain_time": {"en": "  brain : {sec} s", "id": "  otak  : {sec} detik"},
    # ---- suara ----
    "no_audio": {"en": "no audio in response", "id": "tidak ada audio di jawaban"},
    "not_audio": {"en": "response is not audio: {detail}", "id": "jawaban bukan audio: {detail}"},
    "or_style_rejected": {"en": "  OpenRouter rejected the speaking style, retrying without it",
                          "id": "  OpenRouter menolak gaya bicara, kirim ulang tanpa gaya"},
    "source": {"en": "  source: {name}", "id": "  sumber: {name}"},
    "source_paid": {"en": "  source: OpenRouter {model} ({voice}), paid", "id": "  sumber: OpenRouter {model} ({voice}), berbayar"},
    "source_backup": {"en": "  source: backup edge-tts ({voice}), no expression",
                      "id": "  sumber: cadangan edge-tts ({voice}), tanpa ekspresi"},
    "voice_failed": {"en": "{name} voice failed:", "id": "Suara {name} gagal:"},
    "voice_failed_next": {"en": "Voice {model} failed, trying next:", "id": "Suara {model} gagal, coba berikutnya:"},
    "voice_skipped": {"en": "  {model} still rate limited, skipped", "id": "  {model} masih kena limit, dilewati"},
    "gemini_off_empty": {"en": "  (Gemini voice not used: Gemini voice is empty)",
                         "id": "  (suara Gemini tidak dipakai: pilihan Suara Gemini kosong)"},
    "gemini_off_key": {"en": "  (Gemini voice not used: Gemini API key not found)",
                       "id": "  (suara Gemini tidak dipakai: API key Gemini tidak terbaca)"},
    "voice_time": {"en": "  voice : {sec} s", "id": "  suara : {sec} detik"},
    "voice_make_failed": {"en": "Failed to make voice:", "id": "Gagal membuat suara:"},
    # ---- RVC ----
    "rvc_gpu": {"en": "RVC using GPU:", "id": "RVC memakai GPU:"},
    "rvc_cpu": {"en": "WARNING: GPU not found, RVC running on CPU (slow).",
                "id": "PERINGATAN: GPU tidak terdeteksi, RVC jalan di CPU (lambat)."},
    "rvc_off": {"en": "RVC turned off", "id": "RVC dimatikan"},
    "rvc_loading": {"en": "Loading RVC voice changer...", "id": "Menyiapkan voice changer RVC..."},
    "rvc_load_failed": {"en": "RVC FAILED to load, bot running without voice changer:",
                        "id": "RVC GAGAL disiapkan, bot jalan tanpa voice changer:"},
    "rvc_load_failed_short": {"en": "RVC failed: {detail}", "id": "RVC gagal: {detail}"},
    "rvc_on": {"en": "RVC active", "id": "RVC aktif"},
    "rvc_updated": {"en": "RVC settings updated", "id": "Setelan RVC diperbarui"},
    "rvc_parts": {"en": "  rvc   : processed {n} parts", "id": "  rvc   : diproses {n} bagian"},
    "rvc_failed": {"en": "RVC failed, using original voice:", "id": "RVC gagal, pakai suara asli:"},
    "rvc_time": {"en": "  rvc   : {sec} s", "id": "  rvc   : {sec} detik"},
    "rvc_run_install": {"en": "Run the install script, then try again.", "id": "Jalankan install.bat / install.sh lalu coba lagi."},
    # ---- telinga ----
    "packet_failed": {"en": "Failed to read voice packet ({n}x):", "id": "Gagal membaca paket suara ({n}x):"},
    "ears_loading": {"en": "Loading ears ({model}, {device}), downloading model the first time...",
                     "id": "Menyiapkan telinga ({model}, {device}), pertama kali mengunduh model..."},
    "ears_gpu": {"en": "Ears using GPU.", "id": "Telinga memakai GPU."},
    "ears_gpu_failed": {"en": "Ears failed to use GPU, switching to CPU:", "id": "Telinga gagal pakai GPU, pindah ke CPU:"},
    "heard": {"en": "  heard [{lang}]: {text}", "id": "  dengar [{lang}]: {text}"},
    "hear_time": {"en": "  hear  : {sec} s", "id": "  dengar: {sec} detik"},
    "ears_change_failed": {"en": "Failed to change ears:", "id": "Gagal mengganti telinga:"},
    # ---- bot & Discord ----
    "online": {"en": "Bot online as {user}. Join a voice channel and type !join",
               "id": "Bot online sebagai {user}. Masuk voice channel lalu ketik !masuk"},
    "owner_set": {"en": "Bot owner set: {name} ({id})", "id": "Pemilik bot diset: {name} ({id})"},
    "dc_join_first": {"en": "Join a voice channel first.", "id": "Kamu masuk voice channel dulu ya."},
    "dc_joined": {"en": "I'm in. Just talk, or type in this channel.",
                  "id": "Aku sudah masuk. Ngomong saja, atau ketik di channel ini."},
    "dc_forgot": {"en": "Our chat memory has been deleted.", "id": "Ingatan obrolan kita sudah dihapus."},
    "dc_brain_busy": {"en": "-# {name} can't think right now (brain server is busy). Please try again.",
                      "id": "-# {name} lagi nggak bisa mikir sebentar (server otaknya sibuk). Coba ulangi ya."},
    "dc_error": {"en": "-# Technical problem. Details are in the control panel log.",
                 "id": "-# Ada gangguan teknis. Detailnya ada di log pengaturan."},
    "interrupted": {"en": "  interrupted, listening again", "id": "  disela, mendengarkan lagi"},
    "notes_updated": {"en": "  memory notes updated ({n} old messages summarized)",
                      "id": "  catatan ingatan diperbarui ({n} pesan lama diringkas)"},
    "notes_failed": {"en": "Failed to update memory notes:", "id": "Gagal memperbarui catatan ingatan:"},
    "group_ignored": {"en": "  {name} spoke without calling the bot's name, ignored",
                      "id": "  {name} bicara tanpa memanggil nama bot, diabaikan"},
    "dc_not_allowed": {"en": "Sorry, only allowed people can use this command.",
                       "id": "Maaf, perintah ini cuma boleh dipakai orang yang diizinkan."},
    "dc_joined_group": {"en": "I'm in (group mode). Call me by name, like \"{name}, ...\", and I'll answer.",
                        "id": "Aku sudah masuk (mode grup). Panggil namaku, misalnya \"{name}, ...\", nanti aku jawab."},
    "filler_ready": {"en": "  spontaneous reactions ready ({lang}, {n} clips)", "id": "  respons spontan siap ({lang}, {n} klip)"},
    "filler_skip": {"en": "  spontaneous reactions skipped: only the flat backup voice is available right now",
                    "id": "  respons spontan dilewati: sekarang cuma ada suara cadangan yang datar"},
    "proactive": {"en": "  bot started talking on its own", "id": "  bot memulai obrolan sendiri"},
    "auto_joined": {"en": "Joined voice automatically because {name} joined", "id": "Masuk voice otomatis karena {name} masuk"},
    "auto_left": {"en": "Everyone left the voice channel, leaving too", "id": "Semua orang keluar dari voice channel, ikut keluar"},
    "intents_missing": {"en": "Discord refused a privileged intent. If you turned on 'Knows your Discord activity', also turn on "
                              "PRESENCE INTENT in the Discord Developer Portal (Bot tab), or set TAHU_AKTIVITAS=tidak in .env.",
                        "id": "Discord menolak intent khusus. Kalau kamu menyalakan 'Tahu aktivitas Discord', nyalakan juga "
                              "PRESENCE INTENT di Discord Developer Portal (tab Bot), atau isi TAHU_AKTIVITAS=tidak di .env."},
    "heard_ignored": {"en": "  ignored (probably noise, not speech): {text}", "id": "  diabaikan (kemungkinan berisik, bukan ucapan): {text}"},
    "relisten": {"en": "  voice reconnected, listening again", "id": "  voice tersambung ulang, mendengarkan lagi"},
    "followed": {"en": "Followed {name} to another voice channel", "id": "Ikut pindah channel bersama {name}"},
    "gui_notes_saved": {"en": "Memory notes saved.", "id": "Catatan ingatan disimpan."},
    # ---- GUI ----
    "gui_saved_log": {"en": "Settings saved from control panel.", "id": "Pengaturan disimpan dari GUI."},
    "gui_saved": {"en": "Saved and applied.", "id": "Tersimpan dan langsung berlaku."},
    "gui_token_changed": {"en": "Discord token changed: close and restart the bot.",
                          "id": "Token Discord berubah: tutup lalu jalankan ulang bot."},
    "gui_loading_models": {"en": "Loading models, see the log.", "id": "Sedang memuat model, lihat log di bawah."},
    "gui_need_text": {"en": "Type a sentence first.", "id": "Tulis kalimatnya dulu."},
    "gui_not_in_voice": {"en": "Bot is not in a voice channel. Type !join in Discord first.",
                         "id": "Bot belum di voice channel. Ketik !masuk di Discord dulu."},
    "gui_ab_1": {"en": "  A/B test: 1) without RVC", "id": "  Tes A/B: 1) tanpa RVC"},
    "gui_ab_2": {"en": "  A/B test: 2) with RVC", "id": "  Tes A/B: 2) dengan RVC"},
    "gui_ab_done": {"en": "Played: first without RVC, then with RVC.", "id": "Diputar: pertama tanpa RVC, lalu dengan RVC."},
    "gui_played": {"en": "Played in the voice channel.", "id": "Sudah diputar di voice channel."},
    "gui_rvc_reset_log": {"en": "RVC settings reset to defaults (pitch unchanged).",
                          "id": "Setelan RVC dikembalikan ke bawaan (pitch tidak diubah)."},
    "gui_rvc_reset": {"en": "RVC settings reset to defaults. Pitch unchanged.",
                      "id": "Setelan RVC dikembalikan ke bawaan. Pitch tidak diubah."},
    "gui_forgot": {"en": "Memory deleted ({n} files).", "id": "Ingatan dihapus ({n} file)."},
    "gui_port_failed": {"en": "Control panel failed to open on port {port}: {err}. Set GUI_PORT=8001 in .env.",
                        "id": "GUI gagal dibuka di port {port}: {err}. Isi GUI_PORT=8001 di .env."},
    "gui_open": {"en": "Control panel: open {url} in your browser", "id": "Pengaturan: buka {url} di browser"},
    "need_env": {"en": "Fill these in .env first: {keys}", "id": "Isi dulu di file .env: {keys}"},
}


def bahasa():
    b = (os.getenv("BAHASA_UI") or "en").strip().lower()
    return b if b in ("en", "id") else "en"


def t(kunci, **isi):
    teks = T.get(kunci, {}).get(bahasa()) or T.get(kunci, {}).get("en") or kunci
    return teks.format(**isi) if isi else teks
