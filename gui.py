"""Halaman pengaturan di http://localhost:8000, berjalan di dalam bot.

Perubahan langsung berlaku tanpa menjalankan ulang bot (kecuali token Discord).
"""
import asyncio
import json
import os
import shutil
import time
import webbrowser

import aiohttp

from aiohttp import web

from bahasa import bahasa, t

SUARA_GOOGLE = [
    "Zephyr", "Puck", "Charon", "Kore", "Fenrir", "Leda", "Orus", "Aoede", "Callirrhoe",
    "Autonoe", "Enceladus", "Iapetus", "Umbriel", "Algieba", "Despina", "Erinome", "Algenib",
    "Rasalgethi", "Laomedeia", "Achernar", "Alnilam", "Schedar", "Gacrux", "Pulcherrima",
    "Achird", "Zubenelgenubi", "Vindemiatrix", "Sadachbia", "Sadaltager", "Sulafat",
]

# Bagian: (id, judul, keterangan, [bidang]). Bidang: (kunci .env, label, jenis, keterangan[, "penuh"])
# Jenis: teks, rahasia, suara, saklar, segmen:a,b,c, slider:min:max:langkah
SKEMA = [
    ("otak", "Otak", "Model yang memikirkan jawaban Megumi.", [
        ("LLM_MODEL", "Urutan model otak", "teks",
         "Dipisah koma, dicoba dari kiri. Tulis lokal untuk llama.cpp. Contoh: gemini-3.5-flash-lite,gemini-3.8-flash", "penuh"),
        ("SUHU", "Kreativitas", "slider:0:1.5:0.05",
         "Rendah = lebih patuh pada kepribadian dan konsisten. Tinggi = lebih bebas dan variatif."),
        ("PENGINGAT", "Pengingat kepribadian", "saklar",
         "Ingatkan kepribadian di setiap balasan supaya tidak keluar karakter."),
        ("LLM_KEY", "API key Gemini", "rahasia", "Dipakai untuk otak dan suara Gemini."),
        ("LLM_URL", "Alamat API Gemini", "teks", ""),
        ("LOKAL_URL", "Alamat llama.cpp server", "teks", "Bawaan http://localhost:8080/v1"),
    ]),
    ("karakter", "Karakter", "Siapa Megumi dan siapa kamu baginya.", [
        ("BOT_NAMA", "Nama bot", "teks", "Nama karakter bot. Bawaan Megumi."),
        ("PANGGILAN", "Panggilan untukmu", "teks", "Nama yang dipakai bot untuk memanggil pemilik, misalnya Alex."),
        ("PEMILIK_ID", "ID Discord pemilik", "teks", "Terisi otomatis saat !masuk pertama kali."),
    ]),
    ("percakapan", "Percakapan", "Seberapa alami alur ngobrolnya.", [
        ("STREAM_SUARA", "Ngomong per kalimat", "saklar",
         "Kalimat pertama langsung diucapkan sambil kalimat berikutnya dibuat. Lebih cepat, tapi memakai lebih banyak request suara."),
        ("BISA_DISELA", "Bisa disela", "saklar",
         "Berhenti bicara kalau kamu mulai ngomong. Pakai headset supaya suara bot tidak dianggap menyela."),
        ("SELA_DETIK", "Lama bicara untuk menyela", "slider:0.3:2:0.1",
         "Detik. Terlalu kecil = batuk atau suara kecil ikut menyela."),
        ("JEDA_SELESAI", "Jeda selesai bicara", "slider:0.4:2.5:0.1",
         "Detik diam sebelum ucapanmu dianggap selesai. Naikkan kalau kalimatmu sering terpotong."),
    ]),
    ("hidup", "Terasa hidup", "Hal-hal kecil yang membuat bot terasa seperti orang sungguhan.", [
        ("SPONTAN", "Respons spontan", "saklar",
         "Bilang \"hmm\", \"oh\", atau \"eh?\" sambil berpikir, supaya tidak ada jeda hening. Klipnya dibuat sekali lalu disimpan."),
        ("SPONTAN_PERSEN", "Seberapa sering", "slider:0:100:10", "Persen balasan yang diawali respons spontan."),
        ("SAPA_DETIK", "Memulai obrolan setelah hening", "slider:0:600:30",
         "Detik hening sebelum bot mengajak ngobrol duluan. 0 = mati. Sekali per masa hening."),
        ("AUTO_MASUK", "Masuk & keluar otomatis", "saklar",
         "Ikut masuk dan menyapa saat pemilik masuk voice channel, keluar saat semua orang pergi."),
        ("TAHU_WAKTU", "Tahu waktu", "saklar", "Tahu jam dan hari, misalnya \"udah malam lho\"."),
        ("BACA_NADA", "Membaca nada suara", "saklar",
         "Memperhatikan kalau kamu bicara lebih pelan, keras, cepat, atau lambat dari biasanya."),
        ("TAHU_AKTIVITAS", "Tahu aktivitas Discord", "saklar",
         "Tahu kamu sedang main game atau dengar Spotify. Perlu PRESENCE INTENT di Developer Portal dan restart bot.", "penuh"),
    ]),
    ("ingatan", "Ingatan", "Berapa banyak obrolan sebelumnya yang diingat Megumi.", [
        ("JUMLAH_INGATAN", "Jumlah chat diingat", "slider:10:200:10",
         "Pesan terakhir yang dikirim ke otak. Makin banyak, makin lambat dan makin cepat kena limit."),
        ("INGAT_SEMUA", "Ingat semua", "saklar",
         "Kirim seluruh riwayat. Model lokal tetap dipotong otomatis supaya muat."),
        ("RINGKAS_INGATAN", "Ringkasan jangka panjang", "saklar",
         "Obrolan yang sudah keluar dari jumlah di atas diringkas jadi catatan, jadi hal penting tetap diingat tanpa bikin lambat."),
    ]),
    ("suara", "Suara", "Sumber suara dicoba berurutan: Gemini gratis, OpenRouter, lalu cadangan.", [
        ("SUARA_GEMINI", "Suara Gemini", "suara", "Dipakai juga untuk OpenRouter dan Chirp."),
        ("TAWA_RVC", "Tawa & desah", "saklar",
         "Matikan supaya bot tidak tertawa atau mendesah sama sekali. Berguna kalau tawa terdengar aneh setelah RVC."),
        ("GAYA_OTAK", "Gaya dari otak", "saklar",
         "ON = intonasi digabung gaya per balasan. OFF = selalu persis intonasi di bawah."),
        ("INTONASI", "Intonasi", "teks",
         "Gaya bicara tetap, bahasa Inggris lebih akurat. Contoh: soft, calm, slightly sleepy, gentle. "
         "Berlaku di Gemini 3.8 dan OpenRouter.", "penuh"),
        ("MODEL_SUARA", "Model suara Gemini gratis", "teks", "Dipisah koma, dicoba berurutan.", "penuh"),
        ("OR_AKTIF", "Pakai OpenRouter", "saklar", "Matikan untuk hanya memakai suara gratis, tanpa menghapus key."),
        ("OR_KEY", "OpenRouter key", "rahasia", "Berbayar. Dipakai saat jatah gratis habis."),
        ("OR_MODEL", "Model OpenRouter", "teks", "Bawaan google/gemini-3.8-flash-lite-tts"),
        ("OR_VOICE", "Suara OpenRouter", "teks", "Samakan dengan Suara Gemini."),
        ("GCLOUD_KEY", "Google Cloud key (Chirp 3 HD)", "rahasia", "Opsional."),
        ("ELEVEN_KEY", "ElevenLabs key", "rahasia", "Opsional."),
        ("ELEVEN_VOICE", "ElevenLabs Voice ID", "teks", ""),
        ("SUARA_ID", "Cadangan Indonesia", "teks", "edge-tts, tanpa ekspresi."),
        ("SUARA", "Cadangan Jepang", "teks", "edge-tts, tanpa ekspresi."),
        ("SUARA_EN", "Cadangan Inggris", "teks", "edge-tts, tanpa ekspresi."),
        ("CADANGAN_LAJU", "Kecepatan cadangan", "slider:-50:50:5", "Persen. Negatif = lebih pelan."),
        ("CADANGAN_NADA", "Nada cadangan", "slider:-20:20:1", "Hz. Negatif = lebih rendah."),
    ]),
    ("rvc", "Voice changer", "Mengubah warna suara dengan model RVC.", [
        ("RVC_AKTIF", "RVC", "saklar", "Matikan tanpa menghapus path model."),
        ("RVC_MODEL", "File model (.pth)", "teks", "", "penuh"),
        ("RVC_INDEX", "File index (.index)", "teks", "", "penuh"),
        ("RVC_PITCH", "Pitch", "slider:-12:12:1", "0 = sama. -12 = satu oktaf lebih rendah."),
        ("RVC_INDEX_RATE", "Kemiripan", "slider:0:1:0.05", "Tinggi = makin mirip model, bisa kurang jelas."),
        ("RVC_PROTECT", "Perlindungan napas & konsonan", "slider:0:0.5:0.01", "Naikkan kalau huruf s/t atau napas terdengar serak."),
        ("RVC_RMS", "Ikuti volume asli", "slider:0:1:0.05", "0 = ikut naik-turun suara asli, 1 = rata."),
        ("RVC_FILTER", "Perhalus nada", "slider:0:7:1", "Naikkan kalau nada kadang pecah atau meloncat."),
        ("RVC_F0", "Metode baca nada", "segmen:rmvpe,rmvpe+,crepe,harvest,pm",
         "rmvpe cepat dan umumnya bagus. Coba rmvpe+ atau crepe kalau nada kadang aneh. harvest lebih lambat.", "penuh"),
    ]),
    ("optimasi", "Optimasi RVC", "Pengolahan tambahan supaya hasil RVC lebih stabil.", [
        ("RAPI_MASUK", "Rapikan sebelum RVC", "saklar", "Samakan volume, potong hening di awal dan akhir."),
        ("RAPI_KELUAR", "Rapikan hasil RVC", "saklar", "Samakan volume, fade halus tanpa bunyi klik."),
        ("PER_KALIMAT", "Proses per bagian", "saklar", "Suara panjang dipotong di jeda lalu diubah per bagian."),
        ("BANDINGKAN", "Tes A/B", "saklar", "Tes suara memutar tanpa RVC dulu, lalu dengan RVC."),
    ]),
    ("telinga", "Telinga", "Mengubah suaramu menjadi teks.", [
        ("BAHASA_DENGAR", "Bahasamu", "segmen:auto,id,ja,en", "Pilih bahasamu sendiri supaya tidak salah tebak."),
        ("ALAT_DENGAR", "Jalankan di", "segmen:cpu,cuda", "cuda = GPU, jauh lebih cepat."),
        ("MODEL_DENGAR", "Model", "segmen:tiny,base,small,medium,large-v3-turbo", "Ke kanan = lebih akurat, lebih berat.", "penuh"),
        ("TELITI_DENGAR", "Ketelitian", "segmen:1,2,3,4,5", "Tinggi = lebih teliti, sedikit lebih lambat."),
    ]),
    ("akses", "Akses & grup", "Siapa yang boleh memakai bot, dan mode ngobrol bareng teman.", [
        ("SIAPA_BOLEH", "Yang boleh !join", "segmen:everyone,owner,list",
         "everyone = semua orang, owner = hanya pemilik, list = pemilik dan daftar di bawah."),
        ("DAFTAR_IZIN", "Daftar ID yang diizinkan", "teks", "ID Discord dipisah koma.", "penuh"),
        ("MODE_GRUP", "Mode grup", "saklar",
         "Dengarkan semua orang di voice channel. Bot menjawab kalau namanya dipanggil. Ingatan dipakai bersama."),
        ("LANJUT_DETIK", "Lanjut tanpa memanggil", "slider:0:60:5",
         "Detik setelah bot menjawab, orang itu boleh lanjut tanpa menyebut nama."),
        ("NAMA_PANGGIL", "Nama panggilan bot", "teks",
         "Nama lain yang dianggap memanggil bot, dipisah koma. Contoh: megu, meg", "penuh"),
    ]),
    ("discord", "Discord", "Koneksi bot ke Discord.", [
        ("DISCORD_TOKEN", "Token bot", "rahasia", "Setelah diganti, bot perlu dijalankan ulang."),
    ]),
]
# Terjemahan Inggris untuk SKEMA (bawaan tampilan)
SKEMA_EN = {
    "hidup": ("Human touch", "Small things that make the bot feel like a real person."),
    "percakapan": ("Conversation", "How natural the conversation flow feels."),
    "akses": ("Access & group", "Who can use the bot, and chatting together with friends."),
    "otak": ("Brain", "The model that thinks up the bot's replies."),
    "karakter": ("Character", "Who the bot is, and who you are to it."),
    "ingatan": ("Memory", "How much of the past conversation the bot remembers."),
    "suara": ("Voice", "Voice sources are tried in order: free Gemini, OpenRouter, then backup."),
    "rvc": ("Voice changer", "Changes the voice color with an RVC model."),
    "optimasi": ("RVC optimization", "Extra processing to keep RVC output stable."),
    "telinga": ("Ears", "Turns your speech into text."),
    "discord": ("Discord", "The bot's Discord connection."),
}
BIDANG_EN = {
    "SPONTAN": ("Spontaneous reactions", "Says \"hmm\", \"oh\" or \"huh?\" while thinking, so there's no silent gap. Clips are made once and reused."),
    "SPONTAN_PERSEN": ("How often", "Percent of replies that start with a spontaneous reaction."),
    "SAPA_DETIK": ("Start talking after silence", "Seconds of silence before the bot starts a conversation. 0 = off. Once per silence."),
    "AUTO_MASUK": ("Auto join & leave", "Joins and says hi when the owner joins a voice channel, leaves when everyone is gone."),
    "TAHU_WAKTU": ("Knows the time", "Knows the time and day, like \"it's late, you know\"."),
    "BACA_NADA": ("Reads your tone", "Notices when you speak quieter, louder, faster or slower than usual."),
    "TAHU_AKTIVITAS": ("Knows your Discord activity", "Knows when you're playing a game or listening to Spotify. Needs PRESENCE INTENT in the Developer Portal and a bot restart."),
    "STREAM_SUARA": ("Speak sentence by sentence", "Speaks the first sentence right away while the next one is made. Faster, but uses more voice requests."),
    "BISA_DISELA": ("Can be interrupted", "Stops talking when you start speaking. Use headphones so the bot's own voice doesn't count as interrupting."),
    "SELA_DETIK": ("Speech needed to interrupt", "Seconds. Too low = coughs or small noises interrupt too."),
    "JEDA_SELESAI": ("End-of-speech pause", "Seconds of silence before your sentence counts as finished. Raise it if you get cut off."),
    "RINGKAS_INGATAN": ("Long-term summary", "Messages beyond the count above are summarized into notes, so important things are remembered without slowing down."),
    "RVC_F0": ("Pitch detection method", "rmvpe is fast and usually good. Try rmvpe+ or crepe if the pitch sometimes sounds off. harvest is slower."),
    "SIAPA_BOLEH": ("Who can !join", "everyone = anyone, owner = owner only, list = owner and the IDs below."),
    "DAFTAR_IZIN": ("Allowed IDs", "Discord IDs, comma separated."),
    "MODE_GRUP": ("Group mode", "Listens to everyone in the voice channel. The bot answers when its name is called. Shared memory."),
    "LANJUT_DETIK": ("Continue without calling", "Seconds after the bot answers when that person can keep talking without saying its name."),
    "NAMA_PANGGIL": ("Bot nicknames", "Other names that count as calling the bot, comma separated. Example: megu, meg"),
    "LLM_MODEL": ("Brain model order", "Comma separated, tried from the left. Use lokal for llama.cpp. Example: gemini-3.5-flash-lite,gemini-3.8-flash"),
    "SUHU": ("Creativity", "Low = follows the personality more closely and consistently. High = freer and more varied."),
    "PENGINGAT": ("Personality reminder", "Reminds the personality on every reply so the bot stays in character."),
    "LLM_KEY": ("Gemini API key", "Used for the Gemini brain and voice."),
    "LLM_URL": ("Gemini API address", ""),
    "LOKAL_URL": ("llama.cpp server address", "Default http://localhost:8080/v1"),
    "BOT_NAMA": ("Bot name", "The bot character's name. Default Megumi."),
    "PANGGILAN": ("What to call you", "The name the bot uses for its owner, for example Alex."),
    "PEMILIK_ID": ("Owner Discord ID", "Filled in automatically on the first !join."),
    "JUMLAH_INGATAN": ("Messages remembered", "Recent messages sent to the brain. More = slower and hits rate limits sooner."),
    "INGAT_SEMUA": ("Remember everything", "Send the whole history. Local models are still trimmed to fit."),
    "SUARA_GEMINI": ("Gemini voice", "Also used for OpenRouter and Chirp."),
    "GAYA_OTAK": ("Style from brain", "ON = intonation is combined with each reply's style. OFF = always exactly the intonation below."),
    "INTONASI": ("Intonation", "Fixed speaking style, English works best. Example: soft, calm, slightly sleepy, gentle. Applies to Gemini 3.8 and OpenRouter."),
    "MODEL_SUARA": ("Free Gemini voice models", "Comma separated, tried in order."),
    "OR_AKTIF": ("Use OpenRouter", "Turn off to use free voices only, without removing the key."),
    "OR_KEY": ("OpenRouter key", "Paid. Used when the free quota runs out."),
    "OR_MODEL": ("OpenRouter model", "Default google/gemini-3.8-flash-lite-tts"),
    "OR_VOICE": ("OpenRouter voice", "Match the Gemini voice."),
    "GCLOUD_KEY": ("Google Cloud key (Chirp 3 HD)", "Optional."),
    "ELEVEN_KEY": ("ElevenLabs key", "Optional."),
    "ELEVEN_VOICE": ("ElevenLabs Voice ID", ""),
    "SUARA_ID": ("Indonesian backup", "edge-tts, no expression."),
    "SUARA": ("Japanese backup", "edge-tts, no expression."),
    "SUARA_EN": ("English backup", "edge-tts, no expression."),
    "CADANGAN_LAJU": ("Backup speed", "Percent. Negative = slower."),
    "CADANGAN_NADA": ("Backup pitch", "Hz. Negative = lower."),
    "RVC_AKTIF": ("RVC", "Turn off without removing the model path."),
    "TAWA_RVC": ("Laughs & sighs", "Turn off so the bot never laughs or sighs. Useful if laughs sound strange after RVC."),
    "RVC_MODEL": ("Model file (.pth)", ""),
    "RVC_INDEX": ("Index file (.index)", ""),
    "RVC_PITCH": ("Pitch", "0 = same. -12 = one octave lower."),
    "RVC_INDEX_RATE": ("Similarity", "High = closer to the model, may be less clear."),
    "RVC_PROTECT": ("Breath & consonant protection", "Raise it if s/t sounds or breaths sound rough."),
    "RVC_RMS": ("Follow original volume", "0 = follows the original rise and fall, 1 = flat."),
    "RVC_FILTER": ("Pitch smoothing", "Raise it if the pitch sometimes cracks or jumps."),
    "RAPI_MASUK": ("Clean up before RVC", "Even out volume, trim silence at the start and end."),
    "RAPI_KELUAR": ("Clean up RVC output", "Even out volume, soft fades without clicks."),
    "PER_KALIMAT": ("Process in parts", "Long audio is split at pauses and converted part by part."),
    "BANDINGKAN": ("A/B test", "Voice test plays without RVC first, then with RVC."),
    "BAHASA_DENGAR": ("Your language", "Pick your own language so it doesn't guess wrong."),
    "ALAT_DENGAR": ("Run on", "cuda = GPU, much faster."),
    "MODEL_DENGAR": ("Model", "Further right = more accurate, heavier."),
    "TELITI_DENGAR": ("Accuracy", "Higher = more careful, slightly slower."),
    "DISCORD_TOKEN": ("Bot token", "After changing it, the bot needs a restart."),
}


