"""Halaman pengaturan di http://localhost:8000, berjalan di dalam bot.

Perubahan langsung berlaku tanpa menjalankan ulang bot (kecuali token Discord).
"""
import asyncio
import datetime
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
        ("GAYA_BAHASA", "Gaya bahasa", "segmen:baku,santai,gaul",
         "Santai = bahasa sehari-hari tidak baku (gak, udah, aja, banget, kok, sih). Gaul = ditambah slang (anjir, mager, gabut, baper). Kalau kepribadianmu jelas mengatur gaya bahasa, kepribadian yang menang.", "penuh"),
    ]),
    ("percakapan", "Percakapan", "Seberapa alami alur ngobrolnya.", [
        ("STREAM_SUARA", "Ngomong per kalimat", "saklar",
         "Kalimat pertama langsung diucapkan sambil kalimat berikutnya dibuat. Lebih cepat, tapi memakai lebih banyak request suara."),
        ("OTAK_MENGALIR", "Bicara sambil otak menulis", "saklar",
         "Kalimat pertama sudah diucapkan selagi otak masih menulis sisa jawabannya. Hemat 1–2 detik, apalagi untuk cerita panjang. Perlu Ngomong per kalimat ON."),
        ("BISA_DISELA", "Bisa disela", "saklar",
         "Berhenti bicara kalau kamu mulai ngomong. Pakai headset supaya suara bot tidak dianggap menyela."),
        ("SELA_DETIK", "Lama bicara untuk menyela", "slider:0.3:2:0.1",
         "Detik. Terlalu kecil = batuk atau suara kecil ikut menyela."),
        ("JEDA_SELESAI", "Jeda selesai bicara", "slider:0.4:2.5:0.1",
         "Detik diam sebelum ucapanmu dianggap selesai. Naikkan kalau kalimatmu sering terpotong."),
        ("JEDA_PINTAR", "Jeda pintar", "saklar",
         "Menjawab lebih cepat kalau kalimatmu jelas selesai (misalnya pertanyaan), dan menunggu lebih lama kalau kamu berhenti di tengah (\"terus...\", \"jadi...\"). Paling enak dengan telinga di GPU.", "penuh"),
    ]),
    ("hidup_reaksi", "Reaksi", "Bunyi-bunyi kecil seperti orang yang benar-benar mendengarkan.", [
        ("SPONTAN", "Respons spontan", "saklar",
         "Bilang \"hmm\" kalau kamu bertanya, \"ohh, gitu\" kalau kamu cerita, \"eh, serius?\" kalau kamu kaget. Klipnya dibuat sekali lalu disimpan."),
        ("SPONTAN_PERSEN", "Seberapa sering", "slider:0:100:10", "Persen balasan yang diawali respons spontan."),
        ("IKUT_TAWA", "Ikut ketawa", "saklar",
         "Kalau kamu ketawa, bot ikut ketawa kecil dulu sebelum menjawab. Perlu Tawa & desah ON di bagian Suara."),
        ("REAKSI_TINDAKAN", "Reaksi tindakan", "saklar",
         "Kalau kamu menyuapi, mengelus, mencolek, atau menggelitik dia lewat omongan, dia membalas dengan bunyi spontan (\"aaaa~ nyam\", \"ehehe~\", \"ih!\"), bukan narasi."),
        ("SAHUT", "Sahutan saat kamu bercerita", "saklar",
         "Waktu kamu cerita panjang lalu berhenti sebentar, bot nyeletuk pelan (\"iya...\", \"terus?\") tanpa memotong. Pakai headset."),
    ]),
    ("hidup_rasa", "Suasana & gaya bicara", "Bot punya perasaan sendiri dan menyesuaikan diri denganmu.", [
        ("MOOD", "Suasana hati", "saklar",
         "Agak ngantuk tengah malam, segar pagi hari, kadang lagi senang atau agak bete, dan agak ngambek kalau lama tidak diajak ngobrol. Ikut terdengar di suaranya."),
        ("IKUT_ENERGI", "Ikut energimu", "saklar",
         "Kalau kamu ngomong cepat dan semangat, suara bot ikut lebih hidup. Kalau kamu pelan dan lesu, bot ikut lembut. Perlu Membaca nada suara ON."),
        ("PERASAAN", "Perasaan yang berlanjut", "saklar",
         "Kalau dia ngambek, kesal, sedih, atau senang, perasaannya terbawa ke balasan berikutnya lalu reda pelan-pelan (ngambek sekitar 10–30 menit, senang beberapa jam). Minta maaf membuatnya lebih cepat luluh."),
        ("TIDAK_SEMPURNA", "Ngomong tidak terlalu sempurna", "saklar",
         "Sesekali ragu sebentar atau meralat satu kata di tengah kalimat, seperti orang sungguhan. Jarang (sekitar 1 dari 6 balasan), tidak pernah di awal jawaban, dan tidak dua kali berturut-turut."),
        ("HARI_SENDIRI", "Punya hari sendiri", "saklar",
         "Tiap hari dia punya kegiatan sendiri yang cocok dengan kepribadiannya (pagi kuliah, sore masak, dll). Kalau ditanya \"lagi ngapain?\" jawabannya konsisten seharian. Dikarang sekali sehari (1 permintaan otak)."),
    ]),
    ("hidup_belajar", "Belajar & berkembang", "Dia berubah pelan-pelan dari obrolan kalian, selalu dengan bukti.", [
        ("TUMBUH", "Kepribadian yang tumbuh", "saklar",
         "Dari obrolan kalian dia mempelajari kedekatan, panggilan, lelucon, topik favorit, dan aturan darimu. Setiap hal wajib punya kutipan asli sebagai bukti dan dicek dua kali. Dugaan baru berlaku setelah terbukti dua kali. Lihat dan hapus di halaman Ingatan."),
        ("KISAH_HIDUP", "Tentang dirinya sendiri", "saklar",
         "Kalau ditanya masa lalu, selera, atau pendapatnya dan belum ada jawabannya, dia mengarang yang cocok dengan kepribadiannya, lalu mencatatnya supaya selalu konsisten dari hari ke hari. Lihat dan edit di halaman Ingatan."),
    ]),
    ("hidup_perhatian", "Setelan perhatian", "Pengingat, janji, menanyakan kabar, tanggal penting, dan pesan yang dia kirim duluan.", [
        ("PENGINGAT_WAKTU", "Pengingat & janji", "saklar",
         "\"Ingetin aku jam 9 minum obat\" dan janjinya sendiri dicatat lalu ditepati, termasuk janji sebentar lagi (\"nanti aku panggil kalau udah mateng\"). Diucapkan kalau kamu di voice, ke channel yang sama kalau lewat chat, atau lewat DM."),
        ("TANYA_KABAR", "Menanyakan kabar", "saklar",
         "Rencana yang kamu ceritakan (\"besok aku ujian\") dicatat dengan kutipannya, lalu setelah lewat dia menanyakan kabarnya sekali: \"eh, gimana ujianmu kemarin?\". Perlu Kepribadian yang tumbuh ON."),
        ("TANGGAL_PENTING", "Ulang tahun & tanggal penting", "saklar",
         "Ulang tahun dan tanggal penting yang kamu sebut dicatat. Di hari itu dia mengucapkan selamat, atau kirim DM pagi hari kalau kamu belum muncul.", "penuh"),
        ("KANGEN", "Pesan kangen", "saklar",
         "Kalau pemilik lama tidak muncul, dia kirim satu DM singkat duluan. Paling banyak sekali per masa menghilang, tidak di jam tidur."),
        ("KANGEN_JAM", "Kirim kangen setelah (jam)", "slider:6:168:6", "Berapa jam tidak muncul sebelum dia kirim pesan kangen."),
    ]),
    ("hidup_malam", "Mode malam", "Suara lebih pelan dan lembut di jam tidur.", [
        ("MALAM", "Mode malam", "saklar", "Di jam yang diatur, suaranya lebih pelan, lembut, dan jawabannya lebih singkat."),
        ("MALAM_BISIK", "Bisik beneran", "saklar",
         "Berbisik sungguhan. Bisa terdengar aneh atau robot setelah lewat voice changer, jadi coba dulu."),
        ("MALAM_MULAI", "Mulai jam", "slider:18:23:1", "Mode malam mulai jam berapa."),
        ("MALAM_SELESAI", "Selesai jam", "slider:0:8:1", "Mode malam selesai jam berapa (pagi)."),
    ]),
    ("hidup_sadar", "Kesadaran", "Yang dia perhatikan darimu: waktu, aktivitas, nada suara, foto.", [
        ("TAHU_WAKTU", "Tahu waktu", "saklar",
         "Tahu jam dan hari (\"udah malam lho\"), dan tahu sudah berapa lama sejak terakhir ngobrol (\"udah tiga hari nggak muncul\")."),
        ("TAHU_AKTIVITAS", "Tahu aktivitas Discord", "saklar",
         "Tahu kamu sedang main game atau dengar Spotify, dan bisa mengomentari game yang baru kamu mulai. Perlu PRESENCE INTENT di Developer Portal dan restart bot."),
        ("BACA_NADA", "Membaca nada suara", "saklar",
         "Dari rekaman suaramu dia tahu kalau kamu bicara lebih pelan, keras, cepat, lambat, tinggi, rendah, datar, banyak jeda, atau sambil tertawa, dibanding kebiasaanmu sendiri. Dihitung di komputermu, gratis."),
        ("LIHAT_FOTO", "Bisa lihat foto", "saklar",
         "Kirim foto di channel obrolan atau DM, dia melihat dan mengomentarinya."),
    ]),
    ("hidup_datang", "Datang & pergi", "Kapan bot masuk, menyapa, dan pamit.", [
        ("AUTO_MASUK", "Masuk & keluar otomatis", "saklar",
         "Ikut masuk saat pemilik masuk voice channel, ikut pindah channel, keluar saat semua orang pergi."),
        ("SAPA_DATANG", "Menyapa saat masuk", "saklar",
         "Menyapa sesuai jaraknya: \"balik lagi?\" kalau baru pergi sebentar, \"ke mana aja sih...\" kalau sudah berhari-hari, suara ngantuk kalau masih pagi. Juga setelah !masuk."),
        ("SAPA_DETIK", "Memulai obrolan setelah hening", "slider:0:600:30",
         "Detik hening sebelum bot mengajak ngobrol duluan, selalu nyambung dengan obrolan terakhir (lagi makan: \"gimana, enak?\"). Caranya berganti-ganti: hangat, nyeletuk, cerita kecil, bergumam sendiri, atau iseng. Ditahan kalau kamu pamit sebentar atau dia punya janji yang belum ditepati. 0 = mati."),
        ("SAPA_KALI", "Berapa kali per hening", "slider:1:5:1",
         "Kalau kamu masih diam, bot mencoba lagi sampai sebanyak ini. Tiap ajakan berikutnya menunggu sedikit lebih lama."),
        ("PAMIT_OTOMATIS", "Pamit sendiri", "saklar",
         "Kalau kamu pamit (\"aku tidur dulu ya\"), bot membalas salam perpisahan lalu keluar dari voice sendiri. Tidak berlaku di mode grup.", "penuh"),
    ]),
    ("ingatan", "Setelan ingatan", "Berapa banyak obrolan sebelumnya yang diingat Megumi.", [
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
        ("OR_DULU", "Utamakan kecepatan", "saklar",
         "OpenRouter dipakai lebih dulu, sebelum suara Gemini gratis. Biasanya 1,5–2,5 detik per kalimat, sedangkan Gemini gratis bisa 6–9 detik. Berbayar, tapi murah."),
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
        ("MODEL_DENGAR", "Model", "segmen:tiny,base,small,medium,large-v3-turbo", "Ke kanan = lebih akurat, lebih berat. large-v3-turbo paling jarang salah dengar dan muat di GPU 6 GB.", "penuh"),
        ("TELITI_DENGAR", "Ketelitian", "segmen:1,2,3,4,5", "Tinggi = lebih teliti, sedikit lebih lambat."),
        ("DENGAR_GEMINI", "Gemini ikut mendengar", "saklar",
         "Rekaman suaramu ikut dikirim ke otak Gemini, jadi dia benar-benar mendengar nada, emosi, dan tawamu, dan salah dengar ikut terkoreksi. Sekitar 0,5–1 detik lebih lambat dan jatah lebih cepat habis."),
        ("TELINGA_PEKA", "Kepekaan mikrofon", "slider:1:10:1",
         "Rendah = hanya suara yang jelas dianggap omongan (napas, ketikan, dan suara latar diabaikan). "
         "Tinggi = suara pelan ikut didengar. Turunkan kalau bot terlalu sensitif, naikkan kalau suaramu sering tidak terdengar.", "penuh"),
    ]),
    ("akses", "Akses & grup", "Siapa yang boleh memakai bot, dan mode ngobrol bareng teman.", [
        ("SIAPA_BOLEH", "Yang boleh !join", "segmen:everyone,owner,list",
         "everyone = semua orang, owner = hanya pemilik, list = pemilik dan daftar di bawah."),
        ("DAFTAR_IZIN", "Daftar ID yang diizinkan", "teks", "ID Discord dipisah koma.", "penuh"),
        ("MODE_GRUP", "Mode grup", "saklar",
         "Dengarkan semua orang di voice channel. Bot menjawab kalau namanya dipanggil. Ingatan dipakai bersama."),
        ("LANJUT_DETIK", "Lanjut tanpa memanggil", "slider:0:60:5",
         "Detik setelah bot menjawab, orang itu boleh lanjut tanpa menyebut nama. Bot sendiri yang menilai apakah ucapannya untuk dia; kalau bukan, dia diam."),
        ("NAMA_PANGGIL", "Nama panggilan bot", "teks",
         "Nama lain yang dianggap memanggil bot, dipisah koma. Contoh: megu, meg", "penuh"),
    ]),
    ("discord", "Discord", "Koneksi bot ke Discord.", [
        ("DISCORD_TOKEN", "Token bot", "rahasia", "Setelah diganti, bot perlu dijalankan ulang."),
    ]),
]
# Terjemahan Inggris untuk SKEMA (bawaan tampilan)
SKEMA_EN = {
    "hidup_reaksi": ("Reactions", "Little sounds, like someone who is really listening."),
    "hidup_rasa": ("Mood & way of talking", "The bot has feelings of its own and adapts to you."),
    "hidup_sadar": ("Awareness", "What the bot notices about you: time, activity, your tone of voice, photos."),
    "hidup_belajar": ("Learning & growing", "It changes slowly from your conversations, always with proof."),
    "hidup_perhatian": ("Care settings", "Reminders, promises, asking how things went, important dates, and messages it sends first."),
    "hidup_malam": ("Night mode", "A quieter, softer voice at bedtime."),
    "hidup_datang": ("Coming & going", "When the bot joins, says hi, and says goodbye."),
    "percakapan": ("Conversation", "How natural the conversation flow feels."),
    "akses": ("Access & group", "Who can use the bot, and chatting together with friends."),
    "otak": ("Brain", "The model that thinks up the bot's replies."),
    "karakter": ("Character", "Who the bot is, and who you are to it."),
    "ingatan": ("Memory settings", "How much of the past conversation the bot remembers."),
    "suara": ("Voice", "Voice sources are tried in order: free Gemini, OpenRouter, then backup."),
    "rvc": ("Voice changer", "Changes the voice color with an RVC model."),
    "optimasi": ("RVC optimization", "Extra processing to keep RVC output stable."),
    "telinga": ("Ears", "Turns your speech into text."),
    "discord": ("Discord", "The bot's Discord connection."),
}
BIDANG_EN = {
    "SPONTAN": ("Spontaneous reactions", "Says \"hmm\" when you ask something, \"oh, I see\" when you tell a story, \"wait, really?\" when you're surprised. Clips are made once and reused."),
    "IKUT_TAWA": ("Laughs along", "When you laugh, the bot laughs a little before answering. Needs Laughs & sighs ON in Voice."),
    "REAKSI_TINDAKAN": ("Reacts to actions", "When you feed, pat, poke or tickle it in words, it answers with spontaneous sounds (\"aaah~ nom\", \"ehehe~\", \"hey!\"), not narration."),
    "TUMBUH": ("Growing personality", "From your conversations it learns your closeness, nicknames, inside jokes, favorite topics and your rules. Every item needs a real quote as proof and is checked twice. Guesses only count after a second proof. See and delete them on the Memory page."),
    "KISAH_HIDUP": ("About itself", "Asked about its past, tastes or opinions with nothing written yet, it makes up answers that fit its personality, then records them so they stay consistent day after day. See and edit them on the Memory page."),
    "SAHUT": ("Listening sounds", "When you tell a long story and pause briefly, the bot quietly says \"mm-hm\" or \"and then?\" without cutting in. Use headphones."),
    "MOOD": ("Mood", "A bit sleepy late at night, fresh in the morning, some days happy or a bit grumpy, and a little sulky if you haven't talked in a while. You can hear it in the voice."),
    "IKUT_ENERGI": ("Matches your energy", "Speak fast and excited and the bot sounds livelier. Speak slowly and tired and it gets softer. Needs Reads your tone ON."),
    "TIDAK_SEMPURNA": ("Imperfect speech", "Now and then hesitates or corrects one word mid-sentence, like a real person. Rare (about 1 in 6 replies), never at the start of a reply, never twice in a row."),
    "PERASAAN": ("Feelings that linger", "When it sulks, gets annoyed, sad or happy, the feeling carries into the next replies and fades slowly (sulking about 10-30 minutes, happiness a few hours). Saying sorry makes it soften sooner."),
    "HARI_SENDIRI": ("Its own day", "Every day it has its own activities that fit its personality (class in the morning, cooking in the evening...). Ask \"what are you doing?\" and the answer stays consistent all day. Planned once a day (1 brain request)."),
    "LIHAT_FOTO": ("Sees photos", "Send a photo in the chat channel or a DM and it looks at it and comments."),
    "SAPA_DATANG": ("Says hi when joining", "Greets based on how long you've been gone: \"back already?\" after a short break, \"where have you been...\" after days, sleepy in the morning. Also after !join."),
    "TANYA_KABAR": ("Asks how it went", "Plans you mention (\"I have an exam tomorrow\") are saved with the quote, and afterwards it asks once: \"hey, how did your exam go?\". Needs Growing personality ON."),
    "DENGAR_GEMINI": ("Gemini listens too", "Your voice recording is sent to the Gemini brain too, so it really hears your tone, emotion and laughter, and mishearings get corrected. About 0.5-1 s slower and uses quota faster."),
    "PAMIT_OTOMATIS": ("Says goodbye and leaves", "When you say goodbye (\"I'm off to bed\"), the bot says bye and leaves the voice channel on its own. Not in group mode."),
    "JEDA_PINTAR": ("Smart pause", "Answers sooner when your sentence is clearly finished (like a question), and waits longer when you stop mid-sentence (\"and then...\", \"so...\"). Works best with the ears on the GPU."),
    "SPONTAN_PERSEN": ("How often", "Percent of replies that start with a spontaneous reaction."),
    "SAPA_DETIK": ("Start talking after silence", "Seconds of silence before the bot starts talking, always tied to what you last talked about (eating: \"so, is it good?\"). The way varies: warm, a remark, a little story, muttering to itself, or teasing. Held back while you're away for a bit or it has a promise to keep. 0 = off."),
    "SAPA_KALI": ("Times per silence", "If you're still quiet, the bot tries again up to this many times. Each next try waits a bit longer."),
    "AUTO_MASUK": ("Auto join & leave", "Joins when the owner joins a voice channel, follows when they switch channels, leaves when everyone is gone."),
    "TAHU_WAKTU": ("Knows the time", "Knows the time and day (\"it's late, you know\"), and how long it's been since you last talked (\"haven't seen you in three days\")."),
    "BACA_NADA": ("Reads your tone", "From your voice it notices when you speak quieter, louder, faster, slower, higher, lower, flatter, with many pauses, or while laughing, compared with your own usual way. Computed on your PC, free."),
    "TAHU_AKTIVITAS": ("Knows your Discord activity", "Knows when you're playing a game or listening to Spotify, and can comment on a game you just started. Needs PRESENCE INTENT in the Developer Portal and a bot restart."),
    "STREAM_SUARA": ("Speak sentence by sentence", "Speaks the first sentence right away while the next one is made. Faster, but uses more voice requests."),
    "OTAK_MENGALIR": ("Speak while the brain writes", "Starts speaking the first sentence while the brain is still writing the rest. Saves 1-2 seconds, more on long stories. Needs Speak sentence by sentence ON."),
    "BISA_DISELA": ("Can be interrupted", "Stops talking when you start speaking. Use headphones so the bot's own voice doesn't count as interrupting."),
    "SELA_DETIK": ("Speech needed to interrupt", "Seconds. Too low = coughs or small noises interrupt too."),
    "JEDA_SELESAI": ("End-of-speech pause", "Seconds of silence before your sentence counts as finished. Raise it if you get cut off."),
    "RINGKAS_INGATAN": ("Long-term summary", "Messages beyond the count above are summarized into notes, so important things are remembered without slowing down."),
    "RVC_F0": ("Pitch detection method", "rmvpe is fast and usually good. Try rmvpe+ or crepe if the pitch sometimes sounds off. harvest is slower."),
    "SIAPA_BOLEH": ("Who can !join", "everyone = anyone, owner = owner only, list = owner and the IDs below."),
    "DAFTAR_IZIN": ("Allowed IDs", "Discord IDs, comma separated."),
    "MODE_GRUP": ("Group mode", "Listens to everyone in the voice channel. The bot answers when its name is called. Shared memory."),
    "LANJUT_DETIK": ("Continue without calling", "Seconds after the bot answers when that person can keep talking without saying its name. The bot judges whether it was meant for it, and stays quiet if not."),
    "NAMA_PANGGIL": ("Bot nicknames", "Other names that count as calling the bot, comma separated. Example: megu, meg"),
    "LLM_MODEL": ("Brain model order", "Comma separated, tried from the left. Use lokal for llama.cpp. Example: gemini-3.5-flash-lite,gemini-3.8-flash"),
    "SUHU": ("Creativity", "Low = follows the personality more closely and consistently. High = freer and more varied."),
    "PENGINGAT": ("Personality reminder", "Reminds the personality on every reply so the bot stays in character."),
    "LLM_KEY": ("Gemini API key", "Used for the Gemini brain and voice."),
    "LLM_URL": ("Gemini API address", ""),
    "LOKAL_URL": ("llama.cpp server address", "Default http://localhost:8080/v1"),
    "BOT_NAMA": ("Bot name", "The bot character's name. Default Megumi."),
    "GAYA_BAHASA": ("Language style", "Santai = everyday informal Indonesian (gak, udah, aja, banget, kok, sih). Gaul = plus slang (anjir, mager, gabut, baper). English and Japanese become casual too. If your personality clearly sets the language style, the personality wins."),
    "PENGINGAT_WAKTU": ("Reminders & promises", "\"Remind me at 9 to take my medicine\" and its own promises are saved and kept, including short ones (\"I'll call you when it's ready\"). Spoken if you're in voice, sent to the same channel if you're chatting, or as a DM."),
    "TANGGAL_PENTING": ("Birthdays & important dates", "Birthdays and important dates you mention are saved. On the day it congratulates you, or sends a DM in the morning if you haven't shown up."),
    "KANGEN": ("Missing you", "If the owner hasn't shown up for a while, it sends one short DM first. At most once per absence, never at night."),
    "KANGEN_JAM": ("Send after (hours)", "How many hours of absence before it sends a 'missing you' message."),
    "MALAM": ("Night mode", "During the set hours its voice is quieter and softer, and replies are shorter."),
    "MALAM_BISIK": ("Real whisper", "Actually whispers. Can sound odd or robotic through the voice changer, so try it first."),
    "MALAM_MULAI": ("Starts at", "Hour night mode starts."),
    "MALAM_SELESAI": ("Ends at", "Hour night mode ends (morning)."),
    "PANGGILAN": ("What to call you", "The name the bot uses for its owner, for example Alex."),
    "PEMILIK_ID": ("Owner Discord ID", "Filled in automatically on the first !join."),
    "JUMLAH_INGATAN": ("Messages remembered", "Recent messages sent to the brain. More = slower and hits rate limits sooner."),
    "INGAT_SEMUA": ("Remember everything", "Send the whole history. Local models are still trimmed to fit."),
    "SUARA_GEMINI": ("Gemini voice", "Also used for OpenRouter and Chirp."),
    "GAYA_OTAK": ("Style from brain", "ON = intonation is combined with each reply's style. OFF = always exactly the intonation below."),
    "INTONASI": ("Intonation", "Fixed speaking style, English works best. Example: soft, calm, slightly sleepy, gentle. Applies to Gemini 3.8 and OpenRouter."),
    "MODEL_SUARA": ("Free Gemini voice models", "Comma separated, tried in order."),
    "OR_AKTIF": ("Use OpenRouter", "Turn off to use free voices only, without removing the key."),
    "OR_DULU": ("Prefer speed", "Use OpenRouter first, before the free Gemini voices. Usually 1.5-2.5 s per sentence, while free Gemini can take 6-9 s. Paid, but cheap."),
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
    "MODEL_DENGAR": ("Model", "Further right = more accurate, heavier. large-v3-turbo mishears the least and fits a 6 GB GPU."),
    "TELITI_DENGAR": ("Accuracy", "Higher = more careful, slightly slower."),
    "TELINGA_PEKA": ("Mic sensitivity", "Low = only clear speech counts (breathing, typing and background noise are ignored). High = quiet speech is heard too. Lower it if the bot is too sensitive, raise it if your voice is often missed."),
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
            "limit": limit, "sibuk": bool(proses), "belajar": b.versi_belajar["n"],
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

    def daftar_orang():
        kunci_set = {f.stem[5:] for f in b.FOLDER_DATA.glob("chat_*.json")}
        kunci_set |= {f.stem[6:] for f in b.FOLDER_DATA.glob("notes_*.json")}
        kunci_set |= {f.stem[7:] for f in b.FOLDER_DATA.glob("growth_*.json") if not f.stem.startswith("growth_blocked_")}
        return sorted(k for k in kunci_set if k and all(c.isalnum() or c == "_" for c in k))

    def kunci_sah(kunci_):
        kunci_ = str(kunci_ or "")
        if not kunci_ or not all(c.isalnum() or c == "_" for c in kunci_):
            raise web.HTTPBadRequest()
        return kunci_

    async def catatan_daftar(_):
        hasil = []
        for kunci_ in daftar_orang():
            hasil.append({"kunci": kunci_, "nama": nama_kunci(kunci_), "catatan": b.baca_catatan(kunci_)["catatan"],
                          "pesan": len(b.baca_ingatan(kunci_))})
        return web.json_response(hasil)

    async def proses_sekarang(req):
        """Tombol Ringkas & refleksi sekarang: perbarui catatan, perkembangan, dan kisah hidup."""
        kunci_ = kunci_sah((await req.json()).get("kunci"))
        riwayat = b.baca_ingatan(kunci_)
        if not riwayat:
            return web.json_response({"pesan": t("gui_process_empty")})
        catatan = b.baca_catatan(kunci_)
        sampai = min(catatan["sampai"], len(riwayat))
        potongan = riwayat[sampai:] if len(riwayat) - sampai >= 2 else riwayat[-60:]
        ok = await b.perbarui_catatan(kunci_, potongan[-120:], len(riwayat))
        perubahan = []
        if b.TUMBUH or b.KISAH_HIDUP:
            perubahan = await b.refleksi(kunci_, riwayat[-40:], len(riwayat), len(riwayat), tunggu=True) or []
        return web.json_response({"pesan": t("gui_processed", notes=t("gui_yes") if ok else t("gui_no"),
                                             n=len(perubahan)),
                                  "catatan": b.baca_catatan(kunci_)["catatan"], "perubahan": perubahan})

    async def kisah_ambil(_):
        return web.json_response(b.baca_kisah()["kisah"])

    async def kisah_simpan(req):
        """Kisah hidup ditulis ulang dari teks (satu baris = satu hal). Bukti baris lama tetap disimpan."""
        teks = str((await req.json()).get("teks", ""))[:20000]
        lama = {b._norm(k["isi"]): k for k in b.baca_kisah()["kisah"]}
        baru = []
        for baris in teks.splitlines():
            isi = baris.strip().lstrip("-• ").strip()
            if not isi:
                continue
            baru.append(lama.get(b._norm(isi)) or {"isi": isi[:300], "kutipan": "", "tanggal":
                                                   time.strftime("%Y-%m-%d"), "dari": "manual"})
        b._tulis_json(b.file_kisah(), {"kisah": baru})
        return web.json_response({"pesan": t("gui_story_saved", n=len(baru))})

    async def tumbuh_ambil(req):
        kunci_ = kunci_sah(req.query.get("kunci"))
        d = b.baca_tumbuh(kunci_)
        for p in d["poin"]:
            p["aktif"] = b.poin_aktif(p)
        return web.json_response({"data": d, "blokir": b.baca_blokir(kunci_), "orang": [
            {"kunci": k, "nama": nama_kunci(k)} for k in daftar_orang()]})

    async def tumbuh_ubah(req):
        q = await req.json()
        kunci_ = kunci_sah(q.get("kunci"))
        d, blokir, aksi = b.baca_tumbuh(kunci_), b.baca_blokir(kunci_), q.get("aksi")
        if aksi == "hapus":  # hapus poin dan jangan pernah dipelajari lagi
            p = next((p for p in d["poin"] if p["id"] == q.get("id")), None)
            if p:
                d["poin"].remove(p)
                blokir.append(p["isi"])
        elif aksi == "pasti":
            for p in d["poin"]:
                if p["id"] == q.get("id"):
                    p["kepastian"] = "pasti"
        elif aksi == "kedekatan":
            d["kedekatan"] = max(1, min(5, int(q.get("nilai", 2))))
        elif aksi == "hapus_contoh":
            i = int(q.get("i", -1))
            if 0 <= i < len(d["contoh"]):
                d["contoh"].pop(i)
        elif aksi == "buka_blokir":
            i = int(q.get("i", -1))
            if 0 <= i < len(blokir):
                blokir.pop(i)
        elif aksi == "kunci":
            d["kunci_kedekatan"] = not d.get("kunci_kedekatan")
        elif aksi == "reset":
            d = {"sampai": d["sampai"]}
        else:
            raise web.HTTPBadRequest()
        b._tulis_json(b.file_tumbuh(kunci_), d)
        b._tulis_json(b.file_blokir(kunci_), blokir)
        b.tandai_belajar()
        return web.json_response({"pesan": t("gui_growth_saved")})

    async def statistik(req):
        return web.json_response(b.statistik(kunci_sah(req.query.get("kunci"))))

    async def belajar_mulai(req):
        kunci_ = kunci_sah((await req.json()).get("kunci"))
        if not b.baca_ingatan(kunci_):
            return web.json_response({"pesan": t("gui_process_empty")})
        asyncio.create_task(b.pelajari_semua(kunci_))
        return web.json_response({"pesan": t("gui_learn_started")})

    async def belajar_progres(req):
        return web.json_response(b.progres_belajar.get(kunci_sah(req.query.get("kunci")), {}))

    def ke_angka(x):
        return int(x) if str(x).isdigit() else x

    async def pengingat_ambil(_):
        daftar = b._baca_json(b.file_pengingat(), [])
        for r in daftar:
            r["nama"] = nama_kunci(str(r["user_id"]))
        return web.json_response(sorted(daftar, key=lambda r: (r.get("selesai", False), r["waktu"])))

    async def pengingat_ubah(req):
        q = await req.json()
        daftar = b._baca_json(b.file_pengingat(), [])
        if q.get("aksi") == "hapus":
            daftar = [r for r in daftar if r["id"] != q.get("id")]
        elif q.get("aksi") == "tambah":
            uid = ke_angka(kunci_sah(q.get("user_id")))
            if not b.tambah_pengingat(uid, str(q.get("waktu", "")).replace("T", " "), str(q.get("isi", "")).strip()):
                return web.json_response({"pesan": t("gui_reminder_bad")})
            daftar = b._baca_json(b.file_pengingat(), [])
        b._tulis_json(b.file_pengingat(), daftar)
        b.tandai_belajar()
        return web.json_response({"pesan": t("gui_saved_short")})

    async def tanggal_ambil(_):
        daftar = b._baca_json(b.file_tanggal(), [])
        for x in daftar:
            x["nama"] = nama_kunci(str(x["user_id"]))
        return web.json_response(sorted(daftar, key=lambda x: x["tgl"]))

    async def tanggal_ubah(req):
        q = await req.json()
        if q.get("aksi") == "hapus":
            b._tulis_json(b.file_tanggal(), [x for x in b._baca_json(b.file_tanggal(), []) if x["id"] != q.get("id")])
        elif q.get("aksi") == "tambah":
            uid = ke_angka(kunci_sah(q.get("user_id")))
            if not b.tambah_tanggal(uid, str(q.get("tgl", "")), str(q.get("isi", "")).strip()):
                return web.json_response({"pesan": t("gui_date_bad")})
        b.tandai_belajar()
        return web.json_response({"pesan": t("gui_saved_short")})

    def orang_utama(diminta=""):
        """Orang yang ditampilkan di dashboard: yang diminta, pemilik, atau yang terakhir ngobrol."""
        orang = daftar_orang()
        if diminta in orang:
            return diminta, orang
        pemilik = str(b.PEMILIK_ID or "")
        if pemilik in orang:
            return pemilik, orang
        terakhir = b.baca_terakhir()
        return (max(orang, key=lambda k: max(terakhir.get(k, 0), terakhir.get("u" + k, 0))) if orang else ""), orang

    async def ringkas(req):
        """Dashboard: hubungan, perasaan, yang akan datang, dan harinya bot."""
        kunci_, orang = orang_utama(req.query.get("kunci", ""))
        hasil = {"kunci": kunci_, "orang": [{"kunci": k, "nama": nama_kunci(k)} for k in orang], "bot": b.BOT_NAMA,
                 "pengingat": [], "rencana": [], "tanggal": None, "perasaan": None, "hari": None}
        sekarang = time.time()
        if kunci_:
            d = b.baca_tumbuh(kunci_)
            hasil["statistik"] = b.statistik(kunci_)
            hasil["kedekatan"] = d["kedekatan"]
            aktif = [p for p in d["poin"] if b.poin_aktif(p)]
            hasil["poin"] = [{"isi": p["isi"], "jenis": p["jenis"], "pasti": p.get("kepastian") == "pasti"}
                             for p in sorted(aktif, key=lambda p: p.get("diubah", ""), reverse=True)[:3]]
            r = b._baca_json(b.file_perasaan(), {}).get(kunci_)
            if b.PERASAAN and r and b._rasa_sekarang(r) > 0:
                hasil["perasaan"] = {"rasa": r["rasa"], "sejak": r["sejak"], "alasan": r.get("alasan", ""),
                                     "kuat": round(b._rasa_sekarang(r), 2)}
            hasil["rencana"] = [x for x in d.get("rencana", []) if x.get("status") == "menunggu"][:5]
            hasil["pengingat"] = sorted([x for x in b._baca_json(b.file_pengingat(), [])
                                         if not x.get("selesai") and str(x["user_id"]) == kunci_],
                                        key=lambda x: x["waktu"])[:4]
            hari_ini = datetime.date.today()
            berikut = []
            for x in b._baca_json(b.file_tanggal(), []):
                if str(x["user_id"]) != kunci_:
                    continue
                bulan, tgl = (int(v) for v in x["tgl"].split("-"))
                for th in (hari_ini.year, hari_ini.year + 1):
                    try:
                        kapan = datetime.date(th, bulan, tgl)
                    except ValueError:
                        continue
                    if kapan >= hari_ini:
                        berikut.append({"isi": x["isi"], "tgl": x["tgl"], "hari": (kapan - hari_ini).days})
                        break
            hasil["tanggal"] = min(berikut, key=lambda x: x["hari"]) if berikut else None
        hari = b._baca_json(b.file_hari(), {})
        if b.HARI_SENDIRI and hari.get("tgl") == b.tanggal_hari().isoformat():
            hasil["hari"] = {"jadwal": hari["jadwal"], "jam": datetime.datetime.now().strftime("%H:%M")}
        hasil["waktu"] = sekarang
        return web.json_response(hasil)

    async def rencana_ambil(_):
        hasil = []
        for k in daftar_orang():
            for x in b.baca_tumbuh(k).get("rencana", []):
                hasil.append({**x, "kunci": k, "nama": nama_kunci(k)})
        urut = {"menunggu": 0, "ditanya": 1, "lewat": 2}
        return web.json_response(sorted(hasil, key=lambda x: (urut.get(x.get("status"), 3), x["tgl"])))

    async def rencana_ubah(req):
        q = await req.json()
        kunci_ = kunci_sah(q.get("kunci"))
        d = b.baca_tumbuh(kunci_)
        if q.get("aksi") == "hapus":
            d["rencana"] = [x for x in d.get("rencana", []) if x["id"] != q.get("id")]
        elif q.get("aksi") == "selesai":
            for x in d.get("rencana", []):
                if x["id"] == q.get("id"):
                    x["status"] = "lewat"
        else:
            raise web.HTTPBadRequest()
        b._tulis_json(b.file_tumbuh(kunci_), d)
        b.tandai_belajar()
        return web.json_response({"pesan": t("gui_saved_short")})

    async def ekspor(_):
        return web.Response(body=b.ekspor_jsonl().encode("utf-8"), content_type="application/jsonl",
                            headers={"Content-Disposition": 'attachment; filename="megumi-whisper-chats.jsonl"'})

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
        for f in (list(b.FOLDER_DATA.glob("chat_*.json")) + list(b.FOLDER_DATA.glob("notes_*.json"))
                  + list(b.FOLDER_DATA.glob("last_seen.json"))
                  + [f for f in b.FOLDER_DATA.glob("growth_*.json") if not f.stem.startswith("growth_blocked_")]):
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
    app.router.add_post("/api/proses", proses_sekarang)
    app.router.add_get("/api/kisah", kisah_ambil)
    app.router.add_post("/api/kisah", kisah_simpan)
    app.router.add_get("/api/tumbuh", tumbuh_ambil)
    app.router.add_post("/api/tumbuh", tumbuh_ubah)
    app.router.add_get("/api/ekspor", ekspor)
    app.router.add_get("/api/statistik", statistik)
    app.router.add_post("/api/belajar", belajar_mulai)
    app.router.add_get("/api/belajar", belajar_progres)
    app.router.add_get("/api/pengingat", pengingat_ambil)
    app.router.add_post("/api/pengingat", pengingat_ubah)
    app.router.add_get("/api/tanggal", tanggal_ambil)
    app.router.add_get("/api/ringkas", ringkas)
    app.router.add_get("/api/rencana", rencana_ambil)
    app.router.add_post("/api/rencana", rencana_ubah)
    app.router.add_post("/api/tanggal", tanggal_ubah)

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
.rangka{display:grid;grid-template-columns:260px minmax(0,1fr);align-items:start;min-height:calc(100vh - 85px)}
nav{position:sticky;top:85px;border-right:3px solid var(--k);height:calc(100vh - 85px);overflow:auto;padding:8px 0 120px}
nav .grup{font:11px/1 var(--m);letter-spacing:2px;text-transform:uppercase;padding:24px 24px 8px}
nav a{display:flex;align-items:center;gap:12px;padding:9px 24px;color:var(--k);text-decoration:none;font:600 15px/1.4 var(--b);border-left:5px solid transparent}
nav a:hover{background:var(--hov)}
nav a.aktif{background:var(--k);color:var(--w);border-left-color:var(--warn)}
nav .lencana{margin-left:auto;background:var(--warn);color:var(--k);border:2px solid var(--k);font:700 11px/1.4 var(--m);padding:0 7px}
nav a.aktif .lencana{border-color:var(--w)}
main{padding:40px 48px 140px;min-width:0;max-width:1240px}
.halaman{display:none}.halaman.tampil{display:block}
.judul-hal{border-bottom:5px solid var(--k);padding-bottom:20px;margin-bottom:40px}
.judul-hal small{display:block;font:12px var(--m);letter-spacing:2px;text-transform:uppercase;margin-bottom:8px}
.judul-hal h1{font:48px/1 var(--h);margin:0;text-transform:uppercase;letter-spacing:-1px}
.judul-hal p{margin:14px 0 0;max-width:760px;font-size:16px}
.dua{display:grid;grid-template-columns:1fr 1fr;gap:0 40px}
.panel-isi{padding:24px}
.panel-isi .baris{display:flex;gap:8px;margin-top:16px;flex-wrap:wrap}
/* ---------- bagian ---------- */
.bagian{border:3px solid var(--k);margin-bottom:40px;background:var(--w)}
.bagian>header{display:flex;align-items:baseline;gap:16px;padding:20px 24px;border-bottom:3px solid var(--k)}
.bagian h2{font:26px/1.1 var(--h);margin:0;text-transform:uppercase}
.bagian>header p{margin:0 0 0 auto;font-size:14px;max-width:52%;text-align:right}
.isi{display:grid;grid-template-columns:1fr 1fr;gap:3px;background:var(--k)}
.bidang{padding:20px 24px;background:var(--w);min-width:0}
.bidang.penuh{grid-column:1/-1}
.bidang.ubah{background:#FFF7E6;box-shadow:inset 5px 0 0 var(--warn)}
label.judul{display:block;font:14px/1.3 var(--h);text-transform:uppercase;letter-spacing:.5px;margin-bottom:8px}
.bantu{font:12px/1.4 var(--b);margin-top:8px}
input[type=date],input[type=datetime-local],input[type=text],input[type=password],select,textarea{width:100%;background:var(--sunk);color:var(--k);border:3px solid var(--k);padding:10px 12px;font:15px/1.5 var(--m);appearance:none}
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
.poin{border:3px solid var(--k);padding:12px 16px;margin-top:10px}
.radar-wadah{margin-bottom:20px}.radar{width:100%;max-width:520px;display:block;margin:8px 0}
.radar-label{font:700 12px var(--m);letter-spacing:1px;text-transform:uppercase;fill:#000}
.radar-nilai{font:700 18px var(--h);fill:#000}
.radar-info{display:flex;gap:0;border:3px solid var(--k);width:fit-content;max-width:100%;flex-wrap:wrap;margin-bottom:8px}
.radar-info>div{padding:10px 16px;border-right:3px solid var(--k)}.radar-info>div:last-child{border-right:0}
.radar-info b{display:block;font:11px var(--m);letter-spacing:1px;text-transform:uppercase}.radar-info strong{font:20px var(--h)}
.form3{display:grid;grid-template-columns:1fr 1fr 2fr;gap:12px}
.form4{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,2fr) auto;gap:12px;align-items:stretch}
.form4 .tbl{height:auto}
@media (max-width:860px){.form3,.form4{grid-template-columns:1fr}}
.daftar{border:3px solid var(--k)}
.daftar>div{display:flex;gap:16px;align-items:center;padding:12px 16px;border-bottom:2px solid var(--k)}
.daftar>div:last-child{border-bottom:0}
.daftar .utama-d{flex:1;min-width:0}
.daftar .utama-d strong{font:700 14px/1.4 var(--m)}
.daftar .utama-d small{display:block;font:13px/1.45 var(--b);margin-top:2px;overflow-wrap:anywhere}
.daftar .aksi{display:flex;gap:8px;flex:none}
.daftar.redup>div{opacity:.6}
.kosong{font:13px/1.5 var(--b);padding:12px 16px;border:3px dashed var(--k)}
.sub{display:block;font:14px/1.3 var(--h);text-transform:uppercase;letter-spacing:.5px;margin:28px 0 10px}
.sub:first-child{margin-top:0}
.tumbuh-grid{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:0 40px;align-items:start}
@media (max-width:1100px){.tumbuh-grid{grid-template-columns:1fr}}
.poin-kepala{display:flex;gap:10px;align-items:flex-start}
.poin-kepala .judul-p{flex:1;min-width:0}
.poin-kepala .judul-p strong{display:block;margin-top:6px}
.poin-kepala .aksi{display:flex;gap:8px;flex:none;flex-wrap:wrap;justify-content:flex-end}
.pilih-orang{display:flex;align-items:center;gap:20px;padding:16px 24px;margin-bottom:40px;background:var(--k);color:var(--w);border:3px solid var(--k)}
.pilih-orang label{font:16px var(--h);text-transform:uppercase;white-space:nowrap}
.pilih-orang select{max-width:440px}
.pilih-orang small{font:12px/1.4 var(--m);margin-left:auto}
.bagian>header .kanan-h{margin-left:auto;display:flex;gap:10px;align-items:center}
.bagian>header .kanan-h select{width:auto;min-width:160px;padding-top:4px;padding-bottom:4px}
.lvl{display:flex;align-items:center;gap:16px;flex-wrap:wrap;border-top:3px solid var(--k);padding:16px 24px}
.lvl strong{font:34px/1 var(--h)}
.lvl b{font:11px var(--m);letter-spacing:2px;text-transform:uppercase;display:block}
.lvl>div{min-width:0}
.lvl>div+div{border-left:3px solid var(--k);padding-left:16px}
.lvl strong+small{margin-left:4px}
.poin strong{font-size:15px}.poin ul{margin:8px 0 0;padding-left:20px;font-size:13px}
.poin .baris{margin-top:10px}.chip{display:inline-block}
details summary{cursor:pointer;font:12px var(--m);letter-spacing:1px;text-transform:uppercase}
details ul{font-size:13px;padding-left:20px}
.kartu2{display:grid;grid-template-columns:1fr 1fr;border:3px solid var(--k)}
.kartu2>div{padding:12px 14px}.kartu2>div:first-child{border-right:3px solid var(--k)}
.kartu2 b{display:block;font:11px var(--m);letter-spacing:2px;text-transform:uppercase}
.kartu2 strong{display:block;font:700 18px/1.3 var(--m);margin-top:6px}
.preset>div{display:grid;grid-template-columns:200px 1fr auto;gap:24px;align-items:center;padding:16px 24px;border-bottom:3px solid var(--k)}
.preset>div:last-child{border-bottom:0}
.preset strong{font:16px/1.2 var(--h);text-transform:uppercase}
.preset p{margin:0;font-size:14px;line-height:1.5}
@media (max-width:860px){.preset>div{grid-template-columns:1fr;gap:8px}}
#log{background:var(--k);color:var(--w);font:12px/1.55 var(--m);padding:16px;height:460px;overflow:auto;white-space:pre-wrap;word-break:break-word}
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
@media (max-width:1100px){.rangka{grid-template-columns:210px minmax(0,1fr)}main{padding:32px 28px 140px}.dua{grid-template-columns:1fr}}
@media (max-width:860px){.rangka{grid-template-columns:1fr}
  nav{position:sticky;top:85px;z-index:15;height:auto;display:flex;overflow-x:auto;padding:0;border-right:0;border-bottom:3px solid var(--k);background:var(--w)}
  nav .grup{display:none}nav a{white-space:nowrap;border-left:0;border-bottom:5px solid transparent}nav a.aktif{border-bottom-color:var(--warn)}
  main{padding:24px 16px 140px}.judul-hal h1{font-size:34px}.isi{grid-template-columns:1fr}.bidang{grid-column:1/-1}
  .kartu4{grid-template-columns:1fr 1fr}.kartu4>div{border-bottom:3px solid var(--k)}.bagian>header{flex-wrap:wrap}
  .bagian>header p{margin:0;max-width:none;text-align:left}.indikator{display:none}}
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
    <div class="halaman" id="hal-dashboard">
      <div class="judul-hal"><small data-t="g_general">General</small><h1 data-t="p_dashboard">Dashboard</h1><p data-t="p_dashboard_d"></p></div>
      <section class="bagian">
        <header><h2 data-t="sum">Ringkasan</h2><p data-t="sum_d">Keadaan bot saat ini. Diperbarui tiap 2 detik.</p></header>
        <div class="kartu4">
          <div><b data-t="c_brain">Otak</b><strong id="r-otak">-</strong><small id="r-otak2"></small></div>
          <div><b data-t="c_voice">Suara</b><strong id="r-suara">-</strong><small id="r-suara2"></small></div>
          <div><b data-t="c_ears">Telinga</b><strong id="r-dengar">-</strong><small id="r-dengar2"></small></div>
          <div><b data-t="c_limit">Limit</b><strong id="r-limit">-</strong><small id="r-limit2"></small></div>
        </div>
        <div class="cek"><b data-t="check">System check</b><div id="cek"></div></div>
      </section>
      <div class="dua" id="dash-hidup"></div>
      <div class="dua">
        <section class="bagian"><header><h2 data-t="limited">Model kena limit</h2></header><div class="panel-isi"><div id="limit"></div></div></section>
        <section class="bagian" id="p-biaya"><header><h2>OpenRouter</h2></header><div class="panel-isi">
          <div class="kartu2"><div><b data-t="or_used">Terpakai</b><strong id="o-pakai">-</strong></div>
            <div><b data-t="or_left">Sisa batas key</b><strong id="o-sisa">-</strong></div></div>
          <div class="bantu" id="o-balas"></div></div></section>
      </div>
      <section class="bagian"><header><h2>Log</h2><p data-t="log_d"></p></header><div id="log"></div></section>
    </div>
    <div id="form"></div>
  </main>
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
    or_replies: n => `${n} paid voice replies since the bot started.`, or_nolimit: "no limit",
    g_general: "General", g_character: "About the bot", g_voice: "Speaking", g_listen: "Listening", g_system: "System",
    p_dashboard: "Dashboard", p_dashboard_d: "Everything at a glance: status, your relationship, what's coming up, its day, limits and the log.",
    p_presets: "Presets", p_character: "Character", p_human: "Human touch",
    p_human_d: "Small things that make talking to the bot feel like talking to a real person.",
    p_memory: "Memory", p_memory_d: "Pick a person, then see how your relationship grows, what it learned, its notes, and its own story.",
    p_voice: "Voice", p_changer: "Voice changer",
    p_changer_d: "Changes the voice color with an RVC model, plus extra processing to keep the result stable.",
    p_conversation: "Conversation", p_ears: "Ears", p_brain: "Brain", p_access: "Access & group", p_discord: "Discord",
    log_d: "Newest at the bottom.", forget_title: "Delete all memory",
    notes_run: "Summarize & reflect now", notes_running: "Working...", notes_count: n => n + " messages saved with this person.",
    growth: "Growth", growth_d: "What the bot has learned about your relationship. Every item has a real quote as proof. Guesses only count after a second proof. Deleted items are never learned again.",
    growth_level: "Closeness", growth_points: "What it learned", growth_none: "Nothing learned yet. It reflects every ~10 messages, or right away when you correct it.",
    growth_examples: "Replies they liked (used as style examples)", growth_blocked: "Never learn again", unblock: "Allow again",
    growth_reset: "Reset growth for this person", growth_reset_confirm: "Reset everything it learned about this person? The never-learn list stays.",
    growth_delete: "Delete", growth_delete_confirm: "Delete this and never learn it again?", make_sure: "Mark as sure",
    sure: "SURE", guess_on: "GUESS · PROVEN TWICE", guess_wait: "GUESS · WAITING FOR A 2ND PROOF",
    they: "They", bot: "Bot", reaction: "Their reaction",
    j_aturan: "Your rule", j_panggilan: "Nickname", j_lelucon: "Inside joke", j_topik: "Favorite topic", j_kesukaan: "Reply style", j_lain: "Other",
    lv1: "1 · Just met: polite, a little distant", lv2: "2 · Getting comfortable: relaxed and friendly", lv3: "3 · Close: relaxed, jokes around",
    lv4: "4 · Very close: warm, open, caring", lv5: "5 · Closest: clingy and very close",
    story: "About itself", story_d: "Its past, tastes and opinions that it has told you. Shared with everyone, and it always stays consistent with these. One line = one fact. Edit freely.",
    story_save: "Save life story", story_empty: "Nothing yet. Ask it about its past (school, family, childhood).", story_proof: "Where each fact came from",
    data_title: "Chat data", data_d: "Export every conversation as JSONL (fine-tuning format), or delete all chat history, notes and growth. The life story is kept.",
    export_btn: "Export JSONL",
    p_care: "Care", p_care_d: "Reminders, promises, important dates, messages it sends first, and a softer voice at night.",
    learn_all: "Learn from the whole history", learn_confirm: "Read every old message with this person in parts of 40 and learn from them (same proof rules). Closeness is recalculated from the start unless it's locked. Uses about 2 brain requests per 40 messages, once. Continue?",
    learn_progress: (a, b) => `Learning... part ${a} of ${b}`, learn_done: (n, f) => `Done: ${n} changes` + (f ? `, ${f} parts failed (brain busy, try again later)` : ""),
    learn_last: d => "Whole history learned on " + d + ".", learn_never: "The whole old history hasn't been learned yet. Only recent conversations are.",
    lock: "Lock closeness", unlock: "Unlock", locked: "LOCKED", locked_d: "stays where you set it", closeness_history: "Closeness changes",
    radar: "Relationship", radar_d: "Every side is counted from your chats, not guessed by AI.",
    radar_time: d => "Activity and routine only count messages since " + d + " (older messages have no time).", today: "today",
    ax_kedekatan: "Closeness", ax_keterbukaan: "Openness", ax_canda: "Laughs", ax_keakraban: "Activity", ax_rutinitas: "Routine", ax_saling_kenal: "Knows you",
    st_total: "Messages", st_theirs: "From them", st_last: "Last talk",
    rem_title: "Reminders & promises", rem_d: "Things it will tell you at a set time: your requests and its own promises. Spoken if you're in voice with it, otherwise sent as a DM.",
    rem_none: "No reminders yet. Try \"remind me at 9pm to drink water\".", rem_done: "DONE", rem_wait: "WAITING", rem_add: "Add a reminder",
    rem_text_ph: "What it will say, e.g. Time to drink water!", add: "Add",
    date_title: "Birthdays & important dates", date_d: "Repeats every year. On the day it congratulates you, or sends a DM in the morning.",
    date_none: "No dates yet. Mention your birthday in a chat, or add it here.", date_done: y => "celebrated " + y, date_add: "Add a date",
    date_text_ph: "What it is, e.g. Riz's birthday",
    person: "Person", person_d: n => n + " messages",
    dash_rel: "Relationship", dash_more: "Details", dash_next: "Coming up", dash_rem: "Reminders & promises",
    dash_plans: "Will ask how it went", dash_date: "Next important date", dash_day: n => n + "'s day", dash_now: "Now",
    dash_later: "Later", dash_nothing: "Nothing yet.", dash_whole_day: "The whole day",
    dash_day_none: "Not planned yet. It's made the first time you talk today.", in_days: d => d === 0 ? "today" : d === 1 ? "tomorrow" : "in " + d + " days",
    feel: "Feeling", f_none: "calm", f_ngambek: "sulking", f_kesal: "annoyed", f_sedih: "sad", f_senang: "happy",
    lvl_short: ["", "just met", "getting comfortable", "close", "very close", "closest"], since: m => m < 1 ? "just now" : m < 60 ? m + " min ago" : Math.floor(m / 60) + " h ago",
    plans: "Will ask how it went", plans_d: "Plans you mentioned (exams, interviews, trips), saved with your own words as proof. After the day passes it asks once how it went.",
    plans_none: "Nothing yet. Mention a plan, e.g. \"I have an exam tomorrow\".", st_menunggu: "WAITING", st_ditanya: "ASKED", st_lewat: "SKIPPED",
    dont_ask: "Don't ask", promise: "PROMISE", in_short: "soon", dash_learned: "Recently learned about you"},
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
    or_replies: n => `${n} balasan suara berbayar sejak bot dijalankan.`, or_nolimit: "tanpa batas",
    g_general: "Umum", g_character: "Tentang bot", g_voice: "Berbicara", g_listen: "Mendengar", g_system: "Sistem",
    p_dashboard: "Dasbor", p_dashboard_d: "Semua sekilas: status, hubungan kalian, yang akan datang, harinya, limit, dan log.",
    p_presets: "Preset", p_character: "Karakter", p_human: "Terasa hidup",
    p_human_d: "Hal-hal kecil yang membuat ngobrol dengan bot terasa seperti ngobrol dengan orang sungguhan.",
    p_memory: "Ingatan", p_memory_d: "Pilih orangnya, lalu lihat perkembangan hubungan kalian, apa yang dia pelajari, catatannya, dan kisah dirinya.",
    p_voice: "Suara", p_changer: "Voice changer",
    p_changer_d: "Mengubah warna suara dengan model RVC, ditambah pengolahan supaya hasilnya stabil.",
    p_conversation: "Percakapan", p_ears: "Telinga", p_brain: "Otak", p_access: "Akses & grup", p_discord: "Discord",
    log_d: "Yang terbaru di paling bawah.", forget_title: "Hapus semua ingatan",
    notes_run: "Ringkas & refleksi sekarang", notes_running: "Sedang diproses...", notes_count: n => n + " pesan tersimpan dengan orang ini.",
    growth: "Perkembangan", growth_d: "Yang dipelajari bot tentang hubungan kalian. Setiap poin punya kutipan asli sebagai bukti. Dugaan baru berlaku setelah terbukti dua kali. Poin yang dihapus tidak akan dipelajari lagi.",
    growth_level: "Kedekatan", growth_points: "Yang dipelajari", growth_none: "Belum ada. Dia merenung setiap ~10 pesan, atau langsung saat kamu mengoreksinya.",
    growth_examples: "Balasan yang dia suka (dipakai sebagai contoh gaya)", growth_blocked: "Jangan dipelajari lagi", unblock: "Izinkan lagi",
    growth_reset: "Reset perkembangan orang ini", growth_reset_confirm: "Reset semua yang dipelajari tentang orang ini? Daftar jangan-dipelajari tetap ada.",
    growth_delete: "Hapus", growth_delete_confirm: "Hapus ini dan jangan pernah dipelajari lagi?", make_sure: "Jadikan pasti",
    sure: "PASTI", guess_on: "DUGAAN · TERBUKTI 2X", guess_wait: "DUGAAN · MENUNGGU BUKTI KEDUA",
    they: "Dia", bot: "Bot", reaction: "Reaksinya",
    j_aturan: "Aturan darimu", j_panggilan: "Panggilan", j_lelucon: "Lelucon kalian", j_topik: "Topik favorit", j_kesukaan: "Gaya jawaban", j_lain: "Lainnya",
    lv1: "1 · Baru kenal: sopan, agak menjaga jarak", lv2: "2 · Mulai akrab: santai dan ramah", lv3: "3 · Akrab: santai, suka bercanda",
    lv4: "4 · Sangat dekat: hangat, terbuka, perhatian", lv5: "5 · Paling dekat: manja dan akrab sekali",
    story: "Tentang dirinya", story_d: "Masa lalu, selera, dan pendapat yang pernah dia ceritakan. Berlaku untuk semua orang, dan dia selalu konsisten dengan ini. Satu baris = satu hal. Bebas diedit.",
    story_save: "Simpan kisah hidup", story_empty: "Belum ada. Coba tanya tentang masa lalunya (sekolah, keluarga, masa kecil).", story_proof: "Asal setiap cerita",
    data_title: "Data obrolan", data_d: "Ekspor semua obrolan dalam format JSONL (format fine-tuning), atau hapus semua riwayat, catatan, dan perkembangan. Kisah hidupnya tetap disimpan.",
    export_btn: "Ekspor JSONL",
    p_care: "Perhatian", p_care_d: "Pengingat, janji, tanggal penting, pesan yang dia kirim duluan, dan suara lebih lembut di malam hari.",
    learn_all: "Pelajari dari seluruh riwayat", learn_confirm: "Baca semua pesan lama dengan orang ini per 40 pesan dan pelajari (aturan bukti tetap sama). Kedekatan dihitung ulang dari awal kecuali dikunci. Memakai sekitar 2 permintaan otak per 40 pesan, sekali saja. Lanjut?",
    learn_progress: (a, b) => `Sedang mempelajari... bagian ${a} dari ${b}`, learn_done: (n, f) => `Selesai: ${n} perubahan` + (f ? `, ${f} bagian gagal (otak sibuk, coba lagi nanti)` : ""),
    learn_last: d => "Seluruh riwayat sudah dipelajari tanggal " + d + ".", learn_never: "Riwayat lama belum dipelajari seluruhnya. Baru obrolan terbaru.",
    lock: "Kunci kedekatan", unlock: "Buka kunci", locked: "TERKUNCI", locked_d: "tetap di angka pilihanmu", closeness_history: "Riwayat perubahan kedekatan",
    radar: "Hubungan", radar_d: "Setiap sisi dihitung dari obrolan kalian, bukan tebakan AI.",
    radar_time: d => "Keakraban dan rutinitas hanya menghitung pesan sejak " + d + " (pesan lama tidak punya waktu).", today: "hari ini",
    ax_kedekatan: "Kedekatan", ax_keterbukaan: "Keterbukaan", ax_canda: "Canda", ax_keakraban: "Keakraban", ax_rutinitas: "Rutinitas", ax_saling_kenal: "Saling kenal",
    st_total: "Pesan", st_theirs: "Dari dia", st_last: "Terakhir",
    rem_title: "Pengingat & janji", rem_d: "Hal yang akan dia sampaikan di waktu tertentu: permintaanmu dan janjinya sendiri. Diucapkan kalau kamu di voice bersamanya, kalau tidak dikirim lewat DM.",
    rem_none: "Belum ada pengingat. Coba bilang \"ingetin aku jam 9 malam minum air\".", rem_done: "SELESAI", rem_wait: "MENUNGGU", rem_add: "Tambah pengingat",
    rem_text_ph: "Yang akan dia ucapkan, misalnya Udah jam 9, minum air ya!", add: "Tambah",
    date_title: "Ulang tahun & tanggal penting", date_d: "Berulang tiap tahun. Di hari itu dia mengucapkan selamat, atau kirim DM pagi hari.",
    date_none: "Belum ada tanggal. Sebut ulang tahunmu di obrolan, atau tambahkan di sini.", date_done: y => "dirayakan " + y, date_add: "Tambah tanggal",
    date_text_ph: "Apa itu, misalnya ulang tahun Riz",
    person: "Orang", person_d: n => n + " pesan",
    dash_rel: "Hubungan", dash_more: "Detail", dash_next: "Yang akan datang", dash_rem: "Pengingat & janji",
    dash_plans: "Nanti ditanyakan kabarnya", dash_date: "Tanggal penting berikutnya", dash_day: n => "Harinya " + n, dash_now: "Sekarang",
    dash_later: "Nanti", dash_nothing: "Belum ada.", dash_whole_day: "Seharian",
    dash_day_none: "Belum dikarang. Dibuat saat pertama kali ngobrol hari ini.", in_days: d => d === 0 ? "hari ini" : d === 1 ? "besok" : d + " hari lagi",
    feel: "Perasaan", f_none: "biasa saja", f_ngambek: "ngambek", f_kesal: "kesal", f_sedih: "sedih", f_senang: "senang",
    lvl_short: ["", "baru kenal", "mulai akrab", "akrab", "sangat dekat", "paling dekat"], since: m => m < 1 ? "barusan" : m < 60 ? m + " menit lalu" : Math.floor(m / 60) + " jam lalu",
    plans: "Nanti ditanyakan kabarnya", plans_d: "Rencana yang kamu ceritakan (ujian, wawancara, perjalanan), disimpan dengan kata-katamu sendiri sebagai bukti. Setelah harinya lewat, dia menanyakan kabarnya sekali.",
    plans_none: "Belum ada. Ceritakan rencanamu, misalnya \"besok aku ujian\".", st_menunggu: "MENUNGGU", st_ditanya: "SUDAH DITANYA", st_lewat: "DILEWATI",
    dont_ask: "Jangan ditanyakan", promise: "JANJI", in_short: "sebentar lagi", dash_learned: "Baru dipelajari tentangmu"}
};
/* Preset hanya mengubah setelan perilaku. Key, token, kepribadian, dan path model tidak disentuh. */
const PRESET = {
  free: {SPONTAN: "ya", SPONTAN_PERSEN: "50", OR_AKTIF: "tidak", OR_DULU: "tidak", STREAM_SUARA: "tidak", LLM_MODEL: "gemini-3.5-flash-lite,gemini-3.8-flash,gemini-4-hydrogen",
    SUHU: "0.7", JUMLAH_INGATAN: "20", RINGKAS_INGATAN: "ya", MODEL_DENGAR: "small", TELITI_DENGAR: "3", JEDA_SELESAI: "0.8"},
  fast: {SPONTAN: "ya", SPONTAN_PERSEN: "80", OR_AKTIF: "ya", OR_DULU: "ya", STREAM_SUARA: "ya", BISA_DISELA: "ya", LLM_MODEL: "gemini-3.5-flash-lite,gemini-3.8-flash",
    SUHU: "0.7", JUMLAH_INGATAN: "20", MODEL_DENGAR: "base", ALAT_DENGAR: "cuda", TELITI_DENGAR: "1", JEDA_SELESAI: "0.6", JEDA_PINTAR: "ya",
    RVC_F0: "rmvpe", PER_KALIMAT: "tidak", RAPI_MASUK: "ya", RAPI_KELUAR: "ya"},
  balanced: {SPONTAN: "ya", SPONTAN_PERSEN: "70", OR_AKTIF: "ya", STREAM_SUARA: "ya", BISA_DISELA: "ya", SELA_DETIK: "0.6",
    LLM_MODEL: "gemini-3.5-flash-lite,gemini-3.8-flash,gemini-4-hydrogen", SUHU: "0.7", JUMLAH_INGATAN: "30",
    RINGKAS_INGATAN: "ya", MODEL_DENGAR: "small", ALAT_DENGAR: "cuda", TELITI_DENGAR: "3", JEDA_SELESAI: "0.8", JEDA_PINTAR: "ya",
    RVC_F0: "rmvpe", RVC_FILTER: "3", PER_KALIMAT: "tidak", RAPI_MASUK: "ya", RAPI_KELUAR: "ya"},
  quality: {SPONTAN: "ya", SPONTAN_PERSEN: "60", OR_AKTIF: "ya", STREAM_SUARA: "ya", BISA_DISELA: "ya", LLM_MODEL: "gemini-3.8-flash,gemini-3.5-flash-lite,gemini-4-hydrogen",
    SUHU: "0.6", JUMLAH_INGATAN: "50", RINGKAS_INGATAN: "ya", MODEL_DENGAR: "medium", ALAT_DENGAR: "cuda",
    TELITI_DENGAR: "4", JEDA_SELESAI: "0.9", JEDA_PINTAR: "ya", RVC_F0: "rmvpe+", RVC_FILTER: "5", PER_KALIMAT: "tidak",
    RAPI_MASUK: "ya", RAPI_KELUAR: "ya"},
  nogpu: {SPONTAN: "ya", SPONTAN_PERSEN: "70", STREAM_SUARA: "ya", LLM_MODEL: "gemini-3.5-flash-lite,gemini-3.8-flash,gemini-4-hydrogen", SUHU: "0.7",
    JUMLAH_INGATAN: "20", MODEL_DENGAR: "base", ALAT_DENGAR: "cpu", TELITI_DENGAR: "2", JEDA_SELESAI: "0.8", JEDA_PINTAR: "tidak", RVC_AKTIF: "tidak"},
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
function bagianPreset() {
  const teks = PRESET_TEKS[bhs] || PRESET_TEKS.en;
  const grid = el("div", {className: "preset"}, Object.keys(PRESET).map(k => el("div", {},
    el("strong", {textContent: teks[k][0]}), el("p", {textContent: teks[k][1]}),
    el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("apply"), onclick: () => terapkanPreset(k)}))));
  return el("section", {className: "bagian"}, grid);
}
const tr = (k, ...a) => { const v = (UI[bhs] || UI.en)[k]; return typeof v === "function" ? v(...a) : (v ?? k); };
function terapkanBahasa() {
  document.documentElement.lang = bhs;
  $$("[data-t]").forEach(e => e.textContent = tr(e.dataset.t));
  $$("#bhs button").forEach(b => b.className = b.dataset.b === bhs ? "pilih" : "");
  $$(".tes-teks").forEach(t => { if (!t.value || t.value === UI.en.test_text || t.value === UI.id.test_text) t.value = tr("test_text"); });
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
function bagian([id, judul, ket, isi], tambahan, berkepala = true) {
  const grid = el("div", {className: "isi"}, isi.map(bidang));
  if (tambahan) tambahan(grid);
  let kiri = null;
  [...grid.children].forEach(c => {
    if (c.classList.contains("penuh")) { if (kiri) kiri.classList.add("penuh"); kiri = null; }
    else if (kiri) kiri = null; else kiri = c;
  });
  if (kiri) kiri.classList.add("penuh");
  return el("section", {className: "bagian", id: "b-" + id},
    berkepala ? el("header", {}, el("h2", {textContent: judul}), el("p", {textContent: ket})) : null, grid);
}
/* ---- halaman ---- */
const HALAMAN = [
  ["g_general", "dashboard", null],
  ["g_general", "presets", ["@preset"]],
  ["g_character", "character", ["karakter"]],
  ["g_character", "human", ["hidup_reaksi", "hidup_rasa", "hidup_belajar", "hidup_sadar", "hidup_datang"]],
  ["g_character", "care", ["@reminders", "@plans", "@dates", "hidup_perhatian", "hidup_malam"]],
  ["g_character", "memory", ["@orang", "@growth", "@notes", "@story", "ingatan", "@data"]],
  ["g_voice", "voice", ["suara", "@test"]],
  ["g_voice", "changer", ["rvc", "optimasi", "@test"]],
  ["g_listen", "conversation", ["percakapan"]],
  ["g_listen", "ears", ["telinga"]],
  ["g_system", "brain", ["otak"]],
  ["g_system", "access", ["akses"]],
  ["g_system", "discord", ["discord"]],
];
const adaTeks = k => (UI[bhs] || UI.en)[k] !== undefined;
function tambahanBagian(id) {
  if (id === "karakter") return grid => {
    const t = el("textarea", {id: "kepribadian", spellcheck: false, value: data.kepribadian});
    t.oninput = cek; t.ambil = () => t.value; kontrolSemua.__kepribadian = t; awal.__kepribadian = t.value;
    grid.append(el("div", {className: "bidang penuh", data: {kunci: "__kepribadian"}},
      el("label", {className: "judul", htmlFor: "kepribadian", textContent: tr("personality")}), t,
      el("div", {className: "bantu", textContent: tr("personality_d")})));
  };
  if (id === "rvc") return grid => grid.append(el("div", {className: "bidang penuh"},
    el("label", {className: "judul", textContent: tr("reset_title")}),
    el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("reset_btn"), onclick: resetRvc}),
    el("div", {className: "bantu", textContent: tr("reset_d")})));
  return null;
}
function kartu(judul, ket, ...isi) {
  return el("section", {className: "bagian"}, el("header", {}, el("h2", {textContent: judul}), ket ? el("p", {textContent: ket}) : null),
    el("div", {className: "panel-isi"}, ...isi));
}
function kartuTes() {
  const teks = el("input", {type: "text", className: "tes-teks", value: tr("test_text")});
  const gaya = el("input", {type: "text", placeholder: "soft, calm, slow"});
  const tombol = el("button", {className: "tbl utama", type: "button", textContent: tr("play")});
  tombol.onclick = async () => {
    tombol.disabled = true;
    try { kabar((await kirim("/api/tes", {teks: teks.value, gaya: gaya.value})).pesan); }
    catch (e) { kabar(tr("failed") + e); }
    tombol.disabled = false;
  };
  return kartu(tr("test"), tr("test_d"),
    el("div", {className: "dua", style: "gap:0 24px"},
      el("div", {}, el("label", {className: "judul", textContent: tr("sentence")}), teks),
      el("div", {}, el("label", {className: "judul", textContent: tr("style")}), gaya)),
    el("div", {className: "baris"}, tombol));
}
/* ---- orang yang sedang dilihat (dipakai bersama catatan & perkembangan) ---- */
let orangAktif = "", dataOrang = [], muatCatatan = () => {}, muatTumbuh = () => {}, muatKisah = () => {}, gantiOrang = k => { orangAktif = k; };
const kamuKan = t => String(t || "").replace(/^Dia\b/, "Kamu");  // "Dia suka..." -> "Kamu suka..." (kamu = pemilik yang membaca)
function kartuOrang() {
  const pilih = el("select", {}), info = el("small", {});
  const tampil = () => { const d = dataOrang.find(x => x.kunci === orangAktif); info.textContent = d ? tr("person_d", d.pesan) : ""; };
  pilih.onchange = () => { orangAktif = pilih.value; tampil(); muatCatatan(); muatTumbuh(); };
  gantiOrang = k => { if (!dataOrang.some(x => x.kunci === k)) return; orangAktif = k; pilih.value = k; tampil(); muatCatatan(); muatTumbuh(); };
  fetch("/api/catatan").then(r => r.json()).then(d => {
    dataOrang = d; pilih.innerHTML = "";
    if (!d.length) { pilih.append(el("option", {value: "", textContent: tr("notes_none")})); muatCatatan(); muatTumbuh(); return; }
    d.forEach(x => pilih.append(el("option", {value: x.kunci, textContent: x.nama})));
    const pemilik = String(data.nilai.PEMILIK_ID || "");
    if (!d.some(x => x.kunci === orangAktif)) orangAktif = d.some(x => x.kunci === pemilik) ? pemilik : d[0].kunci;
    pilih.value = orangAktif; tampil(); muatCatatan(); muatTumbuh();
  });
  return el("div", {className: "pilih-orang"}, el("label", {textContent: tr("person")}), pilih, info);
}
function kartuCatatan() {
  const teks = el("textarea", {spellcheck: false});
  teks.style.minHeight = "220px";
  const simpanBtn = el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("notes_save")});
  const prosesBtn = el("button", {className: "tbl utama", type: "button", textContent: tr("notes_run")});
  muatCatatan = () => { const d = dataOrang.find(x => x.kunci === orangAktif); teks.value = d ? d.catatan : "";
    teks.disabled = simpanBtn.disabled = prosesBtn.disabled = !d; teks.placeholder = d ? "" : tr("notes_none"); };
  simpanBtn.onclick = async () => {
    const h = await kirim("/api/catatan", {kunci: orangAktif, catatan: teks.value});
    const d = dataOrang.find(x => x.kunci === orangAktif); if (d) d.catatan = teks.value; kabar(h.pesan);
  };
  prosesBtn.onclick = async () => {
    prosesBtn.disabled = true; prosesBtn.textContent = tr("notes_running");
    try {
      const h = await kirim("/api/proses", {kunci: orangAktif});
      const d = dataOrang.find(x => x.kunci === orangAktif);
      if (h.catatan !== undefined) { teks.value = h.catatan; if (d) d.catatan = h.catatan; }
      kabar(h.pesan); muatTumbuh(); muatKisah();
    } catch (e) { kabar(tr("failed") + e); }
    prosesBtn.disabled = false; prosesBtn.textContent = tr("notes_run");
  };
  return kartu(tr("notes"), tr("notes_d"), teks, el("div", {className: "baris"}, prosesBtn, simpanBtn));
}
/* ---- perkembangan (kepribadian yang tumbuh) ---- */
function tombolKecil(teks, onclick, bahaya) {
  return el("button", {className: "tbl kecil " + (bahaya ? "bahaya" : "kedua"), type: "button", textContent: teks, onclick});
}
function kartuTumbuh() {
  const isi = el("div", {className: "tumbuh"});
  const ubah = async (q) => { kabar((await kirim("/api/tumbuh", {kunci: orangAktif, ...q})).pesan); muatTumbuh(); };
  muatTumbuh = async () => {
    const kunci = orangAktif;
    if (!kunci) { isi.innerHTML = ""; isi.append(el("p", {className: "kosong", textContent: tr("notes_none")})); return; }
    const r = await (await fetch("/api/tumbuh?kunci=" + encodeURIComponent(kunci))).json().catch(() => null);
    if (!r || kunci !== orangAktif) return;
    const d = r.data; isi.innerHTML = "";
    const kiri = el("div", {}), kanan = el("div", {});
    isi.append(el("div", {className: "tumbuh-grid"}, kiri, kanan));
    // kiri: grafik heksagon + belajar dari seluruh riwayat
    const wadahRadar = el("div", {className: "radar-wadah"});
    kiri.append(wadahRadar);
    fetch("/api/statistik?kunci=" + encodeURIComponent(kunci)).then(x => x.json()).then(s => gambarRadar(wadahRadar, s)).catch(() => {});
    const progres = el("div", {className: "bantu"});
    const tombolSemua = el("button", {className: "tbl utama", type: "button", textContent: tr("learn_all")});
    const pantau = async () => {
      const p = await (await fetch("/api/belajar?kunci=" + encodeURIComponent(kunci))).json().catch(() => ({}));
      if (p.jalan) { tombolSemua.disabled = true; progres.textContent = tr("learn_progress", p.bagian, p.dari); setTimeout(pantau, 2000); }
      else { tombolSemua.disabled = false; if (p.dari) progres.textContent = tr("learn_done", p.perubahan, p.gagal); }
    };
    tombolSemua.onclick = async () => {
      if (!confirm(tr("learn_confirm"))) return;
      kabar((await kirim("/api/belajar", {kunci})).pesan); setTimeout(pantau, 500);
    };
    kiri.append(el("div", {className: "baris"}, tombolSemua), progres,
      el("div", {className: "bantu", textContent: d.semua_dipelajari ? tr("learn_last", d.semua_dipelajari) : tr("learn_never")}));
    pantau();
    // kanan: tingkat kedekatan
    const lv = el("div", {className: "segmen"});
    [1, 2, 3, 4, 5].forEach(n => lv.append(el("button", {type: "button", textContent: n,
      className: n === d.kedekatan ? "pilih" : "", onclick: () => ubah({aksi: "kedekatan", nilai: n})})));
    kanan.append(el("label", {className: "sub", textContent: tr("growth_level")}),
      el("div", {className: "baris", style: "margin-top:0;align-items:center"}, lv,
        tombolKecil(d.kunci_kedekatan ? tr("unlock") : tr("lock"), () => ubah({aksi: "kunci"})),
        d.kunci_kedekatan ? el("span", {className: "chip warn", textContent: tr("locked")}) : null),
      el("div", {className: "bantu", textContent: tr("lv" + d.kedekatan) + (d.kunci_kedekatan ? " · " + tr("locked_d") : "")}));
    if (d.kedekatan_riwayat && d.kedekatan_riwayat.length)
      kanan.append(el("details", {style: "margin-top:10px"}, el("summary", {textContent: tr("closeness_history")}),
        el("ul", {}, d.kedekatan_riwayat.slice(-10).map(x => el("li", {textContent: x.dari + " → " + x.ke + " · “" + x.kutipan + "” · " + x.tanggal})))));
    // poin yang dipelajari
    kanan.append(el("label", {className: "sub", textContent: tr("growth_points")}));
    if (!d.poin.length) kanan.append(el("p", {className: "kosong", textContent: tr("growth_none")}));
    d.poin.forEach(p => {
      const status = p.kepastian === "pasti" ? ["ok", tr("sure")] : p.aktif ? ["ok", tr("guess_on")] : ["warn", tr("guess_wait")];
      const aksi = el("div", {className: "aksi"});
      if (p.kepastian !== "pasti") aksi.append(tombolKecil(tr("make_sure"), () => ubah({aksi: "pasti", id: p.id})));
      aksi.append(tombolKecil(tr("growth_delete"), () => { if (confirm(tr("growth_delete_confirm"))) ubah({aksi: "hapus", id: p.id}); }, true));
      kanan.append(el("div", {className: "poin"},
        el("div", {className: "poin-kepala"},
          el("div", {className: "judul-p"}, el("span", {className: "chip " + status[0], textContent: status[1]}), " ",
            el("span", {className: "chip", textContent: tr("j_" + p.jenis)}), el("strong", {textContent: kamuKan(p.isi)})), aksi),
        el("ul", {}, p.bukti.map(x => el("li", {textContent: "“" + x.kutipan + "” · " + x.tanggal})))));
    });
    // contoh gaya
    if (d.contoh.length) {
      kanan.append(el("label", {className: "sub", textContent: tr("growth_examples")}));
      d.contoh.forEach((c, i) => kanan.append(el("div", {className: "poin"},
        el("div", {className: "poin-kepala"}, el("div", {className: "judul-p"},
          el("div", {className: "bantu", style: "margin-top:0", textContent: (c.dia ? tr("they") + ": " + c.dia + "  →  " : "") + tr("bot") + ": " + c.kamu}),
          el("div", {className: "bantu", textContent: tr("reaction") + ": " + c.reaksi + " · " + c.tanggal})),
          el("div", {className: "aksi"}, tombolKecil(tr("growth_delete"), () => ubah({aksi: "hapus_contoh", i})))))));
    }
    // daftar blokir
    if (r.blokir.length) {
      kanan.append(el("label", {className: "sub", textContent: tr("growth_blocked")}),
        el("div", {className: "daftar"}, r.blokir.map((x, i) => el("div", {},
          el("div", {className: "utama-d"}, el("small", {textContent: kamuKan(x)})),
          el("div", {className: "aksi"}, tombolKecil(tr("unblock"), () => ubah({aksi: "buka_blokir", i})))))));
    }
    kanan.append(el("div", {className: "baris", style: "margin-top:24px"},
      tombolKecil(tr("growth_reset"), () => { if (confirm(tr("growth_reset_confirm"))) ubah({aksi: "reset"}); }, true)));
  };
  return kartu(tr("growth"), tr("growth_d"), isi);
}
/* ---- grafik heksagon ---- */
function gambarRadar(wadah, s, ringkas) {
  const ns = "http://www.w3.org/2000/svg", L = 560, T = 360, cx = L / 2, cy = T / 2, R = 112;
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${L} ${T}`); svg.setAttribute("class", "radar");
  const titik = (i, r) => { const a = -Math.PI / 2 + i * Math.PI / 3; return [cx + r * Math.cos(a), cy + r * Math.sin(a)]; };
  const buat = (tag, atr) => { const e = document.createElementNS(ns, tag); for (const k in atr) e.setAttribute(k, atr[k]); svg.append(e); return e; };
  [0.25, 0.5, 0.75, 1].forEach(f => buat("polygon", {points: [0, 1, 2, 3, 4, 5].map(i => titik(i, R * f).join(",")).join(" "),
    fill: "none", stroke: f === 1 ? "#000" : "#CCCCCC", "stroke-width": f === 1 ? 3 : 1}));
  [0, 1, 2, 3, 4, 5].forEach(i => buat("line", {x1: cx, y1: cy, x2: titik(i, R)[0], y2: titik(i, R)[1], stroke: "#CCCCCC", "stroke-width": 1}));
  const nilai = s.sisi.map(x => Math.max(0.04, x[1] / 100));
  buat("polygon", {points: nilai.map((v, i) => titik(i, R * v).join(",")).join(" "), fill: "rgba(255,165,0,0.35)", stroke: "#000", "stroke-width": 3});
  nilai.forEach((v, i) => buat("rect", {x: titik(i, R * v)[0] - 4, y: titik(i, R * v)[1] - 4, width: 8, height: 8, fill: "#000"}));
  s.sisi.forEach(([nama, v], i) => {
    const [x, y] = titik(i, R + 26);
    const anchor = Math.abs(x - cx) < 5 ? "middle" : x > cx ? "start" : "end";
    const atas = i === 0 ? -14 : i === 3 ? 8 : -6;  // label atas/bawah tidak menabrak garis
    const nm = buat("text", {x, y: y + atas, "text-anchor": anchor, class: "radar-label"});
    nm.textContent = tr("ax_" + nama);
    const nl = buat("text", {x, y: y + atas + 18, "text-anchor": anchor, class: "radar-nilai"});
    nl.textContent = v;
  });
  const info = el("div", {className: "radar-info"},
    el("div", {}, el("b", {textContent: tr("st_total")}), el("strong", {textContent: s.total})),
    el("div", {}, el("b", {textContent: tr("st_theirs")}), el("strong", {textContent: s.pesan_dia})),
    el("div", {}, el("b", {textContent: tr("st_last")}), el("strong", {textContent: s.terakhir ? new Date(s.terakhir * 1000).toLocaleDateString() : "-"})));
  const ket = el("div", {className: "bantu", textContent: tr("radar_d") + (s.tanpa_waktu ? " " + tr("radar_time", s.waktu_sejak ? new Date(s.waktu_sejak * 1000).toLocaleDateString() : tr("today")) : "")});
  wadah.innerHTML = "";
  if (ringkas) { svg.style.maxWidth = "460px"; svg.style.margin = "0 auto"; wadah.append(svg); return; }
  wadah.append(el("label", {className: "sub", textContent: tr("radar")}), svg, info, ket);
}
/* ---- pengingat, rencana & tanggal penting ---- */
let muatPengingat = () => {}, muatTanggal = () => {}, muatRencana = () => {};
async function daftarOrang() {
  const d = await (await fetch("/api/catatan")).json().catch(() => []);
  return d.filter(x => /^\d+$/.test(x.kunci));
}
function pilihOrang() {
  const p = el("select", {});
  daftarOrang().then(d => { d.forEach(x => p.append(el("option", {value: x.kunci, textContent: x.nama})));
    const pemilik = String(data.nilai.PEMILIK_ID || ""); if (d.some(x => x.kunci === pemilik)) p.value = pemilik; });
  return p;
}
const waktuPendek = w => new Date(w * 1000).toLocaleString([], {dateStyle: "medium", timeStyle: "short"});
function barisDaftar(chip, judul, kecil, ...aksi) {
  return el("div", {}, chip, el("div", {className: "utama-d"}, el("strong", {textContent: judul}), kecil ? el("small", {textContent: kecil}) : null),
    aksi.length ? el("div", {className: "aksi"}, ...aksi) : null);
}
function kartuPengingat() {
  const isi = el("div", {});
  muatPengingat = async () => {
    const d = await (await fetch("/api/pengingat")).json().catch(() => []);
    isi.innerHTML = "";
    if (!d.length) { isi.append(el("p", {className: "kosong", textContent: tr("rem_none")})); return; }
    isi.append(el("div", {className: "daftar"}, d.map(r => barisDaftar(
      el("span", {className: "chip " + (r.selesai ? (r.hasil === "terlewat" || r.hasil === "gagal" ? "warn" : "ok") : "def"),
        textContent: r.selesai ? tr("rem_done") + (r.hasil ? " · " + r.hasil : "") : (r.janji ? tr("promise") : tr("rem_wait"))}),
      waktuPendek(r.waktu) + " · " + r.nama, "“" + r.isi + "”",
      tombolKecil(tr("growth_delete"), async () => { kabar((await kirim("/api/pengingat", {aksi: "hapus", id: r.id})).pesan); muatPengingat(); })))));
  };
  const orang = pilihOrang(), waktu = el("input", {type: "datetime-local"}), teks = el("input", {type: "text", placeholder: tr("rem_text_ph")});
  const tambah = el("button", {className: "tbl utama", type: "button", textContent: tr("add"), onclick: async () => {
    kabar((await kirim("/api/pengingat", {aksi: "tambah", user_id: orang.value, waktu: waktu.value, isi: teks.value})).pesan);
    teks.value = ""; muatPengingat(); }});
  muatPengingat();
  return kartu(tr("rem_title"), tr("rem_d"), isi,
    el("label", {className: "sub", textContent: tr("rem_add")}), el("div", {className: "form4"}, orang, waktu, teks, tambah));
}
function kartuRencana() {
  const isi = el("div", {});
  muatRencana = async () => {
    const d = await (await fetch("/api/rencana")).json().catch(() => []);
    isi.innerHTML = "";
    if (!d.length) { isi.append(el("p", {className: "kosong", textContent: tr("plans_none")})); return; }
    isi.append(el("div", {className: "daftar"}, d.map(x => {
      const aksi = [];
      if (x.status === "menunggu") aksi.push(tombolKecil(tr("dont_ask"), async () => { kabar((await kirim("/api/rencana", {aksi: "selesai", kunci: x.kunci, id: x.id})).pesan); muatRencana(); }));
      aksi.push(tombolKecil(tr("growth_delete"), async () => { kabar((await kirim("/api/rencana", {aksi: "hapus", kunci: x.kunci, id: x.id})).pesan); muatRencana(); }, true));
      return barisDaftar(el("span", {className: "chip " + (x.status === "menunggu" ? "def" : x.status === "ditanya" ? "ok" : "warn"), textContent: tr("st_" + x.status)}),
        x.tgl.split("-").reverse().join("/") + " · " + kamuKan(x.isi) + " · " + x.nama, "“" + x.kutipan + "”", ...aksi);
    })));
  };
  muatRencana();
  return kartu(tr("plans"), tr("plans_d"), isi);
}
function kartuTanggal() {
  const isi = el("div", {});
  muatTanggal = async () => {
    const d = await (await fetch("/api/tanggal")).json().catch(() => []);
    isi.innerHTML = "";
    if (!d.length) { isi.append(el("p", {className: "kosong", textContent: tr("date_none")})); return; }
    isi.append(el("div", {className: "daftar"}, d.map(x => barisDaftar(
      x.dirayakan ? el("span", {className: "chip ok", textContent: tr("date_done", x.dirayakan)}) : null,
      x.tgl.split("-").reverse().join("/") + " · " + x.isi, x.nama,
      tombolKecil(tr("growth_delete"), async () => { kabar((await kirim("/api/tanggal", {aksi: "hapus", id: x.id})).pesan); muatTanggal(); })))));
  };
  const orang = pilihOrang(), tgl = el("input", {type: "date"}), teks = el("input", {type: "text", placeholder: tr("date_text_ph")});
  const tambah = el("button", {className: "tbl utama", type: "button", textContent: tr("add"), onclick: async () => {
    if (!tgl.value) return; kabar((await kirim("/api/tanggal", {aksi: "tambah", user_id: orang.value, tgl: tgl.value.slice(5), isi: teks.value})).pesan);
    teks.value = ""; muatTanggal(); }});
  muatTanggal();
  return kartu(tr("date_title"), tr("date_d"), isi,
    el("label", {className: "sub", textContent: tr("date_add")}), el("div", {className: "form4"}, orang, tgl, teks, tambah));
}
/* ---- dashboard: hubungan & yang akan datang ---- */
let dashKunci = "";
async function muatDash() {
  const w = $("#dash-hidup"); if (!w) return;
  const r = await (await fetch("/api/ringkas?kunci=" + encodeURIComponent(dashKunci))).json().catch(() => null);
  if (!r) return;
  dashKunci = r.kunci; w.innerHTML = "";
  // Hubungan
  const kanan = el("div", {className: "kanan-h"});
  if (r.orang.length > 1) {
    const p = el("select", {}); r.orang.forEach(o => p.append(el("option", {value: o.kunci, textContent: o.nama})));
    p.value = r.kunci; p.onchange = () => { dashKunci = p.value; muatDash(); }; kanan.append(p);
  }
  kanan.append(el("a", {className: "tbl kedua kecil", href: "#memory", textContent: tr("dash_more"),
    style: "display:inline-flex;align-items:center;text-decoration:none", onclick: () => gantiOrang(r.kunci)}));
  const radar = el("div", {className: "panel-isi", style: "padding:8px 24px 0"});
  const hub = el("section", {className: "bagian"}, el("header", {}, el("h2", {textContent: tr("dash_rel")}), kanan), radar);
  if (r.statistik) {
    gambarRadar(radar, r.statistik, true);
    const f = r.perasaan, menit = f ? Math.floor((r.waktu - f.sejak) / 60) : 0;
    hub.append(el("div", {className: "lvl"},
      el("div", {}, el("b", {textContent: tr("growth_level")}), el("strong", {textContent: r.kedekatan + "/5"}), el("small", {className: "bantu", textContent: " " + tr("lvl_short")[r.kedekatan]})),
      el("div", {}, el("b", {textContent: tr("feel")}), el("span", {className: "chip " + (f ? (f.rasa === "senang" ? "ok" : "warn") : "def"),
        textContent: f ? tr("f_" + f.rasa) + " · " + tr("since", menit) : tr("f_none")}),
        f && f.alasan ? el("div", {className: "bantu", textContent: "“" + f.alasan + "”"}) : null),
      el("div", {}, el("b", {textContent: tr("st_total")}), el("strong", {textContent: r.statistik.total}))));
    hub.append(el("div", {className: "panel-isi", style: "border-top:3px solid #000"},
      el("label", {className: "sub", textContent: tr("dash_learned")}),
      (r.poin || []).length ? el("div", {className: "daftar"}, r.poin.map(p => barisDaftar(
        el("span", {className: "chip " + (p.pasti ? "ok" : "def"), textContent: tr("j_" + p.jenis)}), kamuKan(p.isi), null)))
        : el("p", {className: "kosong", textContent: tr("growth_none")})));
  } else radar.append(el("p", {className: "kosong", textContent: tr("notes_none")}));
  // Yang akan datang
  const badan = el("div", {className: "panel-isi"});
  const daftar = (judul, isi) => { badan.append(el("label", {className: "sub", textContent: judul}),
    isi.length ? el("div", {className: "daftar"}, isi) : el("p", {className: "kosong", textContent: tr("dash_nothing")})); };
  daftar(tr("dash_rem"), r.pengingat.map(x => barisDaftar(el("span", {className: "chip def", textContent: x.janji ? tr("promise") : tr("rem_wait")}),
    x.waktu - r.waktu < 3600 ? new Date(x.waktu * 1000).toLocaleTimeString([], {timeStyle: "short"}) : waktuPendek(x.waktu), "“" + x.isi + "”")));
  daftar(tr("dash_plans"), r.rencana.map(x => barisDaftar(null, x.tgl.split("-").reverse().join("/") + " · " + kamuKan(x.isi), "“" + x.kutipan + "”")));
  daftar(tr("dash_date"), r.tanggal ? [barisDaftar(el("span", {className: "chip def", textContent: tr("in_days", r.tanggal.hari)}),
    r.tanggal.tgl.split("-").reverse().join("/") + " · " + r.tanggal.isi, null)] : []);
  badan.append(el("label", {className: "sub", textContent: tr("dash_day", r.bot)}));
  if (r.hari) {
    const jam = r.hari.jam, j = r.hari.jadwal, lewat = j.filter(x => x.jam.padStart(5, "0") <= jam), nanti = j.filter(x => x.jam.padStart(5, "0") > jam);
    const kini = lewat[lewat.length - 1];
    badan.append(el("div", {className: "daftar"},
      kini ? barisDaftar(el("span", {className: "chip ok", textContent: tr("dash_now")}), kini.jam + " · " + kini.kegiatan, null) : null,
      nanti[0] ? barisDaftar(el("span", {className: "chip def", textContent: tr("dash_later")}), nanti[0].jam + " · " + nanti[0].kegiatan, null) : null),
      el("details", {style: "margin-top:10px"}, el("summary", {textContent: tr("dash_whole_day")}),
        el("ul", {}, j.map(x => el("li", {textContent: x.jam + " · " + x.kegiatan})))));
  } else badan.append(el("p", {className: "kosong", textContent: tr("dash_day_none")}));
  const akan = el("section", {className: "bagian"}, el("header", {}, el("h2", {textContent: tr("dash_next")}),
    el("div", {className: "kanan-h"}, el("a", {className: "tbl kedua kecil", href: "#care", textContent: tr("dash_more"),
      style: "display:inline-flex;align-items:center;text-decoration:none"}))), badan);
  w.append(hub, akan);
}
/* ---- kisah hidup ---- */
function kartuKisah() {
  const teks = el("textarea", {spellcheck: false, placeholder: tr("story_empty")}); teks.style.minHeight = "220px";
  const simpanBtn = el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("story_save")});
  const bukti = el("details", {}, el("summary", {textContent: tr("story_proof")}), el("ul", {}));
  muatKisah = async () => {
    const d = await (await fetch("/api/kisah")).json();
    teks.value = d.map(k => "- " + k.isi).join("\n");
    bukti.querySelector("ul").innerHTML = "";
    d.forEach(k => bukti.querySelector("ul").append(el("li", {textContent: k.isi + (k.kutipan ? "  \u2190 \u201C" + k.kutipan + "\u201D" : "") + " \u00B7 " + k.tanggal})));
  };
  simpanBtn.onclick = async () => { kabar((await kirim("/api/kisah", {teks: teks.value})).pesan); muatKisah(); };
  muatKisah();
  return kartu(tr("story"), tr("story_d"), teks, el("div", {className: "baris"}, simpanBtn), el("div", {style: "height:12px"}), bukti);
}
/* ---- data obrolan ---- */
function kartuData() {
  const ekspor = el("a", {className: "tbl kedua", href: "/api/ekspor", textContent: tr("export_btn")});
  ekspor.style.display = "inline-flex"; ekspor.style.alignItems = "center"; ekspor.style.textDecoration = "none";
  const hapus = el("button", {className: "tbl bahaya", type: "button", textContent: tr("forget_all")});
  hapus.onclick = async () => { if (confirm(tr("forget_confirm"))) kabar((await kirim("/api/lupa")).pesan); };
  return kartu(tr("data_title"), tr("data_d"), el("div", {className: "baris"}, ekspor, hapus));
}
function buatHalaman([grup, id, isi]) {
  const skema = Object.fromEntries(data.skema.map(s => [s[0], s]));
  const bagianSkema = isi.filter(x => skema[x]);
  const judulHal = tr("p_" + id);
  // Kepala kartu hanya kalau halaman punya beberapa bagian, dan judulnya tidak sama dengan judul halaman
  const pakaiKepala = s => isi.length > 1 && s[1].toLowerCase() !== judulHal.toLowerCase();
  const ket = adaTeks("p_" + id + "_d") ? tr("p_" + id + "_d") : id === "presets" ? tr("presets_d")
    : bagianSkema.length ? skema[bagianSkema[0]][2] : "";
  const h = el("div", {className: "halaman", id: "hal-" + id},
    el("div", {className: "judul-hal"}, el("small", {textContent: tr(grup)}), el("h1", {textContent: judulHal}),
      ket ? el("p", {textContent: ket}) : null));
  isi.forEach(x => {
    if (x === "@preset") h.append(bagianPreset());
    else if (x === "@test") h.append(kartuTes());
    else if (x === "@notes") h.append(kartuCatatan());
    else if (x === "@growth") h.append(kartuTumbuh());
    else if (x === "@story") h.append(kartuKisah());
    else if (x === "@data") h.append(kartuData());
    else if (x === "@reminders") h.append(kartuPengingat());
    else if (x === "@dates") h.append(kartuTanggal());
    else if (x === "@plans") h.append(kartuRencana());
    else if (x === "@orang") h.append(kartuOrang());
    else if (skema[x]) h.append(bagian(skema[x], tambahanBagian(x), pakaiKepala(skema[x])));
  });
  return h;
}
function buatNav() {
  const nav = $("#nav"); nav.innerHTML = ""; let grupLama = "";
  HALAMAN.forEach(([grup, id]) => {
    if (grup !== grupLama) { nav.append(el("div", {className: "grup", textContent: tr(grup)})); grupLama = grup; }
    const l = el("b", {className: "lencana"}); l.hidden = true;
    nav.append(el("a", {href: "#" + id, data: {h: id}}, el("span", {textContent: tr("p_" + id)}), l));
  });
}
function buka(id) {
  if (!document.getElementById("hal-" + id)) id = "dashboard";
  $$(".halaman").forEach(h => h.classList.toggle("tampil", h.id === "hal-" + id));
  $$("#nav a").forEach(a => a.classList.toggle("aktif", a.dataset.h === id));
}
window.addEventListener("hashchange", () => { buka(location.hash.slice(1)); window.scrollTo(0, 0); });
async function muat() {
  data = await (await fetch("/api/pengaturan")).json(); awal = {}; bhs = data.bahasa || "en"; terapkanBahasa();
  for (const k in kontrolSemua) delete kontrolSemua[k];
  const f = $("#form"); f.innerHTML = "";
  HALAMAN.filter(h => h[2]).forEach(h => f.append(buatHalaman(h)));
  buatNav(); buka(location.hash.slice(1)); cek(); muatDash();
}
function ubahan() {
  const n = {}; for (const [k, c] of Object.entries(kontrolSemua)) { const v = c.ambil(); if (v !== awal[k]) n[k] = v; } return n;
}
function cek() {
  const n = ubahan(), j = Object.keys(n).length, per = {};
  $$(".bidang[data-kunci]").forEach(b => {
    const u = b.dataset.kunci in n; b.classList.toggle("ubah", u);
    if (u) { const h = b.closest(".halaman").id.slice(4); per[h] = (per[h] || 0) + 1; }
  });
  $$("#nav a").forEach(a => { const l = a.querySelector(".lencana"), c = per[a.dataset.h] || 0; l.textContent = c; l.hidden = !c; });
  $("#b-jml").textContent = tr("changes", j); $("#bilah").classList.toggle("tampil", j > 0);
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
$$("#bhs button").forEach(b => b.onclick = async () => {
  if (b.dataset.b === bhs) return;
  await kirim("/api/pengaturan", {nilai: {BAHASA_UI: b.dataset.b}}); await muat(); status(); cekSistem();
});
window.addEventListener("beforeunload", e => { if (Object.keys(ubahan()).length) e.preventDefault(); });

function ind(id, teks, kelas) { const d = $(id); d.className = "ind " + (kelas || ""); d.querySelector("em").textContent = teks; }
let versiBelajar = null;
async function status() {
  try {
    const s = await (await fetch("/api/status")).json();
    if (versiBelajar !== null && s.belajar !== versiBelajar) { muatTumbuh(); muatKisah(); muatPengingat(); muatTanggal(); muatRencana(); muatDash(); }
    versiBelajar = s.belajar;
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
muat(); status(); biaya(); cekSistem(); setInterval(status, 2000); setInterval(biaya, 30000); setInterval(muatDash, 20000); setInterval(cekSistem, 15000);
</script></body></html>
"""