def skema_tampil():
    if bahasa() != "en":
        return SKEMA
    hasil = []
    for id_, judul, ket, isi in SKEMA:
        j, k = SKEMA_EN.get(id_, (judul, ket))
        bidang = []
        for f in isi:
            lab, des = BIDANG_EN.get(f[0], (f[1], f[3]))
            bidang.append((f[0], lab, f[2], des) + tuple(f[4:]))
        hasil.append((id_, j, k, bidang))
    return hasil


RAHASIA = {f[0] for *_, isi in SKEMA for f in isi if f[2] == "rahasia"}
SEMUA = [f[0] for *_, isi in SKEMA for f in isi] + ["BAHASA_UI"]


def tulis_env(folder, perubahan):
    """Ubah baris di .env tanpa menyentuh baris lain."""
    jalur = folder / ".env"
    try:
        baris = jalur.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        baris = []
    sisa = dict(perubahan)
    for i, b in enumerate(baris):
        kunci = b.split("=", 1)[0].strip()
        if "=" in b and not b.lstrip().startswith("#") and kunci in sisa:
            baris[i] = f"{kunci}={sisa.pop(kunci)}"
    baris += [f"{k}={v}" for k, v in sisa.items()]
    jalur.write_text("\n".join(baris) + "\n", encoding="utf-8")


async def mulai(b):
    """b = modul bot."""
    sibuk = {"tugas": None}

    async def halaman(_):
        return web.Response(text=HTML, content_type="text/html", charset="utf-8")

    async def ambil(_):
        nilai = {k: ("" if k in RAHASIA else os.getenv(k, "")) for k in SEMUA}
        # Tampilkan nilai yang benar-benar dipakai (termasuk bawaan)
        nilai["SUARA_GEMINI"] = b.SUARA_GEMINI
        nilai["LLM_MODEL"] = ",".join(b.LLM_MODEL)
        nilai["LOKAL_URL"] = b.LOKAL_URL
        nilai["MODEL_SUARA"] = ",".join(b.MODEL_SUARA)
        nilai["OR_MODEL"], nilai["OR_VOICE"] = b.OR_MODEL, b.OR_VOICE
        nilai["SUARA"], nilai["SUARA_ID"], nilai["SUARA_EN"] = (
            b.SUARA["ja"], b.SUARA["id"], b.SUARA["en"])
        nilai["MODEL_DENGAR"] = b.MODEL_DENGAR
        nilai["BAHASA_DENGAR"] = b.BAHASA_DENGAR
        nilai["ALAT_DENGAR"] = b.ALAT_DENGAR
        nilai["TELITI_DENGAR"] = str(b.TELITI_DENGAR)
        nilai["RVC_PITCH"] = str(b.RVC_PITCH)
        nilai["RVC_INDEX_RATE"] = str(b.RVC_INDEX_RATE)
        nilai["RVC_PROTECT"], nilai["RVC_RMS"] = str(b.RVC_PROTECT), str(b.RVC_RMS)
        nilai["RVC_FILTER"] = str(b.RVC_FILTER)
        for k in ("RVC_AKTIF", "BANDINGKAN", "RAPI_MASUK", "RAPI_KELUAR", "PER_KALIMAT", "PENGINGAT"):
            nilai[k] = "ya" if getattr(b, k) else "tidak"
        nilai["SUHU"] = str(b.SUHU)
        for k in ("INGAT_SEMUA", "GAYA_OTAK"):
            nilai[k] = "ya" if getattr(b, k) else "tidak"
        nilai["JUMLAH_INGATAN"], nilai["INTONASI"] = str(b.JUMLAH_INGATAN), b.INTONASI
        nilai["CADANGAN_LAJU"], nilai["CADANGAN_NADA"] = str(b.CADANGAN_LAJU), str(b.CADANGAN_NADA)
        nilai["PANGGILAN"], nilai["PEMILIK_ID"] = b.PANGGILAN, b.PEMILIK_ID
        nilai["BOT_NAMA"] = b.BOT_NAMA
        jenis = {f[0]: f[2] for *_, isi in SKEMA for f in isi}
        for k, j in jenis.items():
            if k in RAHASIA or not hasattr(b, k) or k in ("SUARA", "SUARA_ID", "SUARA_EN"):
                continue
            v = getattr(b, k)
            if j == "saklar":
                nilai[k] = "ya" if v else "tidak"
            elif isinstance(v, list):
                nilai[k] = ",".join(v)
            else:
                nilai[k] = "" if v is None else (str(int(v)) if isinstance(v, float) and v.is_integer() and j.startswith("slider") and "." not in j else str(v))
        try:
            sifat = b.FILE_KEPRIBADIAN.read_text(encoding="utf-8-sig")
        except OSError:
            sifat = ""
        return web.json_response({
            "skema": skema_tampil(), "suara": SUARA_GOOGLE, "nilai": nilai,
            "bahasa": bahasa(),
            "rahasia": {k: bool(os.getenv(k, "").strip()) for k in RAHASIA},
            "kepribadian": sifat,
        })

    async def status(_):
        sekarang = time.monotonic()
        voice = [f"{vc.channel.guild.name} / {vc.channel.name}"
                 for vc in b.bot.voice_clients if vc.is_connected()]
        limit = [{"model": m, "menit": round((t - sekarang) / 60)}
                 for m, t in b.istirahat.items() if t > sekarang]
        proses = sibuk["tugas"] and not sibuk["tugas"].done()
        return web.json_response({
            "bot": str(b.bot.user) if b.bot.user else None,
            "voice": voice,
            "rvc": bool(b.rvc), "rvc_nyala": b.rvc_nyala(), "dengar": b.nama_whisper,
            "limit": limit, "sibuk": bool(proses),
            "log": list(b.catatan)[-120:],
        })

    async def simpan(req):
        data = await req.json()
        masuk = {k: str(v).replace("\r", "").replace("\n", " ").strip()
                 for k, v in (data.get("nilai") or {}).items() if k in SEMUA}
        # Rahasia yang dikosongkan berarti "jangan diubah"
        masuk = {k: v for k, v in masuk.items() if not (k in RAHASIA and not v)}
        lama = {"token": b.DISCORD_TOKEN, "rvc": b.RVC_MODEL, "dengar": (b.MODEL_DENGAR, b.ALAT_DENGAR)}
        for k, v in masuk.items():
            os.environ[k] = v
        tulis_env(b.FOLDER, masuk)
        if "kepribadian" in data:
            teks = str(data["kepribadian"]).replace("\r\n", "\n")
            b.FILE_KEPRIBADIAN.write_text(teks, encoding="utf-8")
        b.muat_pengaturan()
        cek_cache["t"] = 0  # cek sistem dihitung ulang
        b.print(t("gui_saved_log"))

        pesan = [t("gui_saved")]
        if b.DISCORD_TOKEN != lama["token"]:
            pesan.append(t("gui_token_changed"))

        async def berat():
            if (b.MODEL_DENGAR, b.ALAT_DENGAR) != lama["dengar"]:
                try:
                    await asyncio.to_thread(b.siapkan_whisper)
                except Exception as e:
                    b.print(t("ears_change_failed"), repr(e))
            hasil = await asyncio.to_thread(b.terapkan_rvc, lama["rvc"])
            b.print(hasil)

        perlu_berat = ((b.MODEL_DENGAR, b.ALAT_DENGAR) != lama["dengar"] or b.RVC_MODEL != lama["rvc"]
                       or (b.RVC_MODEL and b.rvc is None) or (not b.RVC_MODEL and b.rvc))
        if perlu_berat:
            pesan.append(t("gui_loading_models"))
        if not sibuk["tugas"] or sibuk["tugas"].done():
            sibuk["tugas"] = asyncio.create_task(berat())
        return web.json_response({"pesan": pesan})

    async def tes(req):
        data = await req.json()
        teks = str(data.get("teks", "")).strip()[:300]
        if not teks:
            return web.json_response({"pesan": t("gui_need_text")}, status=400)
        voice = next((vc for vc in b.bot.voice_clients if vc.is_connected()), None)
        if not voice:
            return web.json_response(
                {"pesan": t("gui_not_in_voice")}, status=400)
        bahasa, gaya, isi = b.pisah_bahasa(teks)
        gaya = str(data.get("gaya", "")).strip() or gaya
        async with b.kunci.setdefault(voice.guild.id, asyncio.Lock()):
            if b.BANDINGKAN and b.rvc_nyala():
                if not b.TAWA_RVC:
                    isi = b.tanpa_tanda(isi)
                    gaya = (gaya + ", " if gaya else "") + "no laughing, no sighing"
                asli = await b.buat_suara(isi, bahasa, b.gaya_akhir(gaya))
                ubah = asli + ".rvc"
                shutil.copyfile(asli, ubah)
                try:
                    b.print(t("gui_ab_1"))
                    await b.putar(voice, asli)
                    await asyncio.to_thread(b.ubah_suara, ubah)
                    await asyncio.sleep(0.6)
                    b.print(t("gui_ab_2"))
                    await b.putar(voice, ubah)
                finally:
                    for f in (asli, ubah):
                        try:
                            os.remove(f)
                        except OSError:
                            pass
                return web.json_response({"pesan": t("gui_ab_done")})
            nama = await b.suara_lengkap(isi, bahasa, gaya)
            try:
                await b.putar(voice, nama)
            finally:
                try:
                    os.remove(nama)
                except OSError:
                    pass
        return web.json_response({"pesan": t("gui_played")})

    async def reset_rvc(_):
        bawaan = {"RVC_INDEX_RATE": "0.5", "RVC_PROTECT": "0.33", "RVC_RMS": "0.25",
                  "RVC_FILTER": "3", "TAWA_RVC": "ya", "RAPI_MASUK": "ya",
                  "RAPI_KELUAR": "ya", "PER_KALIMAT": "ya"}
        for k, v in bawaan.items():
            os.environ[k] = v
        tulis_env(b.FOLDER, bawaan)
        b.muat_pengaturan()
        if b.rvc:
            await asyncio.to_thread(b.atur_rvc, b.rvc)
        b.print(t("gui_rvc_reset_log"))
        return web.json_response({"pesan": t("gui_rvc_reset")})

    biaya_cache = {"t": 0, "isi": None}

    async def biaya(_):
        isi = {"aktif": bool(b.OR_KEY), "balasan": b.OR_TERPAKAI}
        if b.OR_KEY:
            if time.monotonic() - biaya_cache["t"] > 60:
                try:
                    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as s:
                        async with s.get("https://openrouter.ai/api/v1/key",
                                         headers={"Authorization": f"Bearer {b.OR_KEY}"}) as r:
                            d = (await r.json()).get("data", {}) if r.status == 200 else {}
                    biaya_cache.update(t=time.monotonic(), isi={
                        "terpakai": d.get("usage"), "batas": d.get("limit"), "sisa": d.get("limit_remaining")})
                except Exception:
                    biaya_cache.update(t=time.monotonic(), isi=None)
            if biaya_cache["isi"]:
                isi.update(biaya_cache["isi"])
        return web.json_response(isi)

    def nama_kunci(kunci_):
        if kunci_.startswith("grup_"):
            g = b.bot.get_guild(int(kunci_[5:])) if kunci_[5:].isdigit() else None
            return f"Group: {g.name}" if g else kunci_
        u = b.bot.get_user(int(kunci_)) if kunci_.isdigit() else None
        return u.display_name if u else kunci_

    async def catatan_daftar(_):
        hasil = []
        for f in sorted(b.FOLDER_DATA.glob("notes_*.json")):
            kunci_ = f.stem[6:]
            hasil.append({"kunci": kunci_, "nama": nama_kunci(kunci_), "catatan": b.baca_catatan(kunci_)["catatan"]})
        return web.json_response(hasil)

    async def catatan_simpan(req):
        d = await req.json()
        kunci_ = str(d.get("kunci", ""))
        if not kunci_ or not all(c.isalnum() or c == "_" for c in kunci_):
            raise web.HTTPBadRequest()
        lama = b.baca_catatan(kunci_)
        lama["catatan"] = str(d.get("catatan", ""))[:4000]
        b.file_catatan(kunci_).write_text(json.dumps(lama, ensure_ascii=False, indent=1), encoding="utf-8")
        return web.json_response({"pesan": t("gui_notes_saved")})

    cek_cache = {"t": 0, "isi": None}

    async def cek_sistem(_):
        """Pemeriksaan setup: dipakai panel System check."""
        if time.monotonic() - cek_cache["t"] < 10 and cek_cache["isi"]:
            return web.json_response(cek_cache["isi"])

        def periksa():
            hasil = []
            hasil.append(("ffmpeg", bool(shutil.which("ffmpeg")), "ffmpeg"))
            try:
                import torch
                gpu = torch.cuda.is_available()
                hasil.append(("gpu", gpu, torch.cuda.get_device_name(0) if gpu else "CPU"))
            except Exception:
                hasil.append(("gpu", False, "torch"))
            hasil.append(("discord", bool(b.bot.user), str(b.bot.user or "-")))
            hasil.append(("gemini", bool(b.LLM_KEY), "LLM_KEY"))
            hasil.append(("personality", bool(b.FILE_KEPRIBADIAN.exists() and b.FILE_KEPRIBADIAN.read_text(
                encoding="utf-8-sig").strip()), "personality.txt"))
            if b.RVC_AKTIF and b.RVC_MODEL:
                hasil.append(("rvc_file", os.path.exists(b.RVC_MODEL), os.path.basename(b.RVC_MODEL)))
            if b.OR_KEY:
                hasil.append(("openrouter", b.OR_AKTIF, "OR_KEY"))
            return [{"kunci": k, "ok": ok, "detail": d} for k, ok, d in hasil]

        isi = await asyncio.to_thread(periksa)
        cek_cache.update(t=time.monotonic(), isi=isi)
        return web.json_response(isi)

    async def lupa(_):
        jumlah = 0
        for f in list(b.FOLDER_DATA.glob("chat_*.json")) + list(b.FOLDER_DATA.glob("notes_*.json")):
            f.unlink(missing_ok=True)
            jumlah += 1
        return web.json_response({"pesan": t("gui_forgot", n=jumlah)})

    app = web.Application()
    async def logo(_):
        # Logo kustom lokal: logo.png / logo.jpg di folder bot (tidak ikut git)
        for nama in ("logo.png", "logo.jpg", "logo.jpeg", "logo.webp"):
            f = b.FOLDER / nama
            if f.exists():
                return web.FileResponse(f, headers={"Cache-Control": "no-cache"})
        raise web.HTTPNotFound()

    app.router.add_get("/", halaman)
    app.router.add_get("/logo", logo)
    app.router.add_get("/api/pengaturan", ambil)
    app.router.add_post("/api/pengaturan", simpan)
    app.router.add_get("/api/status", status)
    app.router.add_post("/api/tes", tes)
    app.router.add_post("/api/lupa", lupa)
    app.router.add_post("/api/reset_rvc", reset_rvc)
    app.router.add_get("/api/biaya", biaya)
    app.router.add_get("/api/catatan", catatan_daftar)
    app.router.add_get("/api/cek", cek_sistem)
    app.router.add_post("/api/catatan", catatan_simpan)

    port = int(os.getenv("GUI_PORT", "8000") or 8000)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, "127.0.0.1", port).start()
    except OSError as e:
        b.print(t("gui_port_failed", port=port, err=e))
        return
    alamat = f"http://localhost:{port}"
    b.print(t("gui_open", url=alamat))
    try:
        webbrowser.open(alamat)
    except Exception:
        pass


HTML = r"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Megumi Whisper / Control Panel</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Space+Mono:wght@400;700&family=Work+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{--k:#000;--w:#fff;--sunk:#F0F0F0;--hov:#E8E8E8;--dis:#CCCCCC;--link:#0000FF;--ok:#008000;--warn:#FFA500;--err:#FF0000;
  --h:"Archivo Black",Impact,"Arial Black",sans-serif;--b:"Work Sans",system-ui,"Segoe UI",sans-serif;--m:"Space Mono",Consolas,monospace}
*{box-sizing:border-box;border-radius:0}
html{scroll-behavior:smooth;scroll-padding-top:96px}
body{margin:0;background:var(--w);color:var(--k);font:16px/1.6 var(--b)}
a{color:var(--link)}
/* ---------- kepala ---------- */
.kepala{position:sticky;top:0;z-index:20;background:var(--k);color:var(--w);display:flex;align-items:stretch;border-bottom:5px solid var(--k)}
.logo{display:flex;align-items:center;gap:16px;font:24px/1 var(--h);padding:16px 24px;letter-spacing:-.5px;border-right:3px solid var(--w);white-space:nowrap}
.logo img{width:52px;height:52px;object-fit:cover;border:3px solid var(--w);flex:none}
.logo small{display:block;font:12px/1.4 var(--m);letter-spacing:2px;margin-top:6px;opacity:1}
.indikator{display:flex;flex-wrap:wrap;gap:0;margin-left:auto}
.ind{border-left:3px solid var(--w);padding:14px 20px;min-width:150px}
.ind b{display:block;font:11px/1.2 var(--m);letter-spacing:2px;text-transform:uppercase}
.ind em{font-style:normal}
.ind span{display:block;font:15px/1.4 var(--b);font-weight:600;margin-top:4px;max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ind .titik{display:inline-block;width:10px;height:10px;margin-right:8px;background:var(--dis);vertical-align:1px}
.ind.on .titik{background:#2BD62B}.ind.warn .titik{background:var(--warn)}.ind.err .titik{background:var(--err)}
/* ---------- tata letak ---------- */
.rangka{display:grid;grid-template-columns:220px minmax(0,1fr) 380px;align-items:start;min-height:calc(100vh - 80px)}
nav{position:sticky;top:85px;border-right:3px solid var(--k);min-height:calc(100vh - 85px);padding:24px 0}
nav a{display:flex;gap:12px;padding:10px 24px;color:var(--k);text-decoration:none;font:600 15px/1.4 var(--b)}
nav a i{font:12px/1.6 var(--m);font-style:normal}
nav a:hover{text-decoration:underline}
nav a.aktif{background:var(--k);color:var(--w)}
main{padding:40px 40px 140px;min-width:0}
aside{position:sticky;top:85px;border-left:3px solid var(--k);min-height:calc(100vh - 85px);max-height:calc(100vh - 85px);overflow:auto}
/* ---------- bagian ---------- */
.bagian{border:3px solid var(--k);margin-bottom:40px;background:var(--w)}
.bagian>header{display:flex;align-items:baseline;gap:16px;padding:20px 24px;border-bottom:3px solid var(--k)}
.bagian>header i{font:13px var(--m);font-style:normal}
.bagian h2{font:32px/1.1 var(--h);margin:0;text-transform:uppercase}
.bagian>header p{margin:0 0 0 auto;font-size:14px;max-width:46%;text-align:right}
.isi{display:grid;grid-template-columns:1fr 1fr;gap:3px;background:var(--k)}
.bidang{padding:20px 24px;background:var(--w);min-width:0}
.bidang.penuh{grid-column:1/-1}
.bidang.ubah{background:#FFF7E6;box-shadow:inset 5px 0 0 var(--warn)}
label.judul{display:block;font:14px/1.3 var(--h);text-transform:uppercase;letter-spacing:.5px;margin-bottom:8px}
.bantu{font:12px/1.4 var(--b);margin-top:8px}
input[type=text],input[type=password],select,textarea{width:100%;background:var(--sunk);color:var(--k);border:3px solid var(--k);padding:10px 12px;font:15px/1.5 var(--m);appearance:none}
input[type=text]:hover,input[type=password]:hover,select:hover,textarea:hover{background:var(--hov)}
input[type=text]:focus,input[type=password]:focus,select:focus,textarea:focus{outline:none;border-width:5px;padding:8px 10px}
select{background-image:linear-gradient(45deg,transparent 50%,#000 50%),linear-gradient(135deg,#000 50%,transparent 50%);background-position:calc(100% - 20px) 50%,calc(100% - 14px) 50%;background-size:6px 6px;background-repeat:no-repeat;padding-right:36px}
textarea{min-height:420px;resize:vertical;font-size:14px}
/* saklar */
.saklar{display:flex;align-items:center;gap:14px;cursor:pointer;user-select:none}
.saklar input{position:absolute;opacity:0;width:1px;height:1px}
.saklar .rel{width:60px;height:32px;border:3px solid var(--k);background:var(--w);position:relative;flex:none}
.saklar .rel::after{content:"";position:absolute;top:3px;left:3px;width:20px;height:20px;background:var(--k);transition:left .12s}
.saklar input:checked+.rel{background:var(--k)}
.saklar input:checked+.rel::after{left:31px;background:var(--w)}
.saklar input:focus-visible+.rel{border-width:5px}
.saklar .teks{font:700 14px var(--m);letter-spacing:2px;min-width:36px}
/* segmen */
.segmen{display:flex;flex-wrap:wrap;border:3px solid var(--k);width:fit-content;max-width:100%}
.segmen button{background:var(--w);color:var(--k);border:0;border-right:3px solid var(--k);padding:8px 16px;font:700 13px var(--m);letter-spacing:1px;text-transform:uppercase;cursor:pointer}
.segmen button:last-child{border-right:0}
.segmen button:hover{background:var(--hov)}
.segmen button.pilih{background:var(--k);color:var(--w)}
/* slider */
.geser{display:flex;align-items:center;gap:16px}
input[type=range]{flex:1;appearance:none;height:28px;background:transparent;margin:0}
input[type=range]::-webkit-slider-runnable-track{height:6px;background:var(--k)}
input[type=range]::-moz-range-track{height:6px;background:var(--k)}
input[type=range]::-webkit-slider-thumb{appearance:none;width:22px;height:22px;margin-top:-8px;background:var(--w);border:3px solid var(--k)}
input[type=range]::-moz-range-thumb{width:16px;height:16px;background:var(--w);border:3px solid var(--k);border-radius:0}
input[type=range]:focus{outline:none}input[type=range]:focus::-webkit-slider-thumb{border-width:5px}
.nilai{font:700 15px var(--m);min-width:64px;text-align:center;border:3px solid var(--k);padding:4px 6px}
/* tombol */
.tbl{font:700 14px/1 var(--b);text-transform:uppercase;letter-spacing:2px;border:3px solid var(--k);padding:12px 24px;cursor:pointer;height:44px;white-space:nowrap}
.tbl.utama{background:var(--k);color:var(--w)}.tbl.utama:hover{background:var(--w);color:var(--k)}
.tbl.utama:active{border-width:5px}
.tbl.kedua{background:var(--w);color:var(--k)}.tbl.kedua:hover{background:var(--k);color:var(--w)}
.tbl.bahaya{background:var(--err);color:var(--w)}.tbl.bahaya:hover{background:var(--k);color:var(--err)}
.tbl:disabled{background:var(--sunk);color:#888;border-color:var(--dis);cursor:not-allowed}
.tbl.kecil{height:32px;padding:6px 16px;font-size:12px}
/* ringkasan */
.kartu4{display:grid;grid-template-columns:repeat(4,1fr)}
.kartu4>div{padding:20px 24px;border-right:3px solid var(--k)}
.kartu4>div:last-child{border-right:0}
.kartu4 b{display:block;font:11px var(--m);letter-spacing:2px;text-transform:uppercase}
.kartu4 strong{display:block;font:700 16px/1.35 var(--m);margin-top:10px;overflow-wrap:anywhere}
.kartu4 small{display:block;font:12px/1.4 var(--m);margin-top:6px}
.chip{display:inline-block;border:2px solid currentColor;padding:2px 10px;font:600 11px/1.6 var(--b);letter-spacing:1px;text-transform:uppercase;background:var(--w)}
.chip.ok{color:var(--ok)}.chip.warn{color:var(--warn)}.chip.err{color:var(--err)}.chip.def{color:var(--k)}
/* panel samping */
.panel{border-bottom:3px solid var(--k);padding:24px}
.panel h3{font:22px/1.1 var(--h);text-transform:uppercase;margin:0 0 16px}
.panel .baris{display:flex;gap:8px;margin-top:16px;flex-wrap:wrap}
.cek{border-top:3px solid var(--k);padding:16px 24px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
.cek>b{font:11px var(--m);letter-spacing:2px;text-transform:uppercase}
#cek{display:flex;gap:8px;flex-wrap:wrap}
.kartu2{display:grid;grid-template-columns:1fr 1fr;border:3px solid var(--k)}
.kartu2>div{padding:12px 14px}.kartu2>div:first-child{border-right:3px solid var(--k)}
.kartu2 b{display:block;font:11px var(--m);letter-spacing:2px;text-transform:uppercase}
.kartu2 strong{display:block;font:700 18px/1.3 var(--m);margin-top:6px}
.preset>div{display:grid;grid-template-columns:200px 1fr auto;gap:24px;align-items:center;padding:16px 24px;border-bottom:3px solid var(--k)}
.preset>div:last-child{border-bottom:0}
.preset strong{font:16px/1.2 var(--h);text-transform:uppercase}
.preset p{margin:0;font-size:14px;line-height:1.5}
@media (max-width:860px){.preset>div{grid-template-columns:1fr;gap:8px}}
#log{background:var(--k);color:var(--w);font:12px/1.55 var(--m);padding:12px;height:340px;overflow:auto;white-space:pre-wrap;word-break:break-word}
#limit .chip{margin:0 6px 6px 0}
/* bilah simpan */
.bilah{position:fixed;left:0;right:0;bottom:0;z-index:30;display:flex;align-items:center;gap:16px;padding:14px 24px;background:var(--w);border-top:5px solid var(--k);transform:translateY(110%);transition:transform .15s}
.bilah.tampil{transform:none}
.bilah strong{font:18px var(--h);text-transform:uppercase}
.bilah span{font:13px var(--m)}
.bilah .kanan{margin-left:auto;display:flex;gap:8px}
.segmen.gelap{border-color:var(--w);margin-top:6px}.segmen.gelap button{background:var(--k);color:var(--w);border-right-color:var(--w);padding:4px 12px}
.segmen.gelap button.pilih{background:var(--w);color:var(--k)}.segmen.gelap button:hover{background:#333}.segmen.gelap button.pilih:hover{background:var(--w)}
.ind.bhs{min-width:0}
#kabar{position:fixed;top:96px;left:50%;transform:translateX(-50%);z-index:40;background:var(--k);color:var(--w);font:13px/1.5 var(--m);padding:10px 16px;max-width:560px;display:none}
@media (max-width:1280px){.rangka{grid-template-columns:200px minmax(0,1fr)}aside{grid-column:1/-1;position:static;border-left:0;border-top:3px solid var(--k);max-height:none}}
@media (max-width:860px){.rangka{grid-template-columns:1fr}nav{display:none}main{padding:24px 16px 140px}.isi{grid-template-columns:1fr}.bidang{grid-column:1/-1}.kartu4{grid-template-columns:1fr 1fr}.kartu4>div{border-bottom:3px solid var(--k)}.bagian>header{flex-wrap:wrap}.bagian>header p{margin:0;max-width:none;text-align:left}.indikator{display:none}}
</style></head><body>
<div class="kepala">
  <div class="logo"><img id="logo-img" src="/logo" alt="" onerror="this.remove()"><div>MEGUMI WHISPER<small>CONTROL PANEL</small></div></div>
  <div class="indikator">
    <div class="ind" id="i-bot"><b>Bot</b><span><i class="titik"></i><em>…</em></span></div>
    <div class="ind" id="i-voice"><b>Voice</b><span><i class="titik"></i><em>-</em></span></div>
    <div class="ind" id="i-rvc"><b>RVC</b><span><i class="titik"></i><em>-</em></span></div>
    <div class="ind bhs"><b data-t="lang">Language</b><div class="segmen gelap" id="bhs">
      <button type="button" data-b="en">EN</button><button type="button" data-b="id">ID</button></div></div>
  </div>
</div>
<div class="rangka">
  <nav id="nav"></nav>
  <main id="utama">
    <section class="bagian" id="b-ringkasan">
      <header><i>00</i><h2 data-t="sum">Ringkasan</h2><p data-t="sum_d">Keadaan bot saat ini. Diperbarui tiap 2 detik.</p></header>
      <div class="kartu4">
        <div><b data-t="c_brain">Otak</b><strong id="r-otak">-</strong><small id="r-otak2"></small></div>
        <div><b data-t="c_voice">Suara</b><strong id="r-suara">-</strong><small id="r-suara2"></small></div>
        <div><b data-t="c_ears">Telinga</b><strong id="r-dengar">-</strong><small id="r-dengar2"></small></div>
        <div><b data-t="c_limit">Limit</b><strong id="r-limit">-</strong><small id="r-limit2"></small></div>
      </div>
      <div class="cek"><b data-t="check">System check</b><div id="cek"></div></div>
    </section>
    <div id="form"></div>
  </main>
  <aside>
    <div class="panel"><h3 data-t="test">Tes suara</h3>
      <label class="judul" for="tes-teks" data-t="sentence">Kalimat</label>
      <input type="text" id="tes-teks" value="">
      <label class="judul" for="tes-gaya" style="margin-top:16px" data-t="style">Gaya bicara</label>
      <input type="text" id="tes-gaya" placeholder="soft, calm, slow">
      <div class="bantu" data-t="test_d">Opsional, bahasa Inggris. Bot harus sudah !masuk. Memakai jatah suara.</div>
      <div class="baris"><button class="tbl utama" id="tes" data-t="play">Putar</button></div>
    </div>
    <div class="panel"><h3 data-t="limited">Model kena limit</h3><div id="limit"></div></div>
    <div class="panel" id="p-biaya"><h3>OpenRouter</h3>
      <div class="kartu2"><div><b data-t="or_used">Terpakai</b><strong id="o-pakai">-</strong></div>
        <div><b data-t="or_left">Sisa batas key</b><strong id="o-sisa">-</strong></div></div>
      <div class="bantu" id="o-balas"></div></div>
    <div class="panel"><h3>Log</h3><div id="log"></div></div>
    <div class="panel"><h3 data-t="memory">Ingatan</h3>
      <div class="bantu" style="margin:0 0 12px" data-t="memory_d">Menghapus semua riwayat obrolan dengan semua orang.</div>
      <button class="tbl bahaya" id="lupa" data-t="forget_all">Hapus semua ingatan</button></div>
  </aside>
</div>
<div class="bilah" id="bilah"><strong id="b-jml">0</strong><span data-t="unsaved">belum disimpan</span>
  <div class="kanan"><button class="tbl kedua" id="batal" data-t="cancel">Batal</button><button class="tbl utama" id="simpan" data-t="save">Simpan</button></div></div>
<div id="kabar"></div>
<script>
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
let data, awal = {}, bhs = "en";
const UI = {
  en: {lang: "Language", sum: "Overview", sum_d: "Current bot status. Updates every 2 seconds.", c_brain: "Brain", c_voice: "Voice",
    c_ears: "Ears", c_limit: "Limits", test: "Voice test", sentence: "Sentence", style: "Speaking style",
    test_d: "Optional, in English. The bot must have joined (!join). Uses voice quota.", play: "Play",
    limited: "Rate-limited models", none: "None", memory: "Memory", memory_d: "Deletes all chat history with everyone.",
    forget_all: "Delete all memory", unsaved: "unsaved", cancel: "Cancel", save: "Save", changes: n => n + (n === 1 ? " change" : " changes"),
    test_text: "Hmm, you look tired. Want to talk about it?", personality: "Personality",
    personality_d: "Write in plain words: traits, way of talking, example lines, limits. The clearer and more concrete, the more closely the bot follows it.",
    reset_title: "Defaults", reset_btn: "Reset RVC settings to defaults", reset_d: "Pitch and model path are not changed.",
    reset_confirm: "Reset RVC and optimization settings to defaults? Pitch and model path are not changed.",
    forget_confirm: "Delete all chat memory with everyone?", unused: "(not used)",
    secret_set: "•••••• saved, leave empty to keep", secret_empty: "not set", save_failed: "Failed to save: ", failed: "Failed: ",
    loading: "loading", connecting: "connecting", not_voice: "not in voice", off: "off", on: "on", disabled: "disabled",
    bot_off: "bot offline", no_reply: "no reply yet", sec: " s", paid: "paid", no_expr: "no expression", free: "free",
    resting: "models resting", all_ok: "all available", min: "min", presets: "Presets", check: "System check",
    ck_ffmpeg: "FFmpeg", ck_gpu: "GPU", ck_discord: "Discord", ck_gemini: "Gemini key", ck_personality: "Personality",
    ck_rvc_file: "RVC model file", ck_openrouter: "OpenRouter",
    ck_tip: {ffmpeg: "Install FFmpeg and restart.", gpu: "Running on CPU. Fine, just slower.", discord: "Not connected yet.",
      gemini: "Add your Gemini API key in Brain.", personality: "Write a personality in Character.",
      rvc_file: "Model file not found. Check the path in Voice changer.", openrouter: "Key set but turned off."},
    notes: "Long-term memory notes", notes_save: "Save notes", notes_none: "No notes yet",
    notes_d: "What the bot remembers about each person. Fix anything it got wrong. Notes appear after the chat grows past Messages remembered.",
    presets_d: "Fills in recommended settings. Review the orange fields, then Save. Keys, token, personality and model paths are never changed.",
    apply: "Apply", preset_done: n => `Preset "${n}" filled in. Review, then Save.`,
    or_used: "Used", or_left: "Key limit left", or_off: "Not set. Add an OpenRouter key in the Voice section.",
    or_replies: n => `${n} paid voice replies since the bot started.`, or_nolimit: "no limit"},
  id: {lang: "Bahasa", sum: "Ringkasan", sum_d: "Keadaan bot saat ini. Diperbarui tiap 2 detik.", c_brain: "Otak", c_voice: "Suara",
    c_ears: "Telinga", c_limit: "Limit", test: "Tes suara", sentence: "Kalimat", style: "Gaya bicara",
    test_d: "Opsional, bahasa Inggris. Bot harus sudah !masuk. Memakai jatah suara.", play: "Putar",
    limited: "Model kena limit", none: "Tidak ada", memory: "Ingatan", memory_d: "Menghapus semua riwayat obrolan dengan semua orang.",
    forget_all: "Hapus semua ingatan", unsaved: "belum disimpan", cancel: "Batal", save: "Simpan", changes: n => n + " perubahan",
    test_text: "Hmm, kamu kelihatan capek. Mau cerita?", personality: "Kepribadian",
    personality_d: "Tulis dengan bahasa biasa: sifat, cara bicara, contoh ucapan, batasan. Makin jelas dan konkret, makin patuh bot mengikutinya.",
    reset_title: "Setelan bawaan", reset_btn: "Kembalikan setelan RVC bawaan", reset_d: "Pitch dan path model tidak diubah.",
    reset_confirm: "Kembalikan setelan RVC dan optimasi ke bawaan? Pitch dan path model tidak diubah.",
    forget_confirm: "Hapus semua ingatan obrolan dengan semua orang?", unused: "(tidak dipakai)",
    secret_set: "•••••• tersimpan, kosongkan kalau tidak diganti", secret_empty: "belum diisi", save_failed: "Gagal menyimpan: ", failed: "Gagal: ",
    loading: "memuat", connecting: "menghubungkan", not_voice: "tidak di voice", off: "mati", on: "nyala", disabled: "dimatikan",
    bot_off: "bot mati", no_reply: "belum ada balasan", sec: " detik", paid: "berbayar", no_expr: "tanpa ekspresi", free: "gratis",
    resting: "model sedang istirahat", all_ok: "semua tersedia", min: "mnt", presets: "Preset", check: "Cek sistem",
    ck_ffmpeg: "FFmpeg", ck_gpu: "GPU", ck_discord: "Discord", ck_gemini: "Key Gemini", ck_personality: "Kepribadian",
    ck_rvc_file: "File model RVC", ck_openrouter: "OpenRouter",
    ck_tip: {ffmpeg: "Pasang FFmpeg lalu jalankan ulang.", gpu: "Jalan di CPU. Tetap bisa, cuma lebih lambat.", discord: "Belum tersambung.",
      gemini: "Isi API key Gemini di bagian Otak.", personality: "Tulis kepribadian di bagian Karakter.",
      rvc_file: "File model tidak ditemukan. Cek path di Voice changer.", openrouter: "Key ada tapi dimatikan."},
    notes: "Catatan ingatan jangka panjang", notes_save: "Simpan catatan", notes_none: "Belum ada catatan",
    notes_d: "Hal yang diingat bot tentang tiap orang. Betulkan kalau ada yang salah. Catatan muncul setelah obrolan melebihi Jumlah chat diingat.",
    presets_d: "Mengisi setelan yang disarankan. Cek kolom oranye, lalu Simpan. Key, token, kepribadian, dan path model tidak pernah diubah.",
    apply: "Pakai", preset_done: n => `Preset "${n}" terisi. Cek dulu, lalu Simpan.`,
    or_used: "Terpakai", or_left: "Sisa batas key", or_off: "Belum diisi. Tambahkan OpenRouter key di bagian Suara.",
    or_replies: n => `${n} balasan suara berbayar sejak bot dijalankan.`, or_nolimit: "tanpa batas"}
};
/* Preset hanya mengubah setelan perilaku. Key, token, kepribadian, dan path model tidak disentuh. */
const PRESET = {
  free: {SPONTAN: "ya", SPONTAN_PERSEN: "50", OR_AKTIF: "tidak", STREAM_SUARA: "tidak", LLM_MODEL: "gemini-3.5-flash-lite,gemini-3.8-flash,gemini-4-hydrogen",
    SUHU: "0.7", JUMLAH_INGATAN: "20", RINGKAS_INGATAN: "ya", MODEL_DENGAR: "small", TELITI_DENGAR: "3", JEDA_SELESAI: "0.8"},
  fast: {SPONTAN: "ya", SPONTAN_PERSEN: "80", OR_AKTIF: "ya", STREAM_SUARA: "ya", BISA_DISELA: "ya", LLM_MODEL: "gemini-3.5-flash-lite,gemini-3.8-flash",
    SUHU: "0.7", JUMLAH_INGATAN: "20", MODEL_DENGAR: "base", ALAT_DENGAR: "cuda", TELITI_DENGAR: "1", JEDA_SELESAI: "0.6",
    RVC_F0: "rmvpe", PER_KALIMAT: "tidak", RAPI_MASUK: "ya", RAPI_KELUAR: "ya"},
  balanced: {SPONTAN: "ya", SPONTAN_PERSEN: "70", OR_AKTIF: "ya", STREAM_SUARA: "ya", BISA_DISELA: "ya", SELA_DETIK: "0.6",
    LLM_MODEL: "gemini-3.5-flash-lite,gemini-3.8-flash,gemini-4-hydrogen", SUHU: "0.7", JUMLAH_INGATAN: "30",
    RINGKAS_INGATAN: "ya", MODEL_DENGAR: "small", ALAT_DENGAR: "cuda", TELITI_DENGAR: "3", JEDA_SELESAI: "0.8",
    RVC_F0: "rmvpe", RVC_FILTER: "3", PER_KALIMAT: "tidak", RAPI_MASUK: "ya", RAPI_KELUAR: "ya"},
  quality: {SPONTAN: "ya", SPONTAN_PERSEN: "60", OR_AKTIF: "ya", STREAM_SUARA: "ya", BISA_DISELA: "ya", LLM_MODEL: "gemini-3.8-flash,gemini-3.5-flash-lite,gemini-4-hydrogen",
    SUHU: "0.6", JUMLAH_INGATAN: "50", RINGKAS_INGATAN: "ya", MODEL_DENGAR: "medium", ALAT_DENGAR: "cuda",
    TELITI_DENGAR: "4", JEDA_SELESAI: "0.9", RVC_F0: "rmvpe+", RVC_FILTER: "5", PER_KALIMAT: "tidak",
    RAPI_MASUK: "ya", RAPI_KELUAR: "ya"},
  nogpu: {SPONTAN: "ya", SPONTAN_PERSEN: "70", STREAM_SUARA: "ya", LLM_MODEL: "gemini-3.5-flash-lite,gemini-3.8-flash,gemini-4-hydrogen", SUHU: "0.7",
    JUMLAH_INGATAN: "20", MODEL_DENGAR: "base", ALAT_DENGAR: "cpu", TELITI_DENGAR: "2", JEDA_SELESAI: "0.8", RVC_AKTIF: "tidak"},
};
const PRESET_TEKS = {
  en: {free: ["Free only", "No spending. Free Gemini voices, then the backup voice. Saves quota by not splitting sentences."],
    fast: ["Fast", "Shortest wait. Fastest brain and light ears on the GPU, starts talking sentence by sentence."],
    balanced: ["Balanced", "Recommended for most people. Good speed and quality with a GPU."],
    quality: ["Best quality", "Smarter brain, more accurate ears, steadier voice changer. A bit slower, needs a decent GPU."],
    nogpu: ["No GPU", "For laptops or PCs without an NVIDIA GPU. Ears on the CPU, voice changer off."]},
  id: {free: ["Gratis saja", "Tanpa biaya. Suara Gemini gratis lalu suara cadangan. Hemat jatah karena tidak dipecah per kalimat."],
    fast: ["Cepat", "Jeda paling singkat. Otak tercepat dan telinga ringan di GPU, mulai bicara per kalimat."],
    balanced: ["Seimbang", "Disarankan untuk kebanyakan orang. Kecepatan dan kualitas pas dengan GPU."],
    quality: ["Kualitas terbaik", "Otak lebih pintar, telinga lebih akurat, voice changer lebih stabil. Sedikit lebih lambat, butuh GPU yang lumayan."],
    nogpu: ["Tanpa GPU", "Untuk laptop atau PC tanpa GPU NVIDIA. Telinga di CPU, voice changer mati."]},
};
function terapkanPreset(nama) {
  let n = 0;
  for (const [k, v] of Object.entries(PRESET[nama])) { const c = kontrolSemua[k]; if (c && c.pasang) { c.pasang(v); n++; } }
  cek(); kabar(tr("preset_done", (PRESET_TEKS[bhs] || PRESET_TEKS.en)[nama][0]));
}
function bagianPreset(no) {
  const teks = PRESET_TEKS[bhs] || PRESET_TEKS.en;
  const grid = el("div", {className: "preset"}, Object.keys(PRESET).map(k => el("div", {},
    el("strong", {textContent: teks[k][0]}), el("p", {textContent: teks[k][1]}),
    el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("apply"), onclick: () => terapkanPreset(k)}))));
  return el("section", {className: "bagian", id: "b-preset"},
    el("header", {}, el("i", {textContent: String(no).padStart(2, "0")}), el("h2", {textContent: tr("presets")}),
      el("p", {textContent: tr("presets_d")})), grid);
}
const tr = (k, ...a) => { const v = (UI[bhs] || UI.en)[k]; return typeof v === "function" ? v(...a) : (v ?? k); };
function terapkanBahasa() {
  document.documentElement.lang = bhs;
  $$("[data-t]").forEach(e => e.textContent = tr(e.dataset.t));
  $$("#bhs button").forEach(b => b.className = b.dataset.b === bhs ? "pilih" : "");
  const t = $("#tes-teks"); if (!t.value || t.value === UI.en.test_text || t.value === UI.id.test_text) t.value = tr("test_text");
}
function el(tag, attr = {}, ...anak) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attr)) k === "data" ? Object.assign(e.dataset, v) : (e[k] = v);
  anak.flat().forEach(a => a != null && a !== "" && e.append(a)); return e;
}
function kabar(t) { const k = $("#kabar"); k.textContent = t; k.style.display = "block";
  clearTimeout(kabar.w); kabar.w = setTimeout(() => k.style.display = "none", 5000); }

/* ---- kontrol ---- */
function kontrol(kunci, jenis, nilai, id) {
  if (jenis === "saklar") {
    const c = el("input", {type: "checkbox", id, checked: nilai === "ya"});
    const t = el("span", {className: "teks", textContent: c.checked ? "ON" : "OFF"});
    c.onchange = () => { t.textContent = c.checked ? "ON" : "OFF"; cek(); };
    c.ambil = () => c.checked ? "ya" : "tidak";
    c.pasang = v => { c.checked = v === "ya"; t.textContent = c.checked ? "ON" : "OFF"; };
    return {node: el("label", {className: "saklar"}, c, el("span", {className: "rel"}), t), input: c};
  }
  if (jenis.startsWith("segmen:")) {
    const opsi = jenis.slice(7).split(","), w = el("div", {className: "segmen", role: "radiogroup"});
    let pilih = opsi.includes(nilai) ? nilai : opsi[0];
    opsi.forEach(o => { const b = el("button", {type: "button", textContent: o, className: o === pilih ? "pilih" : ""});
      b.setAttribute("role", "radio"); b.onclick = () => { pilih = o; [...w.children].forEach(x => x.className = x === b ? "pilih" : ""); cek(); };
      w.append(b); });
    w.ambil = () => pilih;
    w.pasang = v => { if (!opsi.includes(v)) return; pilih = v; [...w.children].forEach(x => x.className = x.textContent === v ? "pilih" : ""); };
    return {node: w, input: w};
  }
  if (jenis.startsWith("slider:")) {
    const [min, max, step] = jenis.slice(7).split(":");
    const r = el("input", {type: "range", id, min, max, step, value: nilai === "" ? 0 : nilai});
    const n = el("span", {className: "nilai", textContent: r.value});
    r.oninput = () => { n.textContent = r.value; cek(); }; r.ambil = () => r.value;
    r.pasang = v => { r.value = v; n.textContent = r.value; };
    return {node: el("div", {className: "geser"}, r, n), input: r};
  }
  if (jenis === "suara") {
    const s = el("select", {id}), daftar = [...data.suara];
    if (nilai && !daftar.includes(nilai)) daftar.unshift(nilai);
    s.append(el("option", {value: "", textContent: tr("unused")}));
    daftar.forEach(v => s.append(el("option", {value: v, textContent: v})));
    s.value = nilai; s.onchange = cek; s.ambil = () => s.value; s.pasang = v => { s.value = v; };
    return {node: s, input: s};
  }
  const i = el("input", {id, value: nilai, type: jenis === "rahasia" ? "password" : "text", autocomplete: "off", spellcheck: false});
  if (jenis === "rahasia") i.placeholder = data.rahasia[kunci] ? tr("secret_set") : tr("secret_empty");
  i.oninput = cek; i.ambil = () => i.value; i.pasang = v => { i.value = v; };
  return {node: i, input: i};
}
const kontrolSemua = {};
function bidang([kunci, label, jenis, ket, lebar]) {
  const id = "f-" + kunci, {node, input} = kontrol(kunci, jenis, data.nilai[kunci] ?? "", id);
  kontrolSemua[kunci] = input; awal[kunci] = input.ambil();
  const kotak = el("div", {className: "bidang" + (lebar === "penuh" ? " penuh" : ""), data: {kunci}},
    el("label", {className: "judul", htmlFor: id, textContent: label}), node, ket ? el("div", {className: "bantu", textContent: ket}) : "");
  return kotak;
}
function bagian(no, [id, judul, ket, isi], tambahan) {
  const grid = el("div", {className: "isi"}, isi.map(bidang));
  if (tambahan) tambahan(grid);
  let kiri = null;
  [...grid.children].forEach(c => {
    if (c.classList.contains("penuh")) { if (kiri) kiri.classList.add("penuh"); kiri = null; }
    else if (kiri) kiri = null; else kiri = c;
  });
  if (kiri) kiri.classList.add("penuh");
  return el("section", {className: "bagian", id: "b-" + id},
    el("header", {}, el("i", {textContent: String(no).padStart(2, "0")}), el("h2", {textContent: judul}), el("p", {textContent: ket})), grid);
}
async function muat() {
  data = await (await fetch("/api/pengaturan")).json(); awal = {}; bhs = data.bahasa || "en"; terapkanBahasa();
  const f = $("#form"); f.innerHTML = "";
  f.append(bagianPreset(1));
  data.skema.forEach((s, i) => f.append(bagian(i + 2, s, s[0] === "karakter" ? grid => {
    const t = el("textarea", {id: "kepribadian", spellcheck: false, value: data.kepribadian});
    t.oninput = cek; t.ambil = () => t.value; kontrolSemua.__kepribadian = t; awal.__kepribadian = t.value;
    grid.append(el("div", {className: "bidang penuh", data: {kunci: "__kepribadian"}},
      el("label", {className: "judul", htmlFor: "kepribadian", textContent: tr("personality")}), t,
      el("div", {className: "bantu", textContent: tr("personality_d")})));
  } : s[0] === "ingatan" ? grid => {
    const pilih = el("select", {id: "c-pilih"}), teks = el("textarea", {id: "c-teks", spellcheck: false});
    teks.style.minHeight = "200px";
    const simpanBtn = el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("notes_save")});
    grid.append(el("div", {className: "bidang penuh"}, el("label", {className: "judul", htmlFor: "c-pilih", textContent: tr("notes")}),
      pilih, el("div", {style: "height:12px"}), teks, el("div", {className: "baris", style: "margin-top:12px"}, simpanBtn),
      el("div", {className: "bantu", textContent: tr("notes_d")})));
    let daftar = [];
    const tampil = () => { const d = daftar.find(x => x.kunci === pilih.value); teks.value = d ? d.catatan : ""; };
    fetch("/api/catatan").then(r => r.json()).then(d => {
      daftar = d; pilih.innerHTML = "";
      if (!d.length) { pilih.append(el("option", {value: "", textContent: tr("notes_none")})); teks.disabled = true; simpanBtn.disabled = true; return; }
      d.forEach(x => pilih.append(el("option", {value: x.kunci, textContent: x.nama})));
      tampil();
    });
    pilih.onchange = tampil;
    simpanBtn.onclick = async () => {
      const h = await kirim("/api/catatan", {kunci: pilih.value, catatan: teks.value});
      const d = daftar.find(x => x.kunci === pilih.value); if (d) d.catatan = teks.value; kabar(h.pesan);
    };
  } : s[0] === "rvc" ? grid => grid.append(el("div", {className: "bidang penuh"},
      el("label", {className: "judul", textContent: tr("reset_title")}),
      el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("reset_btn"), onclick: resetRvc}),
      el("div", {className: "bantu", textContent: tr("reset_d")}))) : null)));
  const nav = $("#nav"); nav.innerHTML = "";
  [["ringkasan", tr("sum")], ["preset", tr("presets")], ...data.skema.map(s => [s[0], s[1]])].forEach(([id, j], i) =>
    nav.append(el("a", {href: "#b-" + id, data: {id}}, el("i", {textContent: String(i).padStart(2, "0")}), j)));
  cek(); amati();
}
function ubahan() {
  const n = {}; for (const [k, c] of Object.entries(kontrolSemua)) { const v = c.ambil(); if (v !== awal[k]) n[k] = v; } return n;
}
function cek() {
  const n = ubahan(), j = Object.keys(n).length;
  $$(".bidang[data-kunci]").forEach(b => b.classList.toggle("ubah", b.dataset.kunci in n));
  $("#b-jml").textContent = tr("changes", j); $("#bilah").classList.toggle("tampil", j > 0);
}
function amati() {
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) {
    const id = e.target.id.slice(2); $$("#nav a").forEach(a => a.classList.toggle("aktif", a.dataset.id === id)); } }),
    {rootMargin: "-90px 0px -60% 0px"});
  $$(".bagian").forEach(s => io.observe(s));
}
async function kirim(url, isi) {
  const r = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(isi || {})});
  return r.json();
}
$("#simpan").onclick = async () => {
  const n = ubahan(), kep = n.__kepribadian; delete n.__kepribadian;
  $("#simpan").disabled = true;
  try { const h = await kirim("/api/pengaturan", kep !== undefined ? {nilai: n, kepribadian: kep} : {nilai: n});
    kabar(h.pesan.join(" ")); await muat(); cekSistem(); }
  catch (e) { kabar(tr("save_failed") + e); }
  $("#simpan").disabled = false;
};
$("#batal").onclick = () => muat();
async function resetRvc() {
  if (!confirm(tr("reset_confirm"))) return;
  kabar((await kirim("/api/reset_rvc")).pesan); await muat();
}
$("#tes").onclick = async () => {
  $("#tes").disabled = true;
  try { kabar((await kirim("/api/tes", {teks: $("#tes-teks").value, gaya: $("#tes-gaya").value})).pesan); }
  catch (e) { kabar(tr("failed") + e); }
  $("#tes").disabled = false;
};
$("#lupa").onclick = async () => { if (confirm(tr("forget_confirm"))) kabar((await kirim("/api/lupa")).pesan); };
$$("#bhs button").forEach(b => b.onclick = async () => {
  if (b.dataset.b === bhs) return;
  await kirim("/api/pengaturan", {nilai: {BAHASA_UI: b.dataset.b}}); await muat(); status(); cekSistem();
});
window.addEventListener("beforeunload", e => { if (Object.keys(ubahan()).length) e.preventDefault(); });

function ind(id, teks, kelas) { const d = $(id); d.className = "ind " + (kelas || ""); d.querySelector("em").textContent = teks; }
async function status() {
  try {
    const s = await (await fetch("/api/status")).json();
    ind("#i-bot", s.bot ? s.bot.split("#")[0] : tr("connecting"), s.bot ? "on" : "warn");
    ind("#i-voice", s.voice[0] || tr("not_voice"), s.voice.length ? "on" : "");
    ind("#i-rvc", s.sibuk ? tr("loading") : s.rvc_nyala ? tr("on") : s.rvc ? tr("disabled") : tr("off"), s.sibuk ? "warn" : s.rvc_nyala ? "on" : "");
    const terakhir = k => [...s.log].reverse().find(l => l.includes(k)) || "";
    const baris = [...s.log].reverse().find(l => /otak dijawab|brain answered by/.test(l)) || "";
    const o = baris.match(/(?:dijawab|answered by) (\S+) \(([\d.]+)/);
    $("#r-otak").textContent = o ? o[1] : "-"; $("#r-otak2").textContent = o ? o[2] + tr("sec") : tr("no_reply");
    const su = ([...s.log].reverse().find(l => /sumber:|source:/.test(l)) || "").replace(/.*(?:sumber|source):\s*/, "");
    $("#r-suara").textContent = su ? su.split(" (")[0].replace(/^(cadangan|backup) /, "") : "-";
    $("#r-suara2").textContent = /berbayar|paid/.test(su) ? tr("paid") : /cadangan|backup/.test(su) ? tr("no_expr") : su ? tr("free") : tr("no_reply");
    $("#r-dengar").textContent = s.dengar ? s.dengar[0] : "-"; $("#r-dengar2").textContent = s.dengar ? s.dengar[1] : "";
    $("#r-limit").textContent = s.limit.length; $("#r-limit2").textContent = s.limit.length ? tr("resting") : tr("all_ok");
    const lim = $("#limit"); lim.innerHTML = "";
    if (!s.limit.length) lim.append(el("span", {className: "chip ok", textContent: tr("none")}));
    s.limit.forEach(l => lim.append(el("span", {className: "chip " + (l.menit > 10 ? "err" : "warn"), textContent: `${l.model} · ${l.menit} ${tr("min")}`})));
    const log = $("#log"), bawah = log.scrollTop + log.clientHeight >= log.scrollHeight - 5;
    log.textContent = s.log.join("\n"); if (bawah) log.scrollTop = log.scrollHeight;
  } catch (e) { ind("#i-bot", tr("bot_off"), "err"); }
}
async function cekSistem() {
  try {
    const d = await (await fetch("/api/cek")).json(), w = $("#cek"); w.innerHTML = "";
    d.forEach(c => { const s = el("span", {className: "chip " + (c.ok ? "ok" : c.kunci === "gpu" || c.kunci === "openrouter" ? "warn" : "err"),
      textContent: (c.ok ? "✓ " : c.kunci === "gpu" || c.kunci === "openrouter" ? "! " : "✕ ") + tr("ck_" + c.kunci)}); s.title = c.ok ? c.detail : (tr("ck_tip")[c.kunci] || c.detail); w.append(s); });
  } catch (e) {}
}
async function biaya() {
  try {
    const d = await (await fetch("/api/biaya")).json(), uang = v => v == null ? "-" : "$" + Number(v).toFixed(3);
    $("#o-pakai").textContent = d.aktif ? uang(d.terpakai) : "-";
    $("#o-sisa").textContent = d.aktif ? (d.batas == null && d.terpakai != null ? tr("or_nolimit") : uang(d.sisa)) : "-";
    $("#o-balas").textContent = d.aktif ? tr("or_replies", d.balasan) : tr("or_off");
  } catch (e) {}
}
muat(); status(); biaya(); cekSistem(); setInterval(status, 2000); setInterval(biaya, 30000); setInterval(cekSistem, 15000);
</script></body></html>
"""
