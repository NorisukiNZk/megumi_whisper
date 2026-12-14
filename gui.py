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
<html lang="en" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Megumi Whisper Control Panel</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;700;800&family=DM+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<script>
try {
  const saved = localStorage.getItem("mw_theme_v2");
  if (saved === "light" || saved === "dark") document.documentElement.dataset.theme = saved;
} catch (e) {}
</script>
<style>
:root, [data-theme="light"] {
  --bg: #FFF8F1;
  --surface: #FFFFFF;
  --surface-2: #FEF1E4;
  --surface-hover: #FCE5D2;
  --border: #F0D8C4;
  --border-strong: #7F6154;
  --text: #1F1824;
  --muted: #5C4B5E;
  --accent: #D42556;
  --accent-hover: #B81B47;
  --accent-text: #C21D4C;
  --accent-warm: #F97316;
  --accent-2: #0B7A75;
  --accent-2-soft: rgba(11, 122, 117, 0.12);
  --accent-soft: rgba(212, 37, 86, 0.11);
  --accent-glow: rgba(212, 37, 86, 0.30);
  --spotlight: rgba(212, 37, 86, 0.11);
  --on-accent: #FFFFFF;
  --ok: #0B7A75;
  --ok-soft: rgba(11, 122, 117, 0.12);
  --warn: #9A4E00;
  --warn-badge: #FFB703;
  --on-warn: #1F1824;
  --warn-soft: rgba(255, 183, 3, 0.22);
  --warn-bg: #FEF4D6;
  --err: #C81E3A;
  --on-err: #FFFFFF;
  --err-soft: rgba(200, 30, 58, 0.11);
  --focus: #C21D4C;
  --log-bg: #1D1826;
  --log-text: #FFF8F1;
  --dock-bg: rgba(255, 255, 255, 0.90);
  --shadow-overlay: 0 14px 36px rgba(31, 24, 36, 0.16);
  --radar-fill: rgba(212, 37, 86, 0.22);
  --radar-grid: #DFC7B4;
  --font-display: "Bricolage Grotesque", system-ui, "Segoe UI", sans-serif;
  --font-body: "DM Sans", system-ui, "Segoe UI", sans-serif;
  --font-mono: "IBM Plex Mono", Consolas, monospace;
  --r-sm: 6px;
  --r-md: 10px;
  --r-lg: 14px;
  --r-xl: 18px;
  --spring: cubic-bezier(0.34, 1.56, 0.64, 1);
  --ease: cubic-bezier(0.22, 1, 0.36, 1);
  color-scheme: light;
}
[data-theme="dark"] {
  --bg: #171424;
  --surface: #221D33;
  --surface-2: #2C2642;
  --surface-hover: #383054;
  --border: #433A63;
  --border-strong: #9389B5;
  --text: #FFF9F5;
  --muted: #D2CBE6;
  --accent: #D42556;
  --accent-hover: #B81B47;
  --accent-text: #FF7CA1;
  --accent-warm: #FB923C;
  --accent-2: #2EE6C5;
  --accent-2-soft: rgba(46, 230, 197, 0.14);
  --accent-soft: rgba(212, 37, 86, 0.22);
  --accent-glow: rgba(255, 124, 161, 0.36);
  --spotlight: rgba(255, 124, 161, 0.15);
  --on-accent: #FFF9F5;
  --ok: #2EE6C5;
  --ok-soft: rgba(46, 230, 197, 0.14);
  --warn: #FFC857;
  --warn-badge: #FFC857;
  --on-warn: #171424;
  --warn-soft: rgba(255, 200, 87, 0.16);
  --warn-bg: #32262E;
  --err: #FF7087;
  --on-err: #171424;
  --err-soft: rgba(255, 112, 135, 0.17);
  --focus: #FF7CA1;
  --log-bg: #110E1C;
  --log-text: #FFF9F5;
  --dock-bg: rgba(34, 29, 51, 0.90);
  --shadow-overlay: 0 14px 36px rgba(0, 0, 0, 0.48);
  --radar-fill: rgba(255, 124, 161, 0.26);
  --radar-grid: #524877;
  color-scheme: dark;
}

*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; scroll-padding-top: 84px; }
body {
  margin: 0; min-height: 100dvh;
  background: var(--bg); color: var(--text);
  font: 15px/1.55 var(--font-body);
  -webkit-font-smoothing: antialiased;
  overflow-x: clip;
  transition: background-color 0.25s var(--ease), color 0.25s var(--ease);
}

/* Pointer cursor base layer (R-39) */
a[href], button, summary, select, label[for],
label:has(> input[type="checkbox"], > input[type="radio"]),
[role="button"], [role="link"], [role="tab"], [role="radio"], [role="switch"],
input[type="checkbox"], input[type="radio"], input[type="range"] { cursor: pointer; }
:disabled, [aria-disabled="true"] { cursor: not-allowed !important; }
input[type="text"], input[type="password"], input[type="search"], input[type="date"], input[type="datetime-local"], textarea { cursor: text; }

:focus-visible { outline: 2.5px solid var(--focus); outline-offset: 2px; }
.sr-only {
  position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
  overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;
}
.skip-link {
  position: absolute; left: 12px; top: -64px; z-index: 120;
  background: var(--accent); color: var(--on-accent);
  padding: 10px 16px; border-radius: var(--r-md);
  font: 600 14px/1 var(--font-body); text-decoration: none;
  transition: top 0.18s var(--ease);
}
.skip-link:focus { top: 12px; }

/* ---------- Top Studio Header ---------- */
.topbar {
  position: sticky; top: 0; z-index: 40;
  display: flex; align-items: center; gap: 14px;
  min-height: 68px; padding: 10px 20px;
  background: var(--surface); border-bottom: 1.5px solid var(--border);
}
.topbar::before {
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, var(--accent) 0%, var(--warn-badge) 50%, var(--accent-2) 100%);
  pointer-events: none;
}
.menu-btn {
  display: none; align-items: center; gap: 8px;
  min-height: 44px; padding: 0 12px;
  background: var(--surface-2); color: var(--text);
  border: 1.5px solid var(--border-strong); border-radius: var(--r-md);
  font: 600 14px/1 var(--font-body);
  transition: transform 0.2s var(--spring), background-color 0.18s var(--ease), border-color 0.18s var(--ease);
}
.menu-btn:hover { background: var(--surface-hover); border-color: var(--accent-text); transform: translateY(-1px); }
.menu-btn:active { transform: scale(0.96); }

.brand {
  display: flex; align-items: center; gap: 12px;
  background: transparent; border: 0; padding: 4px 8px 4px 4px;
  border-radius: var(--r-md); color: inherit; text-align: left; text-decoration: none;
  transition: transform 0.28s var(--spring), background-color 0.2s var(--ease);
}
.brand:hover { background: var(--surface-2); transform: translateY(-1px); }
.brand:active { transform: scale(0.98); }
.brand-avatar {
  position: relative; width: 42px; height: 42px; flex: none;
  border-radius: var(--r-md); overflow: hidden;
  border: 2px solid var(--border-strong); background: var(--accent-soft);
  display: grid; place-items: center;
  font: 800 17px/1 var(--font-display); color: var(--accent-text);
  transition: transform 0.35s var(--spring), border-color 0.2s var(--ease);
}
.brand:hover .brand-avatar { transform: rotate(-7deg) scale(1.1); border-color: var(--accent-text); }
.brand-avatar.boing { animation: brandBoing 0.5s var(--spring); }
.brand-avatar img { width: 42px; height: 42px; object-fit: cover; display: block; }
.brand-text h1 {
  margin: 0; font: 800 clamp(17px, 1.5vw, 20px)/1.1 var(--font-display);
  letter-spacing: -0.02em; color: var(--text);
}
.brand-text span { display: block; margin-top: 2px; font: 500 12px/1.2 var(--font-body); color: var(--muted); }

.telemetry-strip { display: flex; align-items: center; gap: 8px; margin-left: 6px; min-width: 0; }
.tele-pill {
  display: inline-flex; align-items: center; gap: 7px;
  min-height: 36px; padding: 6px 11px;
  background: var(--surface-2); color: var(--text);
  border: 1.5px solid var(--border); border-radius: var(--r-md);
  font: 500 13px/1.2 var(--font-body); max-width: 200px; text-decoration: none;
  transition: transform 0.24s var(--spring), border-color 0.18s var(--ease), background-color 0.18s var(--ease);
}
.tele-pill:hover { transform: translateY(-2px); border-color: var(--border-strong); background: var(--surface-hover); }
.tele-pill:active { transform: scale(0.97); }
.tele-pill .dot {
  width: 8px; height: 8px; border-radius: 50%; flex: none;
  background: var(--border-strong); transition: transform 0.25s var(--spring), background-color 0.2s var(--ease);
}
.tele-pill.on .dot { background: var(--ok); }
.tele-pill.warn .dot { background: var(--warn-badge); }
.tele-pill.err .dot { background: var(--err); }
.tele-pill:hover .dot { transform: scale(1.3); }
.tele-pill .k { color: var(--muted); font-size: 11px; font-weight: 700; flex: none; }
.tele-pill em { font-style: normal; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.header-actions { display: flex; align-items: center; gap: 10px; margin-left: auto; }
.search-wrap { position: relative; display: flex; align-items: center; width: clamp(180px, 20vw, 270px); }
.search-wrap svg.s-ico {
  position: absolute; left: 12px; width: 16px; height: 16px; color: var(--muted); pointer-events: none;
  transition: color 0.18s var(--ease), transform 0.25s var(--spring);
}
.search-wrap:focus-within svg.s-ico { color: var(--accent-text); transform: scale(1.1); }
.search-wrap input {
  width: 100%; min-height: 40px; padding: 8px 60px 8px 36px;
  background: var(--surface-2); color: var(--text);
  border: 1.5px solid var(--border-strong); border-radius: var(--r-md);
  font: 500 14px/1.3 var(--font-body);
  transition: border-color 0.2s var(--ease), background-color 0.2s var(--ease);
}
.search-wrap input::placeholder { color: var(--muted); }
.search-wrap input:hover { background: var(--surface-hover); }
.search-wrap input:focus { border-color: var(--focus); background: var(--surface); }
.search-kbd {
  position: absolute; right: 10px; padding: 2px 6px; border-radius: var(--r-sm);
  border: 1px solid var(--border-strong); background: var(--surface);
  color: var(--muted); font: 500 11px/1.3 var(--font-mono); pointer-events: none;
}
.search-clear {
  position: absolute; right: 6px; display: none; align-items: center; justify-content: center;
  width: 28px; height: 28px; border: 0; border-radius: var(--r-sm);
  background: var(--surface-hover); color: var(--text);
}
.search-wrap.has-val .search-kbd { display: none; }
.search-wrap.has-val .search-clear { display: inline-flex; }
.search-clear:hover { background: var(--accent); color: var(--on-accent); }

.icon-btn {
  position: relative;
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  min-width: 40px; min-height: 40px; padding: 0 10px;
  background: var(--surface-2); color: var(--text);
  border: 1.5px solid var(--border-strong); border-radius: var(--r-md);
  font: 600 13px/1 var(--font-body);
  transition: transform 0.25s var(--spring), background-color 0.18s var(--ease), border-color 0.18s var(--ease);
}
.icon-btn:hover { background: var(--surface-hover); border-color: var(--accent-text); transform: translateY(-2px); }
.icon-btn:active { transform: scale(0.94); }
.icon-btn svg { width: 18px; height: 18px; transition: transform 0.35s var(--spring); }
.icon-btn:hover svg { transform: rotate(18deg) scale(1.12); }

/* Notification Bell & Popover Center */
.notif-wrap { position: relative; }
.notif-btn:hover svg { transform: rotate(-16deg) scale(1.14); }
.notif-btn.ring svg { animation: bellRing 0.56s var(--spring); }
.notif-badge {
  position: absolute; top: -6px; right: -6px;
  min-width: 20px; height: 20px; padding: 0 5px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 999px; background: var(--accent); color: var(--on-accent);
  border: 2px solid var(--surface);
  font: 700 10px/1 var(--font-mono);
  animation: badgePop 0.32s var(--spring);
}
.notif-badge[hidden] { display: none; }
.notif-pop {
  position: absolute; top: calc(100% + 10px); right: 0; z-index: 90;
  width: min(390px, calc(100vw - 24px)); max-height: 460px;
  display: flex; flex-direction: column;
  background: var(--surface); color: var(--text);
  border: 1.5px solid var(--border-strong); border-radius: var(--r-xl);
  box-shadow: var(--shadow-overlay); overflow: hidden;
  transform-origin: top right; animation: popDrop 0.28s var(--spring);
}
.notif-pop[hidden] { display: none; }
.notif-head {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 13px 16px; border-bottom: 1.5px solid var(--border); background: var(--surface-2);
}
.notif-head strong { font: 800 15px/1.2 var(--font-display); }
.notif-head-actions { display: flex; align-items: center; gap: 6px; }
.notif-close { min-width: 34px; min-height: 34px; padding: 0; }
.notif-list {
  overflow-y: auto; padding: 8px; display: flex; flex-direction: column; gap: 6px;
}
.notif-item {
  display: flex; align-items: flex-start; gap: 10px;
  padding: 10px 12px; border-radius: var(--r-md);
  background: var(--surface-2); border: 1px solid var(--border);
  transition: transform 0.22s var(--spring), border-color 0.18s var(--ease), background-color 0.18s var(--ease);
}
.notif-item:hover { transform: translateX(3px); border-color: var(--border-strong); background: var(--surface-hover); }
.notif-item.unread { border-left: 3.5px solid var(--accent); }
.notif-ico {
  width: 30px; height: 30px; flex: none; border-radius: var(--r-sm);
  display: grid; place-items: center;
}
.notif-ico svg { width: 16px; height: 16px; }
.notif-ico.success { background: var(--ok-soft); color: var(--ok); }
.notif-ico.info { background: var(--accent-soft); color: var(--accent-text); }
.notif-ico.warn { background: var(--warn-soft); color: var(--warn); }
.notif-ico.error { background: var(--err-soft); color: var(--err); }
.notif-body { flex: 1; min-width: 0; }
.notif-top { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.notif-top b { font: 700 13px/1.25 var(--font-body); color: var(--text); }
.notif-top time { font: 500 11px/1 var(--font-mono); color: var(--muted); flex: none; }
.notif-body p { margin: 3px 0 0; font: 400 12.5px/1.4 var(--font-body); color: var(--muted); overflow-wrap: anywhere; }
.notif-empty {
  padding: 26px 16px; text-align: center; font: 500 13px/1.5 var(--font-body); color: var(--muted);
}

.lang-switch {
  display: inline-flex; padding: 3px;
  background: var(--surface-2); border: 1.5px solid var(--border-strong); border-radius: var(--r-md);
}
.lang-switch button {
  min-width: 40px; min-height: 32px; padding: 0 10px;
  border: 0; border-radius: var(--r-sm); background: transparent; color: var(--muted);
  font: 700 12px/1 var(--font-mono);
  transition: color 0.18s var(--ease), background-color 0.18s var(--ease), transform 0.2s var(--spring);
}
.lang-switch button:hover { color: var(--text); }
.lang-switch button.pilih { background: var(--accent); color: var(--on-accent); transform: scale(1.03); }

/* ---------- Studio Shell ---------- */
.app-shell {
  display: grid; grid-template-columns: 256px minmax(0, 1fr);
  align-items: start; min-height: calc(100dvh - 68px);
  transition: grid-template-columns 0.28s var(--ease);
}
.app-shell.rail-collapsed { grid-template-columns: 74px minmax(0, 1fr); }

.drawer-backdrop { display: none; position: fixed; inset: 0; z-index: 50; background: rgba(0, 0, 0, 0.52); }
.drawer-backdrop.open { display: block; }

/* ---------- Designed Left Navigation Rail ---------- */
.rail {
  position: sticky; top: 68px; height: calc(100dvh - 68px);
  overflow-y: auto; overflow-x: hidden;
  padding: 14px 12px 96px; background: var(--surface);
  border-right: 1.5px solid var(--border);
  display: flex; flex-direction: column; gap: 12px;
}
.rail-head { display: flex; align-items: center; justify-content: space-between; padding: 2px 4px; }
.rail-head-label { font: 700 12px/1 var(--font-body); color: var(--muted); padding-left: 8px; }
.rail-collapse-btn {
  display: inline-flex; align-items: center; justify-content: center; width: 34px; height: 34px;
  background: var(--surface-2); color: var(--text);
  border: 1.5px solid var(--border); border-radius: var(--r-sm);
  transition: transform 0.24s var(--spring), border-color 0.18s var(--ease), background-color 0.18s var(--ease);
}
.rail-collapse-btn:hover { background: var(--surface-hover); border-color: var(--border-strong); transform: scale(1.06); }
.rail-collapse-btn:active { transform: scale(0.94); }
.rail-collapse-btn svg { width: 16px; height: 16px; transition: transform 0.25s var(--ease); }
.app-shell.rail-collapsed .rail-collapse-btn svg { transform: rotate(180deg); }
.rail-close-mobile { display: none; }

nav#nav { display: flex; flex-direction: column; gap: 10px; }
.nav-group { display: flex; flex-direction: column; gap: 3px; }
.nav-group-label {
  padding: 6px 10px 3px; font: 700 11px/1.2 var(--font-body); color: var(--muted);
  letter-spacing: 0.04em; text-transform: uppercase;
}
.nav-item {
  position: relative; display: flex; align-items: center; gap: 11px;
  width: 100%; min-height: 42px; padding: 8px 12px;
  background: transparent; color: var(--text); text-decoration: none;
  border: 1.5px solid transparent; border-radius: var(--r-md);
  font: 500 14px/1.25 var(--font-body);
  transition: transform 0.24s var(--spring), background-color 0.18s var(--ease), border-color 0.18s var(--ease);
}
.nav-item svg {
  width: 18px; height: 18px; flex: none; color: var(--muted);
  transition: transform 0.28s var(--spring), color 0.18s var(--ease);
}
.nav-item:hover { background: var(--surface-2); transform: translateX(4px); }
.nav-item:hover svg { color: var(--accent-text); transform: scale(1.12) rotate(-5deg); }
.nav-item:active { transform: translateX(2px) scale(0.98); }
.nav-item.aktif {
  background: var(--accent-soft); border-color: var(--accent);
  color: var(--text); font-weight: 700;
}
.nav-item.aktif::before {
  content: ""; position: absolute; left: 4px; top: 8px; bottom: 8px; width: 4px;
  border-radius: 3px; background: var(--accent);
}
.nav-item.aktif svg { color: var(--accent-text); }
.nav-label { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lencana {
  min-width: 22px; height: 22px; padding: 0 6px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: var(--r-sm); background: var(--warn-badge); color: var(--on-warn);
  font: 700 11px/1 var(--font-mono); animation: badgePop 0.3s var(--spring);
}
.lencana[hidden] { display: none; }

.app-shell.rail-collapsed .rail { padding: 14px 10px 96px; align-items: center; }
.app-shell.rail-collapsed .rail-head { justify-content: center; width: 100%; }
.app-shell.rail-collapsed .rail-head-label,
.app-shell.rail-collapsed .nav-group-label,
.app-shell.rail-collapsed .nav-label { display: none; }
.app-shell.rail-collapsed .nav-group { width: 100%; align-items: center; }
.app-shell.rail-collapsed .nav-item { width: 48px; height: 48px; padding: 0; justify-content: center; }
.app-shell.rail-collapsed .nav-item:hover { transform: scale(1.07); }
.app-shell.rail-collapsed .lencana { position: absolute; top: 2px; right: 2px; min-width: 18px; height: 18px; font-size: 10px; }

/* ---------- Main Workspace ---------- */
main {
  padding: 26px clamp(18px, 3vw, 44px) 136px;
  min-width: 0; max-width: 1320px; width: 100%;
  display: flex; flex-direction: column; gap: 22px;
}
.halaman { display: none; flex-direction: column; gap: 22px; }
.halaman.tampil { display: flex; animation: cardRise 0.32s var(--ease) both; }
.stagger-in { animation: cardRise 0.38s var(--spring) calc(var(--stagger, 0) * 34ms) both; }

.judul-hal {
  display: flex; flex-direction: column; gap: 5px;
  padding-bottom: 16px; border-bottom: 1.5px solid var(--border);
}
.judul-hal small {
  font: 700 12px/1.2 var(--font-body); color: var(--accent-2);
  text-transform: uppercase; letter-spacing: 0.05em;
}
.judul-hal h2 {
  margin: 0; font: 800 clamp(24px, 2.6vw, 34px)/1.12 var(--font-display);
  letter-spacing: -0.025em;
}
.judul-hal p { margin: 2px 0 0; font-size: 15px; color: var(--muted); max-width: 70ch; }

/* Loading & Error states (R-27) */
.state-card {
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  padding: 18px 20px; border-radius: var(--r-lg);
  background: var(--surface); border: 1.5px solid var(--border-strong);
}
.state-card.err { border-color: var(--err); background: var(--err-soft); }
.state-card strong { display: block; font: 700 15px/1.3 var(--font-display); }
.state-card p { margin: 4px 0 0; font-size: 13px; color: var(--muted); }
.state-card.err p { color: var(--text); }
.loader-bars { display: inline-flex; align-items: flex-end; gap: 4px; height: 22px; flex: none; }
.loader-bars i {
  display: block; width: 4px; height: 10px; border-radius: 2px; background: var(--accent-text);
  animation: wavePulse 0.9s ease-in-out infinite;
}
.loader-bars i:nth-child(even) { background: var(--accent-2); }
.loader-bars i:nth-child(2) { animation-delay: 0.15s; }
.loader-bars i:nth-child(3) { animation-delay: 0.3s; }
.loader-bars i:nth-child(4) { animation-delay: 0.45s; }

/* Cards & Sections */
.bagian {
  background: var(--surface); border: 1.5px solid var(--border);
  border-radius: var(--r-xl); overflow: hidden;
}
.bagian > header {
  display: flex; align-items: center; justify-content: space-between;
  gap: 14px; flex-wrap: wrap;
  padding: 18px 22px; border-bottom: 1.5px solid var(--border);
}
.sec-head-left { display: flex; align-items: center; gap: 12px; min-width: 0; }
.sec-icon {
  width: 38px; height: 38px; flex: none; border-radius: var(--r-md);
  background: var(--accent-2-soft); color: var(--accent-2);
  border: 1.5px solid var(--border); display: grid; place-items: center;
  transition: transform 0.3s var(--spring), background-color 0.2s var(--ease), color 0.2s var(--ease);
}
.bagian:hover .sec-icon { transform: rotate(-6deg) scale(1.08); background: var(--accent-soft); color: var(--accent-text); }
.sec-icon svg { width: 19px; height: 19px; }
.bagian > header h3 {
  margin: 0; font: 800 clamp(17px, 1.7vw, 20px)/1.2 var(--font-display);
  letter-spacing: -0.015em;
}
.bagian > header p { margin: 2px 0 0; font-size: 13px; color: var(--muted); max-width: 60ch; }
.kanan-h { margin-left: auto; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.kanan-h select { width: auto; min-width: 150px; min-height: 36px; padding: 6px 34px 6px 11px; font-size: 13px; }
.panel-isi { padding: 20px 22px; display: flex; flex-direction: column; gap: 14px; }
.baris { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.dua { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; align-items: start; }

/* Telemetry Grid (Asymmetric Overview) */
.kartu4 {
  display: grid; grid-template-columns: 1.25fr 1.25fr 1fr 0.85fr;
  gap: 12px; padding: 18px 22px;
}
.metric-tile {
  --mx: 50%; --my: 50%; --rx: 0deg; --ry: 0deg;
  position: relative; overflow: hidden;
  padding: 15px 16px; border-radius: var(--r-lg);
  background: var(--surface-2); border: 1.5px solid var(--border);
  transform-style: preserve-3d;
  transition: transform 0.26s var(--spring), border-color 0.2s var(--ease), background-color 0.2s var(--ease);
}
.metric-tile::before {
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, var(--accent), var(--warn-badge), var(--accent-2));
  transform: scaleX(0); transform-origin: left;
  transition: transform 0.32s var(--ease);
}
.metric-tile::after {
  content: ""; position: absolute; inset: 0; pointer-events: none; opacity: 0;
  background: radial-gradient(240px circle at var(--mx) var(--my), var(--spotlight), transparent 65%);
  transition: opacity 0.25s var(--ease);
}
.metric-tile:hover {
  transform: perspective(760px) rotateX(var(--rx)) rotateY(var(--ry)) translateY(-5px) scale(1.015);
  border-color: var(--accent-text); background: var(--surface-hover);
}
.metric-tile:hover::before { transform: scaleX(1); }
.metric-tile:hover::after { opacity: 1; }
.metric-tile .m-head {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  font: 700 12px/1.2 var(--font-body); color: var(--muted);
}
.metric-tile .m-head svg {
  width: 16px; height: 16px; color: var(--accent-2);
  transition: transform 0.3s var(--spring), color 0.2s var(--ease);
}
.metric-tile:hover .m-head svg { transform: scale(1.22) rotate(-10deg); color: var(--accent-text); }
.metric-tile strong {
  display: block; margin-top: 8px;
  font: 600 16px/1.3 var(--font-mono); color: var(--text); overflow-wrap: anywhere;
}
.metric-tile small { display: block; margin-top: 4px; font: 500 12px/1.3 var(--font-body); color: var(--muted); }

/* System Check Strip */
.cek-wrap { padding: 14px 22px 18px; border-top: 1.5px solid var(--border); }
.cek-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.cek-label { font: 700 12px/1.2 var(--font-body); color: var(--muted); }
#cek { display: flex; gap: 8px; flex-wrap: wrap; }
.chip-btn {
  position: relative; overflow: hidden;
  display: inline-flex; align-items: center; gap: 6px;
  min-height: 34px; padding: 4px 11px; border-radius: var(--r-sm);
  border: 1.5px solid currentColor; background: var(--surface-2);
  font: 600 12px/1.2 var(--font-body);
  transition: transform 0.24s var(--spring), background-color 0.18s var(--ease);
}
.chip-btn:hover { transform: translateY(-2px) scale(1.05); }
.chip-btn:active { transform: scale(0.95); }
.chip-btn.ok { color: var(--ok); background: var(--ok-soft); }
.chip-btn.warn { color: var(--warn); background: var(--warn-soft); }
.chip-btn.err { color: var(--err); background: var(--err-soft); }
.chip-btn.selected { box-shadow: inset 0 0 0 1.5px currentColor; }
.health-detail {
  margin-top: 10px; padding: 10px 14px; border-radius: var(--r-md);
  background: var(--surface-2); border: 1.5px solid var(--border);
  font-size: 13px; color: var(--text);
  display: none; align-items: center; justify-content: space-between; gap: 12px;
}
.health-detail.show { display: flex; animation: slideIn 0.22s var(--ease); }

/* Preset Cards Deck */
.preset-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 14px; padding: 20px 22px;
}
.preset-card {
  --mx: 50%; --my: 50%; --rx: 0deg; --ry: 0deg;
  position: relative; overflow: hidden;
  display: flex; flex-direction: column; gap: 10px; padding: 18px;
  border-radius: var(--r-lg); background: var(--surface-2); border: 1.5px solid var(--border);
  transform-style: preserve-3d;
  transition: transform 0.28s var(--spring), border-color 0.2s var(--ease), background-color 0.2s var(--ease);
}
.preset-card::before {
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, var(--accent), var(--warn-badge), var(--accent-2));
  transform: scaleX(0); transform-origin: left;
  transition: transform 0.34s var(--ease);
}
.preset-card::after {
  content: ""; position: absolute; inset: 0; pointer-events: none; opacity: 0;
  background: radial-gradient(280px circle at var(--mx) var(--my), var(--spotlight), transparent 65%);
  transition: opacity 0.25s var(--ease);
}
.preset-card:hover, .preset-card:focus-within {
  transform: perspective(760px) rotateX(var(--rx)) rotateY(var(--ry)) translateY(-6px) scale(1.015);
  border-color: var(--accent-text); background: var(--surface-hover);
}
.preset-card:hover::before, .preset-card:focus-within::before, .preset-card.applied::before { transform: scaleX(1); }
.preset-card:hover::after { opacity: 1; }
.preset-card.applied { border-color: var(--accent); background: var(--accent-soft); }
.preset-card strong { font: 800 17px/1.2 var(--font-display); }
.preset-card p { margin: 0; font-size: 13px; line-height: 1.48; color: var(--muted); flex: 1; }
.preset-tags { display: flex; flex-wrap: wrap; gap: 6px; }
.preset-tag {
  padding: 3px 8px; border-radius: var(--r-sm);
  background: var(--surface); border: 1px solid var(--border);
  font: 500 11px/1.3 var(--font-mono); color: var(--muted);
  transition: transform 0.24s var(--spring), border-color 0.18s var(--ease), color 0.18s var(--ease);
}
.preset-card:hover .preset-tag { border-color: var(--border-strong); color: var(--text); transform: translateY(-1px); }
.preset-card .tbl { width: 100%; margin-top: 4px; }

/* Settings Grid & Field Cards */
.isi { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; padding: 20px 22px; }
.bidang {
  position: relative; overflow: hidden; display: flex; flex-direction: column; gap: 8px;
  padding: 16px 18px; min-width: 0;
  background: var(--surface-2); border: 1.5px solid var(--border); border-radius: var(--r-lg);
  transition: transform 0.26s var(--spring), border-color 0.2s var(--ease), background-color 0.2s var(--ease);
}
.bidang::before {
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, var(--accent), var(--warn-badge), var(--accent-2));
  transform: scaleX(0); transform-origin: left;
  transition: transform 0.32s var(--ease);
}
.bidang:hover { border-color: var(--border-strong); background: var(--surface-hover); transform: translateY(-3px); }
.bidang:hover::before, .bidang:focus-within::before, .bidang.ubah::before { transform: scaleX(1); }
.bidang:focus-within { border-color: var(--focus); }
.bidang.penuh { grid-column: 1 / -1; }
.bidang.ubah { background: var(--warn-bg); border-color: var(--warn); }
.bidang-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.judul { display: block; font: 700 14px/1.3 var(--font-body); color: var(--text); }
.mod-tag {
  display: none; padding: 2px 7px; border-radius: var(--r-sm);
  background: var(--warn-badge); color: var(--on-warn);
  font: 700 10px/1.3 var(--font-mono); text-transform: uppercase;
}
.bidang.ubah .mod-tag { display: inline-block; animation: badgePop 0.28s var(--spring); }
.sec-crumb {
  display: inline-block; padding: 2px 8px; border-radius: var(--r-sm);
  background: var(--accent-2-soft); color: var(--accent-2); font: 600 11px/1.3 var(--font-body);
}
.bantu { font: 400 13px/1.48 var(--font-body); color: var(--muted); }
.sub {
  display: block; font: 800 13px/1.3 var(--font-display); color: var(--text);
  text-transform: uppercase; letter-spacing: 0.04em; margin: 14px 0 4px;
}
.sub:first-child { margin-top: 0; }

/* Inputs, Selects, Textarea */
input[type="date"], input[type="datetime-local"], input[type="text"], input[type="password"], input[type="search"], select, textarea {
  width: 100%; min-height: 44px; padding: 10px 13px;
  background: var(--surface); color: var(--text);
  border: 1.5px solid var(--border-strong); border-radius: var(--r-md);
  font: 500 14px/1.45 var(--font-mono);
  transition: border-color 0.18s var(--ease), background-color 0.18s var(--ease);
}
input:hover:not(:disabled), select:hover:not(:disabled), textarea:hover:not(:disabled) { border-color: var(--accent-text); }
input::placeholder, textarea::placeholder { color: var(--muted); font-family: var(--font-body); }
select {
  appearance: none; padding-right: 38px;
  background-image: linear-gradient(45deg, transparent 50%, var(--text) 50%),
                    linear-gradient(135deg, var(--text) 50%, transparent 50%);
  background-position: calc(100% - 19px) 50%, calc(100% - 13px) 50%;
  background-size: 6px 6px; background-repeat: no-repeat;
}
textarea { min-height: 240px; resize: vertical; font: 400 14px/1.65 var(--font-body); }
.secret-row, .voice-row { display: flex; gap: 8px; align-items: stretch; }
.secret-row input, .voice-row select { flex: 1; min-width: 0; }
.field-meta-row { font: 500 12px/1.3 var(--font-mono); color: var(--muted); }

/* Expressive Spring Toggle Switch */
.saklar { display: inline-flex; align-items: center; gap: 12px; min-height: 44px; width: fit-content; user-select: none; }
.saklar input { position: absolute; opacity: 0; width: 1px; height: 1px; }
.saklar .rel {
  position: relative; width: 58px; height: 32px; flex: none; border-radius: 999px;
  background: var(--surface); border: 2px solid var(--border-strong);
  transition: background-color 0.24s var(--ease), border-color 0.24s var(--ease), transform 0.2s var(--spring);
}
.saklar:hover .rel { border-color: var(--accent-text); transform: scale(1.06); }
.saklar:active .rel { transform: scale(0.94); }
.saklar .rel::before {
  content: ""; position: absolute; inset: -4px; border-radius: 999px;
  border: 2.5px solid var(--accent); opacity: 0; pointer-events: none;
}
.saklar.popping .rel::before { animation: togglePop 0.46s var(--ease); }
.saklar .rel::after {
  content: ""; position: absolute; top: 3px; left: 3px; width: 22px; height: 22px;
  border-radius: 50%; background: var(--muted);
  transition: transform 0.34s var(--spring), background-color 0.2s var(--ease), width 0.16s var(--ease);
}
.saklar:active .rel::after { width: 26px; }
.saklar input:checked + .rel { background: var(--accent); border-color: var(--accent); }
.saklar input:checked + .rel::after { transform: translateX(26px); background: var(--on-accent); }
.saklar:active input:checked + .rel::after { transform: translateX(22px); }
.saklar input:focus-visible + .rel { outline: 2.5px solid var(--focus); outline-offset: 3px; }
.saklar .teks { font: 700 13px/1 var(--font-mono); min-width: 34px; color: var(--muted); }
.saklar input:checked ~ .teks { color: var(--text); }

/* Sliding-Pill Segmented Control */
.segmen {
  position: relative; display: inline-flex; flex-wrap: wrap; gap: 4px;
  padding: 4px; max-width: 100%;
  background: var(--surface); border: 1.5px solid var(--border-strong); border-radius: var(--r-md);
}
.segmen .seg-thumb {
  position: absolute; top: 4px; left: 0; height: calc(100% - 8px);
  border-radius: var(--r-sm); background: var(--accent);
  transition: transform 0.34s var(--spring), width 0.3s var(--spring), opacity 0.15s;
  pointer-events: none; z-index: 0;
}
.segmen[data-wrapped="1"] .seg-thumb { opacity: 0; }
.segmen button {
  position: relative; z-index: 1; min-height: 36px; padding: 6px 13px;
  border: 0; border-radius: var(--r-sm); background: transparent; color: var(--muted);
  font: 600 13px/1.1 var(--font-mono);
  transition: color 0.2s var(--ease), transform 0.2s var(--spring), background-color 0.18s var(--ease);
}
.segmen button:hover { color: var(--text); }
.segmen button:active { transform: scale(0.95); }
.segmen button.pilih { color: var(--on-accent); }
.segmen[data-wrapped="1"] button.pilih { background: var(--accent); }

/* Studio Fader / Range Slider with Step Buttons */
.geser { display: grid; grid-template-columns: auto minmax(0, 1fr) auto auto; align-items: center; gap: 8px; }
.step-btn {
  width: 34px; height: 34px; display: grid; place-items: center;
  border-radius: var(--r-sm); background: var(--surface); color: var(--text);
  border: 1.5px solid var(--border-strong); font: 700 16px/1 var(--font-mono);
  transition: transform 0.2s var(--spring), border-color 0.16s var(--ease), background-color 0.16s var(--ease);
}
.step-btn:hover { border-color: var(--accent-text); background: var(--surface-hover); transform: scale(1.08); }
.step-btn:active { transform: scale(0.9); }

input[type="range"] { --pct: 50%; appearance: none; width: 100%; height: 34px; margin: 0; background: transparent; }
input[type="range"]::-webkit-slider-runnable-track {
  height: 8px; border-radius: 999px;
  background: linear-gradient(to right, var(--accent) 0%, var(--accent-warm) var(--pct), var(--surface) var(--pct), var(--surface) 100%);
  border: 1px solid var(--border-strong);
}
input[type="range"]::-moz-range-track { height: 8px; border-radius: 999px; background: var(--surface); border: 1px solid var(--border-strong); }
input[type="range"]::-moz-range-progress { height: 8px; border-radius: 999px; background: var(--accent); }
input[type="range"]::-webkit-slider-thumb {
  appearance: none; width: 22px; height: 22px; margin-top: -8px;
  border-radius: 50%; background: var(--on-accent); border: 3px solid var(--accent);
  transition: transform 0.24s var(--spring), box-shadow 0.2s var(--ease);
}
input[type="range"]:hover::-webkit-slider-thumb { transform: scale(1.2); box-shadow: 0 0 0 6px var(--accent-soft); }
input[type="range"]:active::-webkit-slider-thumb { transform: scale(1.28); box-shadow: 0 0 0 8px var(--accent-soft); }
input[type="range"]::-moz-range-thumb {
  width: 18px; height: 18px; border-radius: 50%; background: var(--on-accent); border: 3px solid var(--accent);
  transition: transform 0.24s var(--spring), box-shadow 0.2s var(--ease);
}
input[type="range"]:hover::-moz-range-thumb { transform: scale(1.18); box-shadow: 0 0 0 6px var(--accent-soft); }
.nilai-wrap { display: flex; align-items: center; gap: 6px; }
.nilai {
  min-width: 72px; text-align: center; padding: 5px 9px; border-radius: var(--r-sm);
  background: var(--surface); border: 1.5px solid var(--border-strong);
  font: 600 13px/1.2 var(--font-mono); color: var(--text);
}
.nilai.pop { animation: badgePop 0.25s var(--spring); }
.mood-hint { font: 600 12px/1.2 var(--font-body); color: var(--accent-text); margin-top: 2px; }

/* Collapsible Advanced Drawer (Voice providers) */
.adv-drawer {
  grid-column: 1 / -1; border: 1.5px solid var(--border);
  border-radius: var(--r-lg); background: var(--surface); overflow: hidden;
}
.adv-drawer > summary {
  list-style: none; display: flex; align-items: center; justify-content: space-between;
  gap: 12px; min-height: 50px; padding: 12px 18px;
  font: 700 14px/1.3 var(--font-display); color: var(--text);
  transition: background-color 0.18s var(--ease);
}
.adv-drawer > summary::-webkit-details-marker { display: none; }
.adv-drawer > summary:hover { background: var(--surface-2); }
.adv-drawer > summary .adv-right { display: flex; align-items: center; gap: 10px; color: var(--muted); font: 500 12px/1 var(--font-body); }
.adv-drawer > summary svg.chev { width: 18px; height: 18px; transition: transform 0.28s var(--spring); }
.adv-drawer[open] > summary svg.chev { transform: rotate(180deg); }
.adv-body { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; padding: 14px 18px 18px; border-top: 1.5px solid var(--border); }

/* Buttons + Gloss Sweep & Click Ink Ripple */
.tbl {
  position: relative; overflow: hidden;
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  min-height: 44px; padding: 0 18px; border-radius: var(--r-md);
  border: 1.5px solid transparent; font: 700 14px/1 var(--font-body);
  white-space: nowrap; text-decoration: none;
  transition: transform 0.24s var(--spring), background-color 0.18s var(--ease), border-color 0.18s var(--ease), box-shadow 0.2s var(--ease);
}
.tbl svg { width: 16px; height: 16px; flex: none; transition: transform 0.28s var(--spring); }
.tbl:hover:not(:disabled) { transform: translateY(-2.5px) scale(1.015); }
.tbl:hover:not(:disabled) svg { transform: scale(1.14) rotate(-6deg); }
.tbl:active:not(:disabled) { transform: translateY(0) scale(0.95); }
.tbl.utama { background: var(--accent); color: var(--on-accent); border-color: var(--accent); }
.tbl.utama::after {
  content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(112deg, transparent 25%, rgba(255, 255, 255, 0.34) 50%, transparent 75%);
  transform: translateX(-130%);
}
.tbl.utama:hover:not(:disabled)::after { animation: glossSweep 0.62s var(--ease); }
.tbl.utama:hover:not(:disabled) { background: var(--accent-hover); border-color: var(--accent-hover); box-shadow: 0 0 20px var(--accent-glow); }
.tbl.kedua { background: var(--surface); color: var(--text); border-color: var(--border-strong); }
.tbl.kedua:hover:not(:disabled) { background: var(--surface-hover); border-color: var(--accent-text); }
.tbl.bahaya { background: var(--err-soft); color: var(--err); border-color: var(--err); }
.tbl.bahaya:hover:not(:disabled) { background: var(--err); color: var(--on-err); }
.tbl:disabled { opacity: 0.48; }
.tbl.kecil { min-height: 36px; padding: 0 13px; font-size: 13px; }
.ripple {
  position: absolute; border-radius: 50%; pointer-events: none;
  background: currentColor; opacity: 0.26; transform: scale(0);
  animation: rippleWave 0.52s var(--ease) forwards;
}
.burst-dot {
  position: fixed; width: 8px; height: 8px; border-radius: 50%;
  pointer-events: none; z-index: 95;
  animation: confettiFly 0.68s var(--ease) forwards;
}

/* Chips */
.chip {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 3px 10px; border-radius: var(--r-sm);
  border: 1.5px solid currentColor; font: 600 11px/1.4 var(--font-mono);
}
.chip.ok { color: var(--ok); background: var(--ok-soft); }
.chip.warn { color: var(--warn); background: var(--warn-soft); }
.chip.err { color: var(--err); background: var(--err-soft); }
.chip.def { color: var(--accent-text); background: var(--accent-soft); }
#limit { display: flex; flex-wrap: wrap; gap: 8px; }

/* Voice Test Reactive Waveform */
.wave-stage {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 10px 14px; border-radius: var(--r-md);
  background: var(--surface-2); border: 1.5px solid var(--border);
  transition: border-color 0.2s var(--ease), box-shadow 0.25s var(--ease);
}
.wave-stage.playing { border-color: var(--accent-text); box-shadow: 0 0 18px var(--accent-glow); }
.wave-bars { display: flex; align-items: center; gap: 4px; height: 28px; }
.wave-bars span {
  display: block; width: 4px; height: var(--h, 8px); border-radius: 999px;
  background: var(--border-strong);
  transition: height 0.25s var(--spring), background-color 0.2s var(--ease);
}
.wave-stage:hover .wave-bars span { height: var(--hh, 14px); background: var(--accent-text); }
.wave-stage:hover .wave-bars span:nth-child(even) { background: var(--accent-2); }
.wave-stage.playing .wave-bars span {
  background: var(--accent-text); animation: soundDance 0.72s ease-in-out infinite alternate;
  animation-delay: var(--d, 0s);
}
.wave-stage.playing .wave-bars span:nth-child(even) { background: var(--accent-2); }
.wave-meta { font: 600 12px/1.3 var(--font-mono); color: var(--muted); }
.style-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.style-chip {
  position: relative; overflow: hidden;
  min-height: 32px; padding: 4px 11px; border-radius: var(--r-sm);
  background: var(--surface-2); color: var(--text); border: 1px solid var(--border-strong);
  font: 500 12px/1.2 var(--font-body);
  transition: transform 0.22s var(--spring), border-color 0.16s var(--ease), background-color 0.16s var(--ease);
}
.style-chip:hover { border-color: var(--accent-text); background: var(--accent-soft); transform: translateY(-2px) scale(1.04); }
.style-chip:active { transform: scale(0.94); }

/* Relationship Hexagon Radar SVG */
.radar-wadah { display: flex; flex-direction: column; gap: 12px; }
.radar { width: 100%; max-width: 520px; display: block; margin: 4px auto; }
.radar-poly { transform-box: view-box; transform-origin: 280px 180px; animation: radarBloom 0.56s var(--spring) both; }
.radar-label { font: 700 12px var(--font-body); fill: var(--muted); transition: fill 0.18s var(--ease); }
.radar-nilai { font: 800 17px var(--font-display); fill: var(--accent-text); }
.radar-dot {
  fill: var(--accent); stroke: var(--surface); stroke-width: 2.5;
  cursor: pointer; transition: r 0.24s var(--spring), fill 0.18s var(--ease), stroke-width 0.18s var(--ease);
}
.radar-dot:hover, .radar-dot:focus-visible, .radar-dot.active { r: 8.5; fill: var(--accent-2); stroke-width: 3; }
.radar-dot:focus-visible { stroke: var(--focus); stroke-width: 3.5; outline: 2.5px solid var(--focus); outline-offset: 3px; }
.radar-callout {
  display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
  padding: 10px 14px; border-radius: var(--r-md);
  background: var(--surface-2); border: 1.5px solid var(--border);
  transition: border-color 0.2s var(--ease);
}
.radar-callout:hover { border-color: var(--accent-text); }
.radar-callout-name { font: 800 13px/1.2 var(--font-display); color: var(--text); min-width: 96px; }
.radar-callout-meter {
  flex: 1; min-width: 110px; height: 8px; border-radius: 999px;
  background: var(--surface); border: 1px solid var(--border-strong); overflow: hidden;
}
.radar-callout-meter i {
  display: block; height: 100%; border-radius: 999px;
  background: linear-gradient(90deg, var(--accent), var(--accent-warm), var(--accent-2));
  transition: width 0.36s var(--spring);
}
.radar-callout-score { font: 700 13px/1 var(--font-mono); color: var(--accent-text); }
.radar-callout-hint { font: 500 11.5px/1.2 var(--font-body); color: var(--muted); }
.radar-info {
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px;
}
.radar-info > div {
  padding: 12px 14px; border-radius: var(--r-md);
  background: var(--surface-2); border: 1.5px solid var(--border);
}
.radar-info b { display: block; font: 700 11px/1.2 var(--font-body); color: var(--muted); text-transform: uppercase; }
.radar-info strong { display: block; margin-top: 4px; font: 700 18px/1.2 var(--font-mono); }

/* Dashboard Closeness & Feeling Strip */
.lvl {
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px;
  padding: 16px 22px; border-top: 1.5px solid var(--border); background: var(--surface-2);
}
.lvl > div { min-width: 0; }
.lvl b { display: block; font: 700 11px/1.2 var(--font-body); color: var(--muted); text-transform: uppercase; margin-bottom: 5px; }
.lvl strong { font: 800 26px/1.1 var(--font-display); color: var(--accent-text); }

/* Person Selector Banner */
.pilih-orang {
  display: flex; align-items: center; gap: 16px; flex-wrap: wrap;
  padding: 16px 20px; border-radius: var(--r-xl);
  background: var(--accent-soft); border: 1.5px solid var(--accent);
}
.pilih-orang label { font: 800 15px/1.2 var(--font-display); color: var(--text); white-space: nowrap; }
.pilih-orang select { max-width: 380px; flex: 1; min-width: 180px; }
.pilih-orang small {
  margin-left: auto; padding: 5px 11px; border-radius: var(--r-sm);
  background: var(--surface); border: 1px solid var(--border-strong);
  font: 600 12px/1.2 var(--font-mono); color: var(--text);
}

/* Growth, Care & List Cards */
.tumbuh-grid { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: 28px; align-items: start; }
.poin {
  padding: 14px 16px; border-radius: var(--r-lg);
  background: var(--surface-2); border: 1.5px solid var(--border);
  margin-top: 10px;
  transition: transform 0.24s var(--spring), border-color 0.18s var(--ease), background-color 0.18s var(--ease);
}
.poin:hover { transform: translateY(-3px); border-color: var(--accent-text); background: var(--surface-hover); }
.poin-kepala { display: flex; gap: 10px; align-items: flex-start; flex-wrap: wrap; }
.poin-kepala .judul-p { flex: 1; min-width: 180px; }
.poin-kepala .judul-p strong { display: block; margin-top: 8px; font-size: 14px; line-height: 1.45; }
.poin-kepala .aksi { display: flex; gap: 6px; flex: none; flex-wrap: wrap; }
.poin ul { margin: 8px 0 0; padding-left: 18px; font-size: 13px; color: var(--muted); }

.daftar {
  border: 1.5px solid var(--border); border-radius: var(--r-lg); overflow: hidden;
  background: var(--surface-2);
}
.daftar > div {
  display: flex; gap: 12px; align-items: center; flex-wrap: wrap;
  padding: 12px 15px; border-bottom: 1px solid var(--border);
  transition: background-color 0.16s var(--ease), box-shadow 0.2s var(--ease), padding-left 0.22s var(--spring);
}
.daftar > div:hover { background: var(--surface-hover); box-shadow: inset 3.5px 0 0 var(--accent); padding-left: 19px; }
.daftar > div:last-child { border-bottom: 0; }
.daftar .utama-d { flex: 1; min-width: 160px; }
.daftar .utama-d strong { font: 600 14px/1.4 var(--font-body); display: block; }
.daftar .utama-d small { display: block; font: 400 13px/1.45 var(--font-body); color: var(--muted); margin-top: 2px; overflow-wrap: anywhere; }
.daftar .aksi { display: flex; gap: 6px; flex: none; }

.kosong {
  margin: 0; padding: 14px 16px; border-radius: var(--r-md);
  border: 1.5px dashed var(--border-strong); background: var(--surface-2);
  font: 500 13px/1.5 var(--font-body); color: var(--muted);
}
.form4 { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1.8fr) auto; gap: 10px; align-items: stretch; }
details.sub-det {
  margin-top: 8px; border: 1.5px solid var(--border); border-radius: var(--r-md);
  background: var(--surface-2); padding: 10px 14px;
}
details.sub-det summary { font: 700 12px/1.3 var(--font-body); color: var(--accent-2); }
details.sub-det ul { margin: 8px 0 0; padding-left: 18px; font-size: 13px; color: var(--muted); }

/* OpenRouter Budget Card */
.kartu2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.kartu2 > div { padding: 12px 14px; border-radius: var(--r-md); background: var(--surface-2); border: 1.5px solid var(--border); }
.kartu2 b { display: block; font: 700 11px/1.2 var(--font-body); color: var(--muted); text-transform: uppercase; }
.kartu2 strong { display: block; font: 700 19px/1.3 var(--font-mono); margin-top: 5px; }
.budget-bar { height: 8px; border-radius: 999px; background: var(--surface-2); border: 1px solid var(--border); overflow: hidden; display: none; }
.budget-bar.show { display: block; }
.budget-bar i { display: block; height: 100%; background: var(--accent); transition: width 0.35s var(--ease); }

/* Live Log Terminal */
.log-tools { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.log-filter { width: 200px !important; min-height: 36px !important; padding: 6px 10px !important; font-size: 12px !important; }
#log {
  margin: 0; padding: 16px 20px; height: 340px; overflow: auto;
  background: var(--log-bg); color: var(--log-text);
  font: 400 12px/1.6 var(--font-mono); white-space: pre-wrap; word-break: break-word;
}

/* Search Banner & Empty Box */
.search-banner {
  display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  padding: 14px 18px; border-radius: var(--r-lg);
  background: var(--accent-soft); border: 1.5px solid var(--accent);
}
.search-banner strong { font: 700 15px/1.2 var(--font-display); }
.empty-box {
  padding: 28px 20px; text-align: center; border-radius: var(--r-lg);
  background: var(--surface); border: 1.5px dashed var(--border-strong);
}
.empty-box strong { display: block; font: 700 16px/1.3 var(--font-display); }
.empty-box p { margin: 6px auto 14px; max-width: 46ch; font-size: 13px; color: var(--muted); }

/* Floating Save Dock (R-10 single glass accent) */
.bilah {
  position: fixed; left: 50%; bottom: max(18px, env(safe-area-inset-bottom)); z-index: 60;
  transform: translate(-50%, 150%);
  display: flex; align-items: center; gap: 14px; flex-wrap: wrap;
  max-width: min(620px, calc(100vw - 24px)); padding: 12px 16px 12px 20px;
  background: var(--dock-bg); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  border: 1.5px solid var(--accent); border-radius: var(--r-xl);
  box-shadow: var(--shadow-overlay);
  transition: transform 0.38s var(--spring);
}
.bilah.tampil { transform: translate(-50%, 0); }
.bilah-info { display: flex; align-items: center; gap: 10px; }
.bilah-count {
  min-width: 28px; height: 28px; padding: 0 8px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: var(--r-sm); background: var(--warn-badge); color: var(--on-warn);
  font: 700 13px/1 var(--font-mono);
}
.bilah-text strong { display: block; font: 700 14px/1.2 var(--font-display); }
.bilah-text span { display: block; font: 500 12px/1.2 var(--font-body); color: var(--muted); }
.bilah .kanan { display: flex; gap: 8px; margin-left: auto; }

/* Stacked Rich Popup Toast Notifications */
.toast-stack {
  position: fixed; right: 20px; bottom: 20px; z-index: 85;
  display: flex; flex-direction: column; gap: 10px;
  width: min(390px, calc(100vw - 24px)); pointer-events: none;
  transition: bottom 0.34s var(--spring);
}
body.has-unsaved .toast-stack { bottom: 102px; }
.toast {
  position: relative; overflow: hidden; pointer-events: auto;
  display: flex; align-items: flex-start; gap: 12px;
  padding: 13px 14px 16px 15px; border-radius: var(--r-lg);
  background: var(--surface); color: var(--text);
  border: 1.5px solid var(--border-strong); border-left-width: 4.5px;
  box-shadow: var(--shadow-overlay);
  animation: toastIn 0.36s var(--spring) both;
  transition: transform 0.22s var(--spring), opacity 0.22s var(--ease);
}
.toast:hover { transform: translateY(-2px); }
.toast.leaving { animation: toastOut 0.24s var(--ease) forwards; }
.toast.success { border-left-color: var(--ok); }
.toast.info { border-left-color: var(--accent); }
.toast.warn { border-left-color: var(--warn-badge); }
.toast.error { border-left-color: var(--err); }
.toast-ico {
  width: 32px; height: 32px; flex: none; border-radius: var(--r-sm);
  display: grid; place-items: center;
}
.toast-ico svg { width: 17px; height: 17px; }
.toast.success .toast-ico { background: var(--ok-soft); color: var(--ok); }
.toast.info .toast-ico { background: var(--accent-soft); color: var(--accent-text); }
.toast.warn .toast-ico { background: var(--warn-soft); color: var(--warn); }
.toast.error .toast-ico { background: var(--err-soft); color: var(--err); }
.toast-body { flex: 1; min-width: 0; }
.toast-title { display: block; font: 800 13.5px/1.25 var(--font-display); color: var(--text); }
.toast-msg { margin: 3px 0 0; font: 500 12.5px/1.45 var(--font-body); color: var(--muted); overflow-wrap: anywhere; }
.toast-act {
  margin-top: 8px; min-height: 30px; padding: 0 11px; font-size: 12px;
}
.toast-x {
  width: 30px; height: 30px; flex: none; display: grid; place-items: center;
  border: 0; border-radius: var(--r-sm); background: var(--surface-2); color: var(--text);
  transition: transform 0.2s var(--spring), background-color 0.16s var(--ease), color 0.16s var(--ease);
}
.toast-x svg { width: 15px; height: 15px; }
.toast-x:hover { background: var(--accent); color: var(--on-accent); transform: scale(1.08); }
.toast-bar {
  position: absolute; left: 0; right: 0; bottom: 0; height: 3px;
  transform-origin: left; opacity: 0.9;
  animation: toastDrain var(--dur, 4800ms) linear forwards;
}
.toast.success .toast-bar { background: var(--ok); }
.toast.info .toast-bar { background: var(--accent); }
.toast.warn .toast-bar { background: var(--warn-badge); }
.toast.error .toast-bar { background: var(--err); }
.toast:hover .toast-bar, .toast:focus-within .toast-bar { animation-play-state: paused; }

/* Native Accessible Confirmation Dialog */
dialog.dlg {
  max-width: min(460px, calc(100vw - 28px)); width: 100%; padding: 24px;
  border-radius: var(--r-xl); background: var(--surface); color: var(--text);
  border: 1.5px solid var(--border-strong); box-shadow: var(--shadow-overlay);
}
dialog.dlg::backdrop { background: rgba(0, 0, 0, 0.58); }
dialog.dlg h3 { margin: 0 0 8px; font: 800 20px/1.2 var(--font-display); }
dialog.dlg p { margin: 0 0 20px; font-size: 14px; color: var(--muted); line-height: 1.55; }
dialog.dlg .dlg-actions { display: flex; justify-content: flex-end; gap: 10px; flex-wrap: wrap; }

.panel-footer {
  margin-top: 6px; padding-top: 16px; border-top: 1px solid var(--border);
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--muted);
}

@keyframes cardRise { from { opacity: 0; transform: translateY(12px) scale(0.99); } to { opacity: 1; transform: translateY(0) scale(1); } }
@keyframes slideIn { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: translateY(0); } }
@keyframes badgePop { 0% { transform: scale(0.75); } 65% { transform: scale(1.16); } 100% { transform: scale(1); } }
@keyframes wavePulse { 0%, 100% { height: 7px; } 50% { height: 22px; } }
@keyframes soundDance { from { height: 6px; } to { height: 26px; } }
@keyframes glossSweep { from { transform: translateX(-130%); } to { transform: translateX(130%); } }
@keyframes rippleWave { to { transform: scale(2.8); opacity: 0; } }
@keyframes togglePop { 0% { opacity: 0.7; transform: scale(0.95); } 100% { opacity: 0; transform: scale(1.26, 1.48); } }
@keyframes radarBloom { from { opacity: 0; transform: scale(0.32); } to { opacity: 1; transform: scale(1); } }
@keyframes bellRing { 0%, 100% { transform: rotate(0); } 20% { transform: rotate(18deg); } 45% { transform: rotate(-16deg); } 70% { transform: rotate(10deg); } 88% { transform: rotate(-6deg); } }
@keyframes brandBoing { 0% { transform: scale(1) rotate(0); } 30% { transform: scale(1.18, 0.88) rotate(-10deg); } 60% { transform: scale(0.94, 1.1) rotate(6deg); } 100% { transform: scale(1) rotate(0); } }
@keyframes popDrop { from { opacity: 0; transform: translateY(-8px) scale(0.96); } to { opacity: 1; transform: translateY(0) scale(1); } }
@keyframes toastIn { from { opacity: 0; transform: translateX(26px) scale(0.95); } to { opacity: 1; transform: translateX(0) scale(1); } }
@keyframes toastOut { to { opacity: 0; transform: translateX(24px) scale(0.95); } }
@keyframes toastDrain { from { transform: scaleX(1); } to { transform: scaleX(0); } }
@keyframes confettiFly { 0% { opacity: 1; transform: translate(0, 0) scale(1); } 100% { opacity: 0; transform: translate(var(--tx), var(--ty)) scale(0.25); } }

/* ---------- Responsive State 2: Tablet & Small Laptop (760px - 1140px) ---------- */
@media (max-width: 1140px) {
  .app-shell { grid-template-columns: 224px minmax(0, 1fr); }
  .telemetry-strip { display: none; }
  .dua, .tumbuh-grid { grid-template-columns: 1fr; }
  .kartu4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .form4 { grid-template-columns: 1fr 1fr; }
}

/* ---------- Responsive State 3: Mobile (< 760px) ---------- */
@media (max-width: 759px) {
  .topbar { padding: 8px 12px; gap: 8px; flex-wrap: wrap; min-height: 60px; }
  .menu-btn { display: inline-flex; }
  .brand-text span { display: none; }
  .header-actions { width: 100%; order: 3; gap: 8px; }
  .search-wrap { flex: 1; width: auto; }
  .search-kbd { display: none; }

  .app-shell, .app-shell.rail-collapsed { grid-template-columns: 1fr; }
  .rail {
    position: fixed; top: 0; left: 0; bottom: 0; z-index: 70;
    width: min(300px, 86vw); height: 100dvh;
    transform: translateX(-105%); transition: transform 0.28s var(--ease);
    box-shadow: var(--shadow-overlay);
  }
  .rail.open { transform: translateX(0); }
  .rail-collapse-btn { display: none; }
  .rail-close-mobile { display: inline-flex; }
  .app-shell.rail-collapsed .rail-head-label,
  .app-shell.rail-collapsed .nav-group-label,
  .app-shell.rail-collapsed .nav-label { display: inline; }
  .app-shell.rail-collapsed .nav-item { width: 100%; height: auto; padding: 8px 12px; justify-content: flex-start; }

  main { padding: 16px 14px 136px; gap: 16px; }
  .kartu4, .isi, .adv-body, .preset-grid, .form4, .lvl, .radar-info { grid-template-columns: 1fr; }
  .geser { grid-template-columns: auto minmax(0, 1fr) auto; }
  .nilai-wrap { grid-column: 1 / -1; justify-content: space-between; }
  .log-filter { width: 100% !important; }
  .bilah { width: calc(100vw - 20px); padding: 12px 14px; }
  .bilah .kanan { width: 100%; }
  .bilah .kanan .tbl { flex: 1; }
  .step-btn, .rail-close-mobile, .icon-btn, .search-clear, .toast-x, .notif-close { min-width: 44px; min-height: 44px; }
  .chip-btn, .tbl.kecil, .style-chip, .segmen button, .lang-switch button { min-height: 44px; }
  .toast-stack, body.has-unsaved .toast-stack { top: 72px; bottom: auto; left: 12px; right: 12px; width: auto; }
  .notif-pop { position: fixed; top: 118px; left: 12px; right: 12px; width: auto; max-height: 62dvh; }
}

/* Reduced Motion (R-39) */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important; animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important; scroll-behavior: auto !important;
  }
  .metric-tile::after, .preset-card::after, .tbl.utama::after, .ripple, .burst-dot { display: none; }
}
</style></head><body>
<a href="#utama" class="skip-link" data-t="skip">Skip to main content</a>

<header class="topbar">
  <button type="button" class="menu-btn" id="menu-btn" aria-expanded="false" aria-controls="rail">
    <span class="ico-slot" data-ico="menu"></span>
    <span data-t="menu">Menu</span>
  </button>
  <a href="#dashboard" class="brand" id="brand-home">
    <span class="brand-avatar" id="logo-box">
      <img id="logo-img" src="/logo" width="42" height="42" fetchpriority="high" alt="Megumi Whisper">
    </span>
    <span class="brand-text">
      <h1>Megumi Whisper</h1>
      <span data-t="subtitle">Voice Companion Studio</span>
    </span>
  </a>

  <div class="telemetry-strip" aria-label="Live bot status">
    <a href="#discord" class="tele-pill" id="i-bot"><span class="dot" aria-hidden="true"></span><span class="k">Bot</span><em>...</em></a>
    <a href="#voice" class="tele-pill" id="i-voice"><span class="dot" aria-hidden="true"></span><span class="k">Voice</span><em>-</em></a>
    <a href="#changer" class="tele-pill" id="i-rvc"><span class="dot" aria-hidden="true"></span><span class="k">RVC</span><em>-</em></a>
  </div>

  <div class="header-actions">
    <div class="search-wrap" id="search-wrap">
      <label for="cari" class="sr-only" data-t="search_label">Search settings</label>
      <span class="ico-slot" data-ico="search"></span>
      <input type="search" id="cari" autocomplete="off" spellcheck="false" placeholder="Search settings...">
      <span class="search-kbd" aria-hidden="true">Ctrl K</span>
      <button type="button" class="search-clear" id="cari-clear" aria-label="Clear search">
        <span class="ico-slot" data-ico="close"></span>
      </button>
    </div>
    <div class="notif-wrap" id="notif-wrap">
      <button type="button" class="icon-btn notif-btn" id="notif-btn" aria-expanded="false" aria-controls="notif-pop" aria-haspopup="dialog" aria-label="Notifications" title="Notifications">
        <span class="ico-slot" data-ico="bell"></span>
        <span class="notif-badge" id="notif-badge" hidden>0</span>
      </button>
      <div class="notif-pop" id="notif-pop" role="dialog" aria-labelledby="notif-pop-title" hidden>
        <div class="notif-head">
          <strong id="notif-pop-title" data-t="notif_title">Notifications</strong>
          <div class="notif-head-actions">
            <button type="button" class="tbl kedua kecil" id="notif-read" data-t="notif_read">Mark read</button>
            <button type="button" class="tbl kedua kecil" id="notif-clear" data-t="notif_clear">Clear</button>
            <button type="button" class="icon-btn notif-close" id="notif-close" aria-label="Close notifications">
              <span class="ico-slot" data-ico="close"></span>
            </button>
          </div>
        </div>
        <div class="notif-list" id="notif-list"></div>
      </div>
    </div>
    <button type="button" class="icon-btn" id="tema-btn" aria-pressed="false" aria-label="Switch theme" title="Switch theme">
      <span id="tema-ico"></span>
    </button>
    <div class="lang-switch" id="bhs" role="group" aria-label="Interface language">
      <button type="button" data-b="en">EN</button>
      <button type="button" data-b="id">ID</button>
    </div>
  </div>
</header>

<div class="drawer-backdrop" id="backdrop" aria-hidden="true"></div>

<div class="app-shell" id="shell">
  <aside class="rail" id="rail" aria-label="Control panel navigation">
    <div class="rail-head">
      <span class="rail-head-label" data-t="nav_title">Workspace</span>
      <button type="button" class="rail-collapse-btn" id="rail-toggle" aria-expanded="true" aria-label="Collapse sidebar">
        <span class="ico-slot" data-ico="sidebar"></span>
      </button>
      <button type="button" class="rail-collapse-btn rail-close-mobile" id="rail-close" aria-label="Close navigation">
        <span class="ico-slot" data-ico="close"></span>
      </button>
    </div>
    <nav id="nav" aria-label="Pages"></nav>
  </aside>

  <main id="utama" tabindex="-1">
    <div class="state-card" id="loading-state" role="status" aria-live="polite">
      <div>
        <strong data-t="loading_title">Loading control panel</strong>
        <p data-t="loading_desc">Reading active settings and bot status from the local server.</p>
      </div>
      <div class="loader-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
    </div>

    <div class="state-card err" id="error-state" role="alert" hidden>
      <div>
        <strong data-t="err_title">Could not reach the bot server</strong>
        <p id="err-detail" data-t="err_desc">Make sure Megumi Whisper is running locally, then try again.</p>
      </div>
      <button type="button" class="tbl kedua kecil" id="retry-btn" data-t="retry">Retry</button>
    </div>

    <div id="search-results" hidden></div>

    <div class="halaman" id="hal-dashboard">
      <div class="judul-hal">
        <small data-t="g_general">General</small>
        <h2 data-t="p_dashboard">Dashboard</h2>
        <p data-t="p_dashboard_d"></p>
      </div>

      <section class="bagian">
        <header>
          <div class="sec-head-left">
            <span class="sec-icon"><span class="ico-slot" data-ico="dashboard"></span></span>
            <div>
              <h3 data-t="sum">Overview</h3>
              <p data-t="sum_d">Current bot status. Updates every 2 seconds.</p>
            </div>
          </div>
          <div class="kanan-h">
            <a href="#voice" class="tbl kedua kecil"><span class="ico-slot" data-ico="play"></span><span data-t="test">Voice test</span></a>
          </div>
        </header>
        <div class="kartu4">
          <div class="metric-tile spotlight">
            <div class="m-head"><span data-t="c_brain">Brain</span><span class="ico-slot" data-ico="otak"></span></div>
            <strong id="r-otak">-</strong><small id="r-otak2">-</small>
          </div>
          <div class="metric-tile spotlight">
            <div class="m-head"><span data-t="c_voice">Voice</span><span class="ico-slot" data-ico="suara"></span></div>
            <strong id="r-suara">-</strong><small id="r-suara2">-</small>
          </div>
          <div class="metric-tile spotlight">
            <div class="m-head"><span data-t="c_ears">Ears</span><span class="ico-slot" data-ico="telinga"></span></div>
            <strong id="r-dengar">-</strong><small id="r-dengar2">-</small>
          </div>
          <div class="metric-tile spotlight">
            <div class="m-head"><span data-t="c_limit">Limits</span><span class="ico-slot" data-ico="alert"></span></div>
            <strong id="r-limit">-</strong><small id="r-limit2">-</small>
          </div>
        </div>
        <div class="cek-wrap">
          <div class="cek-row"><span class="cek-label" data-t="check">System check</span><div id="cek"></div></div>
          <div class="health-detail" id="cek-detail" aria-live="polite">
            <span id="cek-detail-text"></span>
            <button type="button" class="tbl kedua kecil" id="cek-detail-close" data-t="close">Close</button>
          </div>
        </div>
      </section>

      <div class="dua" id="dash-hidup"></div>

      <div class="dua">
        <section class="bagian">
          <header>
            <div class="sec-head-left">
              <span class="sec-icon"><span class="ico-slot" data-ico="alert"></span></span>
              <div><h3 data-t="limited">Rate-limited models</h3></div>
            </div>
          </header>
          <div class="panel-isi"><div id="limit"></div></div>
        </section>
        <section class="bagian" id="p-biaya">
          <header>
            <div class="sec-head-left">
              <span class="sec-icon"><span class="ico-slot" data-ico="otak"></span></span>
              <div><h3>OpenRouter</h3></div>
            </div>
          </header>
          <div class="panel-isi">
            <div class="kartu2">
              <div><b data-t="or_used">Used</b><strong id="o-pakai">-</strong></div>
              <div><b data-t="or_left">Key limit left</b><strong id="o-sisa">-</strong></div>
            </div>
            <div class="budget-bar" id="o-bar" aria-hidden="true"><i id="o-bar-fill" style="width:0%"></i></div>
            <div class="bantu" id="o-balas"></div>
          </div>
        </section>
      </div>

      <section class="bagian">
        <header>
          <div class="sec-head-left">
            <span class="sec-icon"><span class="ico-slot" data-ico="studio"></span></span>
            <div><h3>Log</h3><p data-t="log_d">Newest at the bottom.</p></div>
          </div>
          <div class="kanan-h log-tools">
            <label for="log-filter" class="sr-only" data-t="log_filter">Filter log lines</label>
            <input type="search" id="log-filter" class="log-filter" placeholder="Filter log...">
            <button type="button" class="tbl kedua kecil" id="log-pause" aria-pressed="false" data-t="pause">Pause</button>
            <button type="button" class="tbl kedua kecil" id="log-copy" data-t="copy">Copy</button>
          </div>
        </header>
        <pre id="log" aria-live="off"></pre>
      </section>
    </div>

    <div id="form"></div>

    <footer class="panel-footer">
      <span data-t="footer_note">Local control panel on 127.0.0.1. Changes apply live without restarting.</span>
      <span data-t="shortcuts">Ctrl+K search, Ctrl+S save</span>
    </footer>
  </main>
</div>

<div class="bilah" id="bilah" role="region" aria-label="Unsaved changes">
  <div class="bilah-info">
    <span class="bilah-count" id="b-num">0</span>
    <div class="bilah-text">
      <strong id="b-jml">0 changes</strong>
      <span data-t="unsaved">unsaved</span>
    </div>
  </div>
  <div class="kanan">
    <button type="button" class="tbl kedua" id="batal" data-t="cancel">Cancel</button>
    <button type="button" class="tbl utama" id="simpan" data-t="save">Save</button>
  </div>
</div>

<div class="toast-stack" id="toast-stack" aria-live="polite" aria-relevant="additions"></div>

<dialog class="dlg" id="confirm-dlg" aria-labelledby="dlg-title" aria-describedby="dlg-msg">
  <h3 id="dlg-title">Confirm</h3>
  <p id="dlg-msg"></p>
  <div class="dlg-actions">
    <button type="button" class="tbl kedua" id="dlg-cancel" data-t="cancel">Cancel</button>
    <button type="button" class="tbl bahaya" id="dlg-ok" data-t="confirm">Confirm</button>
  </div>
</dialog>

<script>
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
let data, awal = {}, bhs = "en", logLines = [], logPaused = false, lastTrigger = null, dlgResolver = null;
const kontrolSemua = {}, fieldPage = {}, fieldMeta = {};

const ICONS = {
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  close: '<path d="M6 6l12 12M18 6l-12 12"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M18.7 5.3l-1.8 1.8M7.1 16.9l-1.8 1.8"/>',
  moon: '<path d="M19.5 14.5A7.5 7.5 0 0 1 9.5 4.5a7.5 7.5 0 1 0 10 10z"/>',
  sidebar: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M14 10l-2 2 2 2"/>',
  dashboard: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>',
  presets: '<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>',
  character: '<circle cx="12" cy="8.5" r="3.5"/><path d="M5 19.5c1.2-3.4 3.6-5 7-5s5.8 1.6 7 5"/>',
  human: '<path d="M3.5 12h4l2-5 3.5 10 2.2-5h5.3"/>',
  care: '<path d="M12 20s-7-4.5-7-9.5A4 4 0 0 1 12 7.8a4 4 0 0 1 7 2.7c0 5-7 9.5-7 9.5z"/>',
  memory: '<path d="M6 4h11a1.5 1.5 0 0 1 1.5 1.5V20l-6.5-3.8L5.5 20V5.5A1.5 1.5 0 0 1 6 4z"/>',
  voice: '<rect x="9" y="3.5" width="6" height="10" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M9 21h6"/>',
  changer: '<path d="M5 6h14M5 12h14M5 18h14"/><circle cx="9" cy="6" r="2" fill="currentColor"/><circle cx="15" cy="12" r="2" fill="currentColor"/><circle cx="11" cy="18" r="2" fill="currentColor"/>',
  conversation: '<path d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7A2.5 2.5 0 0 1 17.5 16H10l-4.5 3.5V16H6.5A2.5 2.5 0 0 1 4 13.5z"/>',
  ears: '<path d="M6 12a6 6 0 1 1 12 0c0 3.2-2.2 4.3-3.2 5.7-.6.8-1 1.8-2.3 1.8-1.4 0-2-.9-2.2-1.8"/><path d="M9.5 12a2.5 2.5 0 1 1 5 0c0 1.4-1.2 2-1.7 2.8"/>',
  brain: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.2 2.2M16.2 16.2l2.2 2.2M18.4 5.6l-2.2 2.2M7.8 16.2l-2.2 2.2"/>',
  access: '<circle cx="9" cy="8.5" r="3"/><path d="M3.5 19c.9-2.8 2.8-4 5.5-4s4.6 1.2 5.5 4"/><circle cx="17" cy="9.5" r="2.2"/><path d="M16.5 14.8c2 .3 3.5 1.5 4 4.2"/>',
  discord: '<path d="M7.5 12h9M10 8.5L6.5 12 10 15.5M14 8.5l3.5 3.5-3.5 3.5"/>',
  studio: '<path d="M4 14v-4M8 17V7M12 20V4M16 16V8M20 13v-2"/>',
  otak: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3"/>',
  suara: '<rect x="9" y="3.5" width="6" height="10" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"/>',
  telinga: '<path d="M6 12a6 6 0 1 1 12 0c0 3.2-2.2 4.3-3.2 5.7-.6.8-1 1.8-2.3 1.8-1.4 0-2-.9-2.2-1.8"/>',
  play: '<polygon points="7,5 19,12 7,19" fill="currentColor" stroke="none"/>',
  alert: '<path d="M12 4L3 19.5h18z"/><path d="M12 10v4.5M12 17.2h.01"/>',
  eye: '<path d="M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.5"/>',
  eyeoff: '<path d="M3 3l18 18M10.5 10.6a2.5 2.5 0 0 0 3 3M6.2 6.8C4 8.4 2.5 12 2.5 12s3.5 6.5 9.5 6.5c1.8 0 3.4-.5 4.8-1.3M9.5 5.8A9 9 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a15 15 0 0 1-2.5 3.4"/>',
  shuffle: '<path d="M3.5 7h3.8l8.4 10h4.8M17.5 14l3 3-3 3M3.5 17h3.8l2.4-2.9M14.3 9.9L15.7 7h4.8M17.5 4l3 3-3 3"/>',
  chev: '<path d="M6 9l6 6 6-6"/>',
  reset: '<path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3L4.5 9"/><path d="M4.5 4.5V9H9"/>',
  cal: '<rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M8 3v4M16 3v4M3.5 10h17"/>',
  hex: '<polygon points="12,3 20,7.5 20,16.5 12,21 4,16.5 4,7.5"/>',
  bell: '<path d="M18 8a6 6 0 1 0-12 0c0 7-3 8.5-3 8.5h18s-3-1.5-3-8.5"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
  check: '<path d="M5 12.5l4.2 4.2L19 7"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 10.5v5.5M12 7.5h.01"/>',
  sparkle: '<path d="M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z"/>'
};

function svgEl(name, cls = "") {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("fill", "none");
  s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "2");
  s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
  s.setAttribute("aria-hidden", "true");
  if (cls) s.setAttribute("class", cls);
  s.innerHTML = ICONS[name] || ICONS.presets;
  return s;
}
function mountStaticIcons() {
  $$(".ico-slot[data-ico]").forEach(slot => {
    slot.replaceWith(svgEl(slot.dataset.ico, slot.dataset.ico === "search" ? "s-ico" : ""));
  });
}

const UI = {
  en: {
    skip: "Skip to main content", menu: "Menu", subtitle: "Voice Companion Studio", nav_title: "Workspace",
    search_label: "Search settings", search_ph: "Search settings...", search_results: n => `${n} matching ${n === 1 ? "setting" : "settings"}`,
    search_empty_t: "No matching settings", search_empty_d: "Try another keyword like voice, pitch, memory, care, or model.", clear_search: "Clear search",
    loading_title: "Loading control panel", loading_desc: "Reading active settings and bot status from the local server.",
    err_title: "Could not reach the bot server", err_desc: "Make sure Megumi Whisper is running locally, then try again.", retry: "Retry",
    confirm: "Confirm", close: "Close", modified: "Edited", wave_ready: "Ready", wave_playing: "Speaking...",
    shuffle_voice: "Pick random voice", show_secret: "Show key", hide_secret: "Hide key",
    chars_lines: (c, l) => `${c} chars, ${l} lines`,
    adv_voice: "Backup & paid voice providers", adv_voice_hint: "OpenRouter, Chirp 3 HD, ElevenLabs, edge-tts",
    pause: "Pause", resume: "Resume", copy: "Copy", copied: "Copied", log_filter: "Filter log lines",
    log_empty: "Waiting for bot activity...", log_no_match: "No log lines match that filter.",
    footer_note: "Local control panel on 127.0.0.1. Changes apply live without restarting.",
    shortcuts: "Ctrl+K search, Ctrl+S save",
    mood_strict: "Consistent & faithful", mood_bal: "Balanced", mood_exp: "Expressive & varied", mood_wild: "Free & unpredictable",
    off_zero: "Off", theme_to_light: "Switch to Sunny Light theme", theme_to_dark: "Switch to Vivid Dark theme",
    lang: "Language", sum: "Overview", sum_d: "Current bot status. Updates every 2 seconds.", c_brain: "Brain", c_voice: "Voice",
    c_ears: "Ears", c_limit: "Limits", test: "Voice test", sentence: "Sentence", style: "Speaking style",
    test_d: "Optional, in English. The bot must have joined (!join). Uses voice quota.", play: "Play",
    limited: "Rate-limited models", none: "All available", memory: "Memory", memory_d: "Deletes all chat history with everyone.",
    forget_all: "Delete all memory", unsaved: "Apply live without restarting", cancel: "Discard", save: "Save & apply",
    changes: n => n + (n === 1 ? " change" : " changes"),
    test_text: "Hmm, you look tired. Want to talk about it?", personality: "Personality",
    personality_d: "Write in plain words: traits, way of talking, example lines, limits. The clearer and more concrete, the more closely the bot follows it.",
    reset_title: "Defaults", reset_btn: "Reset RVC settings to defaults", reset_d: "Pitch and model path are not changed.",
    reset_confirm: "Reset RVC and optimization settings to defaults? Pitch and model path are not changed.",
    forget_confirm: "Delete all chat memory with everyone?", unused: "(not used)",
    secret_set: "Saved (leave empty to keep)", secret_empty: "Not set yet", save_failed: "Failed to save: ", failed: "Failed: ",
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
    presets_d: "Fills in recommended settings. Review the highlighted fields, then Save. Keys, token, personality and model paths are never changed.",
    apply: "Apply profile", preset_done: n => `Preset "${n}" filled in. Review, then Save.`,
    or_used: "Used", or_left: "Key limit left", or_off: "Not set. Add an OpenRouter key in Voice > Backup & paid providers.",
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
    dont_ask: "Don't ask", promise: "PROMISE", in_short: "soon", dash_learned: "Recently learned about you",
    notif_title: "Notifications", notif_btn: "Notifications", notif_read: "Mark read", notif_clear: "Clear",
    notif_empty: "No notifications yet. Actions like saving, applying presets, or bot alerts appear here.",
    notif_close: "Close notifications", toast_dismiss: "Dismiss notification",
    toast_ok: "Success", toast_info: "Notice", toast_warn: "Heads up", toast_err: "Something went wrong",
    toast_welcome_t: "Megumi Studio ready", toast_welcome_d: "Hover cards, tweak settings freely, or press Ctrl+K to jump anywhere.",
    toast_brand_t: "Hey there!", toast_brand_d: "Everything is live on 127.0.0.1. Press Ctrl+K to search or Ctrl+S to save edits.",
    toast_theme_light: "Switched to Sunny Light theme.", toast_theme_dark: "Switched to Vivid Dark theme.",
    toast_lang: "Interface switched to English.", toast_discard: "Unsaved edits discarded.",
    toast_voice_pick: v => `Picked random voice: ${v}`, toast_style_pick: s => `Speaking style set to "${s}".`,
    toast_log_copy: "Live log copied to clipboard.", toast_log_pause: "Live log paused.", toast_log_resume: "Live log resumed.",
    toast_save_now: "Save now", toast_fill_date: "Pick a date and enter a label first.",
    toast_fill_rem: "Choose a time and write what Megumi should say.",
    toast_bot_on: n => `${n} is online and connected.`, toast_bot_off: "Lost connection to the local bot server.",
    toast_limit_hit: n => `${n} model(s) currently resting on rate limit.`, toast_cleared: "Notification history cleared.",
    radar_hint: "Hover or tap any point"
  },
  id: {
    skip: "Lewati ke konten utama", menu: "Menu", subtitle: "Studio Voice Companion", nav_title: "Ruang kerja",
    search_label: "Cari pengaturan", search_ph: "Cari pengaturan...", search_results: n => `${n} pengaturan ditemukan`,
    search_empty_t: "Pengaturan tidak ditemukan", search_empty_d: "Coba kata lain seperti suara, pitch, ingatan, perhatian, atau model.", clear_search: "Hapus pencarian",
    loading_title: "Memuat panel pengaturan", loading_desc: "Membaca setelan aktif dan status bot dari server lokal.",
    err_title: "Server bot belum terhubung", err_desc: "Pastikan Megumi Whisper sedang berjalan di lokal, lalu coba lagi.", retry: "Coba lagi",
    confirm: "Lanjutkan", close: "Tutup", modified: "Diubah", wave_ready: "Siap", wave_playing: "Berbicara...",
    shuffle_voice: "Pilih suara acak", show_secret: "Tampilkan key", hide_secret: "Sembunyikan key",
    chars_lines: (c, l) => `${c} karakter, ${l} baris`,
    adv_voice: "Penyedia suara cadangan & berbayar", adv_voice_hint: "OpenRouter, Chirp 3 HD, ElevenLabs, edge-tts",
    pause: "Jeda", resume: "Lanjut", copy: "Salin", copied: "Tersalin", log_filter: "Saring baris log",
    log_empty: "Menunggu aktivitas bot...", log_no_match: "Tidak ada baris log yang cocok.",
    footer_note: "Control panel lokal di 127.0.0.1. Perubahan langsung berlaku tanpa restart.",
    shortcuts: "Ctrl+K cari, Ctrl+S simpan",
    mood_strict: "Patuh & konsisten", mood_bal: "Seimbang", mood_exp: "Ekspresif & variatif", mood_wild: "Bebas & spontan",
    off_zero: "Mati", theme_to_light: "Ganti ke tema Cerah", theme_to_dark: "Ganti ke tema Gelap Cerah",
    lang: "Bahasa", sum: "Ringkasan", sum_d: "Keadaan bot saat ini. Diperbarui tiap 2 detik.", c_brain: "Otak", c_voice: "Suara",
    c_ears: "Telinga", c_limit: "Limit", test: "Tes suara", sentence: "Kalimat", style: "Gaya bicara",
    test_d: "Opsional, bahasa Inggris. Bot harus sudah !masuk. Memakai jatah suara.", play: "Putar",
    limited: "Model kena limit", none: "Semua tersedia", memory: "Ingatan", memory_d: "Menghapus semua riwayat obrolan dengan semua orang.",
    forget_all: "Hapus semua ingatan", unsaved: "Langsung berlaku setelah disimpan", cancel: "Batal", save: "Simpan & terapkan",
    changes: n => n + " perubahan",
    test_text: "Hmm, kamu kelihatan capek. Mau cerita?", personality: "Kepribadian",
    personality_d: "Tulis dengan bahasa biasa: sifat, cara bicara, contoh ucapan, batasan. Makin jelas dan konkret, makin patuh bot mengikutinya.",
    reset_title: "Setelan bawaan", reset_btn: "Kembalikan setelan RVC bawaan", reset_d: "Pitch dan path model tidak diubah.",
    reset_confirm: "Kembalikan setelan RVC dan optimasi ke bawaan? Pitch dan path model tidak diubah.",
    forget_confirm: "Hapus semua ingatan obrolan dengan semua orang?", unused: "(tidak dipakai)",
    secret_set: "Tersimpan (kosongkan jika tidak diganti)", secret_empty: "Belum diisi", save_failed: "Gagal menyimpan: ", failed: "Gagal: ",
    loading: "memuat", connecting: "menghubungkan", not_voice: "tidak di voice", off: "mati", on: "nyala", disabled: "dimatikan",
    bot_off: "bot mati", no_reply: "belum ada balasan", sec: " dtk", paid: "berbayar", no_expr: "tanpa ekspresi", free: "gratis",
    resting: "model istirahat", all_ok: "semua tersedia", min: "mnt", presets: "Preset", check: "Cek sistem",
    ck_ffmpeg: "FFmpeg", ck_gpu: "GPU", ck_discord: "Discord", ck_gemini: "Key Gemini", ck_personality: "Kepribadian",
    ck_rvc_file: "File model RVC", ck_openrouter: "OpenRouter",
    ck_tip: {ffmpeg: "Pasang FFmpeg lalu jalankan ulang.", gpu: "Jalan di CPU. Tetap bisa, cuma lebih lambat.", discord: "Belum tersambung.",
      gemini: "Isi API key Gemini di bagian Otak.", personality: "Tulis kepribadian di bagian Karakter.",
      rvc_file: "File model tidak ditemukan. Cek path di Voice changer.", openrouter: "Key ada tapi dimatikan."},
    notes: "Catatan ingatan jangka panjang", notes_save: "Simpan catatan", notes_none: "Belum ada catatan",
    notes_d: "Hal yang diingat bot tentang tiap orang. Betulkan kalau ada yang salah. Catatan muncul setelah obrolan melebihi Jumlah chat diingat.",
    presets_d: "Mengisi setelan yang disarankan. Cek kolom yang ditandai, lalu Simpan. Key, token, kepribadian, dan path model tidak pernah diubah.",
    apply: "Pakai profil", preset_done: n => `Preset "${n}" terisi. Cek dulu, lalu Simpan.`,
    or_used: "Terpakai", or_left: "Sisa batas key", or_off: "Belum diisi. Tambahkan OpenRouter key di Suara > Penyedia cadangan & berbayar.",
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
    dont_ask: "Jangan ditanyakan", promise: "JANJI", in_short: "sebentar lagi", dash_learned: "Baru dipelajari tentangmu",
    notif_title: "Notifikasi", notif_btn: "Notifikasi", notif_read: "Tandai dibaca", notif_clear: "Bersihkan",
    notif_empty: "Belum ada notifikasi. Aktivitas seperti simpan, ganti preset, atau status bot akan muncul di sini.",
    notif_close: "Tutup notifikasi", toast_dismiss: "Tutup notifikasi",
    toast_ok: "Berhasil", toast_info: "Info", toast_warn: "Perhatian", toast_err: "Terjadi kendala",
    toast_welcome_t: "Megumi Studio siap", toast_welcome_d: "Arahkan kursor ke kartu, bebas ulik setelan, atau tekan Ctrl+K untuk cari cepat.",
    toast_brand_t: "Hai!", toast_brand_d: "Semua berjalan live di 127.0.0.1. Tekan Ctrl+K untuk cari atau Ctrl+S untuk simpan.",
    toast_theme_light: "Beralih ke tema Cerah.", toast_theme_dark: "Beralih ke tema Gelap Cerah.",
    toast_lang: "Bahasa panel diubah ke Indonesia.", toast_discard: "Perubahan yang belum disimpan dibatalkan.",
    toast_voice_pick: v => `Suara acak terpilih: ${v}`, toast_style_pick: s => `Gaya bicara diisi "${s}".`,
    toast_log_copy: "Log berhasil disalin ke clipboard.", toast_log_pause: "Log live dijeda.", toast_log_resume: "Log live dilanjutkan.",
    toast_save_now: "Simpan sekarang", toast_fill_date: "Pilih tanggal dan isi keterangannya dulu.",
    toast_fill_rem: "Pilih waktu dan tulis pesan pengingatnya dulu.",
    toast_bot_on: n => `${n} sudah online dan terhubung.`, toast_bot_off: "Koneksi ke server bot lokal terputus.",
    toast_limit_hit: n => `${n} model sedang istirahat karena kena limit.`, toast_cleared: "Riwayat notifikasi dibersihkan.",
    radar_hint: "Arahkan atau klik titik"
  }
};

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
const CORE_VOICE_KEYS = new Set(["SUARA_GEMINI", "INTONASI", "GAYA_OTAK", "TAWA_RVC", "MODEL_SUARA"]);

const tr = (k, ...a) => { const v = (UI[bhs] || UI.en)[k]; return typeof v === "function" ? v(...a) : (v ?? k); };
const adaTeks = k => (UI[bhs] || UI.en)[k] !== undefined;
function el(tag, attr = {}, ...anak) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attr)) {
    if (k === "data") Object.assign(e.dataset, v);
    else if (k === "aria") Object.entries(v).forEach(([ak, av]) => e.setAttribute("aria-" + ak, av));
    else e[k] = v;
  }
  anak.flat().forEach(a => a != null && a !== "" && e.append(a));
  return e;
}

/* ---- Stacked Toast Notifications & Header Notification Center ---- */
const prefersReduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const notifHistory = [];
let unreadNotifs = 0, welcomed = false;

function inferToastType(msg) {
  const s = String(msg || "").toLowerCase();
  if (/gagal|failed|error|tidak bisa|tidak terhubung|offline|could not/.test(s)) return "error";
  if (/reset|batal|hapus|delete|limit|istirahat|resting|kosong|discard|belum/.test(s)) return "warn";
  if (/tersimpan|saved|berhasil|selesai|done|disimpan|applied|terisi|tersalin|copied|diputar|playing|ditambah|added/.test(s)) return "success";
  return "info";
}
function toastMeta(type) {
  if (type === "success") return {ico: "check", defTitle: tr("toast_ok")};
  if (type === "warn") return {ico: "alert", defTitle: tr("toast_warn")};
  if (type === "error") return {ico: "alert", defTitle: tr("toast_err")};
  return {ico: "info", defTitle: tr("toast_info")};
}
function syncNotifBadge() {
  const b = $("#notif-badge");
  b.textContent = unreadNotifs > 9 ? "9+" : String(unreadNotifs);
  b.hidden = unreadNotifs === 0;
}
function renderNotifList() {
  const list = $("#notif-list"); list.innerHTML = "";
  if (!notifHistory.length) { list.append(el("div", {className: "notif-empty", textContent: tr("notif_empty")})); return; }
  notifHistory.forEach(item => {
    const meta = toastMeta(item.type);
    list.append(el("div", {className: "notif-item" + (item.unread ? " unread" : "")},
      el("span", {className: "notif-ico " + item.type}, svgEl(meta.ico)),
      el("div", {className: "notif-body"},
        el("div", {className: "notif-top"}, el("b", {textContent: item.title}), el("time", {textContent: item.time})),
        el("p", {textContent: item.msg}))));
  });
}
function openNotifPop() {
  const pop = $("#notif-pop");
  pop.hidden = false;
  $("#notif-btn").setAttribute("aria-expanded", "true");
  notifHistory.forEach(x => { x.unread = false; });
  unreadNotifs = 0; syncNotifBadge(); renderNotifList();
  $("#notif-close").focus();
}
function closeNotifPop(restoreFocus = false) {
  const pop = $("#notif-pop");
  if (pop.hidden) return;
  pop.hidden = true;
  $("#notif-btn").setAttribute("aria-expanded", "false");
  if (restoreFocus) $("#notif-btn").focus();
}
$("#notif-btn").onclick = () => ($("#notif-pop").hidden ? openNotifPop() : closeNotifPop(true));
$("#notif-close").onclick = () => closeNotifPop(true);
$("#notif-read").onclick = () => {
  notifHistory.forEach(x => { x.unread = false; });
  unreadNotifs = 0; syncNotifBadge(); renderNotifList();
};
$("#notif-clear").onclick = () => {
  notifHistory.length = 0; unreadNotifs = 0; syncNotifBadge(); renderNotifList();
  kabar(tr("toast_cleared"), {type: "info", silentHistory: true});
};
document.addEventListener("click", e => {
  const pop = $("#notif-pop");
  if (!pop.hidden && !$("#notif-wrap").contains(e.target)) closeNotifPop(false);
});

function kabar(msg, opts) {
  if (msg == null || msg === "") return;
  const text = String(msg);
  const cfg = typeof opts === "string" ? {type: opts} : (opts || {});
  const type = cfg.type || inferToastType(text);
  const meta = toastMeta(type);
  const title = cfg.title || meta.defTitle;
  const dur = cfg.duration || (type === "error" ? 6500 : 4800);

  if (!cfg.silentHistory) {
    const isOpen = !$("#notif-pop").hidden;
    notifHistory.unshift({
      type, title, msg: text, unread: !isOpen,
      time: new Date().toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", second: "2-digit"})
    });
    if (notifHistory.length > 30) notifHistory.length = 30;
    if (!isOpen) {
      unreadNotifs = Math.min(99, unreadNotifs + 1);
      syncNotifBadge();
      const nb = $("#notif-btn"); nb.classList.remove("ring"); void nb.offsetWidth; nb.classList.add("ring");
    } else renderNotifList();
  }

  const stack = $("#toast-stack");
  const removeToast = node => {
    if (!node || node.dataset.closing) return;
    node.dataset.closing = "1";
    node.classList.add("leaving");
    setTimeout(() => node.remove(), 240);
  };
  while (stack.children.length >= 4) removeToast(stack.firstElementChild);

  const actBtn = cfg.actionLabel && cfg.onAction
    ? el("button", {type: "button", className: "tbl utama toast-act", textContent: cfg.actionLabel, onclick: () => { cfg.onAction(); removeToast(toast); }})
    : null;
  const closeBtn = el("button", {type: "button", className: "toast-x", aria: {label: tr("toast_dismiss")}, onclick: () => removeToast(toast)}, svgEl("close"));
  const bar = el("span", {className: "toast-bar", aria: {hidden: "true"}});
  const toast = el("div", {className: "toast " + type, role: type === "error" || type === "warn" ? "alert" : "status"},
    el("span", {className: "toast-ico"}, svgEl(meta.ico)),
    el("div", {className: "toast-body"}, el("strong", {className: "toast-title", textContent: title}), el("p", {className: "toast-msg", textContent: text}), actBtn),
    closeBtn, bar);
  toast.style.setProperty("--dur", dur + "ms");
  stack.append(toast);

  let rem = dur, start = Date.now(), timer = setTimeout(() => removeToast(toast), rem);
  const pause = () => { clearTimeout(timer); rem = Math.max(400, rem - (Date.now() - start)); };
  const resume = () => { start = Date.now(); clearTimeout(timer); timer = setTimeout(() => removeToast(toast), rem); };
  toast.addEventListener("pointerenter", pause);
  toast.addEventListener("pointerleave", resume);
  toast.addEventListener("focusin", pause);
  toast.addEventListener("focusout", resume);
}

/* Click Ink-Wave Ripple & Celebratory Palette Micro-Burst */
document.addEventListener("pointerdown", e => {
  if (prefersReduced()) return;
  const target = e.target.closest(".tbl:not(:disabled), .style-chip, .chip-btn");
  if (!target) return;
  const r = target.getBoundingClientRect(), sz = Math.max(r.width, r.height) * 0.9;
  const dot = el("span", {className: "ripple"});
  dot.style.cssText = `width:${sz}px;height:${sz}px;left:${e.clientX - r.left - sz / 2}px;top:${e.clientY - r.top - sz / 2}px`;
  target.append(dot);
  dot.addEventListener("animationend", () => dot.remove(), {once: true});
  setTimeout(() => dot.remove(), 600);
});

function spawnBurst(anchor) {
  if (prefersReduced() || !anchor || !anchor.getBoundingClientRect) return;
  const r = anchor.getBoundingClientRect();
  const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const colors = ["var(--accent)", "var(--accent-2)", "var(--warn-badge)"];
  for (let i = 0; i < 12; i++) {
    const a = (Math.PI * 2 * i) / 12 + (Math.random() - 0.5) * 0.35;
    const dist = 36 + Math.random() * 42;
    const p = el("span", {className: "burst-dot"});
    p.style.cssText = `left:${cx}px;top:${cy}px;background:${colors[i % 3]};--tx:${(Math.cos(a) * dist).toFixed(1)}px;--ty:${(Math.sin(a) * dist - 12).toFixed(1)}px`;
    document.body.append(p);
    p.addEventListener("animationend", () => p.remove(), {once: true});
    setTimeout(() => p.remove(), 750);
  }
}

$("#brand-home").addEventListener("click", () => {
  const av = $("#logo-box");
  av.classList.remove("boing"); void av.offsetWidth; av.classList.add("boing");
  if (!location.hash || location.hash === "#dashboard") {
    kabar(tr("toast_brand_d"), {type: "info", title: tr("toast_brand_t"), silentHistory: true});
  }
});

function askConfirm(title, message, okLabel) {
  const dlg = $("#confirm-dlg"); lastTrigger = document.activeElement;
  $("#dlg-title").textContent = title; $("#dlg-msg").textContent = message;
  $("#dlg-ok").textContent = okLabel || tr("confirm");
  dlg.showModal();
  return new Promise(resolve => { dlgResolver = resolve; });
}
function closeDlg(result) {
  const dlg = $("#confirm-dlg"); if (dlg.open) dlg.close();
  if (dlgResolver) { const r = dlgResolver; dlgResolver = null; r(result); }
  if (lastTrigger && lastTrigger.focus) lastTrigger.focus();
}
$("#dlg-cancel").onclick = () => closeDlg(false);
$("#dlg-ok").onclick = () => closeDlg(true);
$("#confirm-dlg").addEventListener("cancel", e => { e.preventDefault(); closeDlg(false); });
$("#confirm-dlg").addEventListener("click", e => { if (e.target === $("#confirm-dlg")) closeDlg(false); });

/* Theme switcher (Sunny Light / Vivid Dark) */
function syncThemeBtn() {
  const isLight = document.documentElement.dataset.theme === "light";
  const btn = $("#tema-btn");
  btn.setAttribute("aria-pressed", String(!isLight));
  btn.setAttribute("aria-label", isLight ? tr("theme_to_dark") : tr("theme_to_light"));
  btn.title = isLight ? tr("theme_to_dark") : tr("theme_to_light");
  const slot = $("#tema-ico"); slot.innerHTML = ""; slot.append(svgEl(isLight ? "moon" : "sun"));
}
$("#tema-btn").onclick = () => {
  const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("mw_theme_v2", next); } catch (e) {}
  syncThemeBtn();
  kabar(next === "light" ? tr("toast_theme_light") : tr("toast_theme_dark"), {type: "info"});
};

function bindSpotlights() {
  if (prefersReduced() || window.matchMedia("(pointer: coarse)").matches) return;
  $$(".spotlight").forEach(card => {
    if (card.dataset.spotBound) return;
    card.dataset.spotBound = "1";
    card.addEventListener("pointermove", e => {
      const r = card.getBoundingClientRect();
      const px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
      card.style.setProperty("--mx", (e.clientX - r.left) + "px");
      card.style.setProperty("--my", (e.clientY - r.top) + "px");
      card.style.setProperty("--rx", ((0.5 - py) * 9).toFixed(2) + "deg");
      card.style.setProperty("--ry", ((px - 0.5) * 11).toFixed(2) + "deg");
    });
    card.addEventListener("pointerleave", () => {
      card.style.setProperty("--rx", "0deg");
      card.style.setProperty("--ry", "0deg");
    });
  });
}

function formatSliderValue(kunci, val) {
  const n = Number(val);
  if (kunci === "RVC_PITCH") return (n > 0 ? "+" : "") + n + " st";
  if (kunci === "SPONTAN_PERSEN") return n + "%";
  if (kunci === "CADANGAN_LAJU") return (n > 0 ? "+" : "") + n + "%";
  if (kunci === "CADANGAN_NADA") return (n > 0 ? "+" : "") + n + " Hz";
  if (kunci === "KANGEN_JAM") return n + " h";
  if (kunci === "MALAM_MULAI" || kunci === "MALAM_SELESAI") return String(n).padStart(2, "0") + ":00";
  if (kunci === "SAPA_DETIK" || kunci === "LANJUT_DETIK") return n === 0 ? tr("off_zero") : n + tr("sec");
  if (kunci === "SELA_DETIK" || kunci === "JEDA_SELESAI") return val + tr("sec");
  return String(val);
}
function sliderMood(kunci, val) {
  if (kunci !== "SUHU") return "";
  const n = Number(val);
  if (n <= 0.45) return tr("mood_strict");
  if (n <= 0.85) return tr("mood_bal");
  if (n <= 1.2) return tr("mood_exp");
  return tr("mood_wild");
}

function updateSegThumb(w) {
  const thumb = w.querySelector(".seg-thumb"), active = w.querySelector("button.pilih");
  if (!thumb || !active || !w.offsetWidth) return;
  const btns = [...w.querySelectorAll("button")];
  const wrapped = btns.some(b => b.offsetTop !== btns[0].offsetTop);
  w.dataset.wrapped = wrapped ? "1" : "0";
  if (wrapped) return;
  thumb.style.width = active.offsetWidth + "px";
  thumb.style.transform = `translateX(${active.offsetLeft}px)`;
}
function syncAllSegs() { requestAnimationFrame(() => $$(".segmen").forEach(updateSegThumb)); }

function makeSegmented(opsi, initial, onSelect, labelText, id) {
  const w = el("div", {className: "segmen", role: "radiogroup", aria: {label: labelText || "Options"}});
  if (id) w.id = id;
  const thumb = el("span", {className: "seg-thumb", aria: {hidden: "true"}});
  w.append(thumb);
  let pilih = opsi.includes(initial) ? initial : opsi[0];
  const buttons = opsi.map(o => {
    const b = el("button", {type: "button", textContent: String(o), className: o === pilih ? "pilih" : ""});
    b.setAttribute("role", "radio"); b.setAttribute("aria-checked", String(o === pilih));
    b.onclick = () => {
      pilih = o;
      buttons.forEach(x => { const on = x === b; x.className = on ? "pilih" : ""; x.setAttribute("aria-checked", String(on)); });
      updateSegThumb(w);
      if (onSelect) onSelect(o);
    };
    w.append(b); return b;
  });
  w.addEventListener("keydown", e => {
    const idx = buttons.findIndex(b => b === document.activeElement);
    if (idx < 0) return;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); const nx = buttons[(idx + 1) % buttons.length]; nx.focus(); nx.click(); }
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); const pv = buttons[(idx - 1 + buttons.length) % buttons.length]; pv.focus(); pv.click(); }
  });
  w.ambil = () => pilih;
  w.pasang = v => {
    if (!opsi.includes(v)) return;
    pilih = v;
    buttons.forEach(x => { const on = x.textContent === String(v); x.className = on ? "pilih" : ""; x.setAttribute("aria-checked", String(on)); });
    updateSegThumb(w);
  };
  return w;
}

/* ---- Interactive Controls ---- */
function kontrol(kunci, jenis, nilai, id, labelText) {
  if (jenis === "saklar") {
    const c = el("input", {type: "checkbox", id, checked: nilai === "ya"});
    const t = el("span", {className: "teks", textContent: c.checked ? "ON" : "OFF"});
    const wrap = el("label", {className: "saklar"}, c, el("span", {className: "rel"}), t);
    c.onchange = () => {
      t.textContent = c.checked ? "ON" : "OFF";
      wrap.classList.remove("popping"); void wrap.offsetWidth; wrap.classList.add("popping");
      cek();
    };
    c.ambil = () => c.checked ? "ya" : "tidak";
    c.pasang = v => { c.checked = v === "ya"; t.textContent = c.checked ? "ON" : "OFF"; };
    return {node: wrap, input: c};
  }
  if (jenis.startsWith("segmen:")) {
    const w = makeSegmented(jenis.slice(7).split(","), nilai, () => cek(), labelText, id);
    return {node: w, input: w};
  }
  if (jenis.startsWith("slider:")) {
    const [minS, maxS, stepS] = jenis.slice(7).split(":");
    const min = Number(minS), max = Number(maxS), step = Number(stepS);
    const dec = stepS.includes(".") ? stepS.split(".")[1].length : 0;
    const r = el("input", {type: "range", id, min: minS, max: maxS, step: stepS, value: nilai === "" ? minS : nilai});
    const badge = el("span", {className: "nilai"}), mood = el("span", {className: "mood-hint"});
    const paint = (pop = false) => {
      const v = Number(r.value);
      const pct = max === min ? 0 : Math.max(0, Math.min(100, ((v - min) / (max - min)) * 100));
      r.style.setProperty("--pct", pct + "%");
      badge.textContent = formatSliderValue(kunci, r.value);
      mood.textContent = sliderMood(kunci, r.value);
      if (pop) { badge.classList.remove("pop"); void badge.offsetWidth; badge.classList.add("pop"); }
    };
    const nudge = dir => {
      const next = Math.max(min, Math.min(max, Math.round((Number(r.value) + dir * step) / step) * step));
      r.value = dec ? Number(next.toFixed(dec)) : String(Math.round(next));
      paint(true); cek();
    };
    const minus = el("button", {type: "button", className: "step-btn", textContent: "-", aria: {label: "Decrease " + labelText}, onclick: () => nudge(-1)});
    const plus = el("button", {type: "button", className: "step-btn", textContent: "+", aria: {label: "Increase " + labelText}, onclick: () => nudge(1)});
    r.oninput = () => { paint(true); cek(); }; r.ambil = () => r.value; r.pasang = v => { r.value = v; paint(false); };
    paint(false);
    const row = el("div", {className: "geser"}, minus, r, plus, el("div", {className: "nilai-wrap"}, badge));
    return {node: kunci === "SUHU" ? el("div", {}, row, mood) : row, input: r};
  }
  if (jenis === "suara") {
    const s = el("select", {id}), daftar = [...data.suara];
    if (nilai && !daftar.includes(nilai)) daftar.unshift(nilai);
    s.append(el("option", {value: "", textContent: tr("unused")}));
    daftar.forEach(v => s.append(el("option", {value: v, textContent: v})));
    s.value = nilai; s.onchange = cek; s.ambil = () => s.value; s.pasang = v => { s.value = v; };
    const shuf = el("button", {
      type: "button", className: "tbl kedua", aria: {label: tr("shuffle_voice")}, title: tr("shuffle_voice"),
      onclick: () => {
        const pool = daftar.filter(v => v !== s.value);
        if (pool.length) { s.value = pool[Math.floor(Math.random() * pool.length)]; cek(); kabar(tr("toast_voice_pick", s.value), {type: "info"}); }
      }
    }, svgEl("shuffle"));
    return {node: el("div", {className: "voice-row"}, s, shuf), input: s};
  }
  const isSecret = jenis === "rahasia";
  const i = el("input", {id, value: nilai, type: isSecret ? "password" : "text", autocomplete: "off", spellcheck: false});
  if (isSecret) {
    i.placeholder = data.rahasia[kunci] ? tr("secret_set") : tr("secret_empty");
    let shown = false;
    const toggle = el("button", {
      type: "button", className: "tbl kedua", aria: {label: tr("show_secret"), pressed: "false"}, title: tr("show_secret"),
      onclick: () => {
        shown = !shown; i.type = shown ? "text" : "password";
        toggle.setAttribute("aria-pressed", String(shown));
        toggle.setAttribute("aria-label", shown ? tr("hide_secret") : tr("show_secret"));
        toggle.innerHTML = ""; toggle.append(svgEl(shown ? "eyeoff" : "eye"));
      }
    }, svgEl("eye"));
    i.oninput = cek; i.ambil = () => i.value; i.pasang = v => { i.value = v; };
    return {node: el("div", {className: "secret-row"}, i, toggle), input: i};
  }
  i.oninput = cek; i.ambil = () => i.value; i.pasang = v => { i.value = v; };
  return {node: i, input: i};
}

function bidang([kunci, label, jenis, ket, lebar], pageId, secTitle) {
  const id = "f-" + kunci, {node, input} = kontrol(kunci, jenis, data.nilai[kunci] ?? "", id, label);
  kontrolSemua[kunci] = input; awal[kunci] = input.ambil();
  fieldPage[kunci] = pageId;
  fieldMeta[kunci] = {label, ket, pageId, secTitle, search: (kunci + " " + label + " " + ket + " " + secTitle).toLowerCase()};
  const head = el("div", {className: "bidang-head"},
    el("label", {className: "judul", htmlFor: id, textContent: label}),
    el("span", {className: "mod-tag", textContent: tr("modified")}));
  return el("div", {className: "bidang" + (lebar === "penuh" ? " penuh" : ""), data: {kunci}},
    head, node, ket ? el("div", {className: "bantu", textContent: ket}) : "");
}

function presetSummaryTags(p) {
  const tags = [];
  if (p.MODEL_DENGAR) tags.push(`${p.MODEL_DENGAR} / ${p.ALAT_DENGAR || "auto"}`);
  if (p.JUMLAH_INGATAN) tags.push(`${p.JUMLAH_INGATAN} msgs`);
  if (p.RVC_AKTIF === "tidak") tags.push("RVC off");
  else if (p.RVC_F0) tags.push(`RVC ${p.RVC_F0}`);
  if (p.OR_DULU === "ya") tags.push("Fast TTS");
  else if (p.OR_AKTIF === "tidak") tags.push("Free TTS");
  return tags;
}
function terapkanPreset(nama, cardEl) {
  for (const [k, v] of Object.entries(PRESET[nama])) { const c = kontrolSemua[k]; if (c && c.pasang) c.pasang(v); }
  $$(".preset-card").forEach(x => x.classList.remove("applied"));
  if (cardEl) { cardEl.classList.add("applied"); spawnBurst(cardEl.querySelector("button") || cardEl); }
  cek();
  kabar(tr("preset_done", (PRESET_TEKS[bhs] || PRESET_TEKS.en)[nama][0]), {
    type: "success", actionLabel: tr("toast_save_now"), onAction: () => $("#simpan").click()
  });
}
function bagianPreset() {
  const teks = PRESET_TEKS[bhs] || PRESET_TEKS.en;
  const grid = el("div", {className: "preset-grid"}, Object.keys(PRESET).map(k => {
    const card = el("article", {className: "preset-card spotlight", data: {preset: k}});
    card.append(
      el("strong", {textContent: teks[k][0]}),
      el("p", {textContent: teks[k][1]}),
      el("div", {className: "preset-tags"}, presetSummaryTags(PRESET[k]).map(tg => el("span", {className: "preset-tag", textContent: tg}))),
      el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("apply"), onclick: () => terapkanPreset(k, card)}));
    return card;
  }));
  return el("section", {className: "bagian"}, grid);
}

function bagian([id, judul, ket, isi], pageId, tambahan, berkepala = true) {
  const grid = el("div", {className: "isi"});
  if (id === "suara") {
    const core = isi.filter(f => CORE_VOICE_KEYS.has(f[0]));
    const adv = isi.filter(f => !CORE_VOICE_KEYS.has(f[0]));
    core.forEach(f => grid.append(bidang(f, pageId, judul)));
    grid.append(el("details", {className: "adv-drawer", id: "voice-adv"},
      el("summary", {},
        el("span", {textContent: tr("adv_voice")}),
        el("span", {className: "adv-right"}, el("span", {textContent: tr("adv_voice_hint")}), svgEl("chev", "chev"))),
      el("div", {className: "adv-body"}, adv.map(f => bidang(f, pageId, judul)))));
  } else {
    isi.forEach(f => grid.append(bidang(f, pageId, judul)));
  }
  if (tambahan) tambahan(grid, pageId, judul);
  let kiri = null;
  [...grid.children].forEach(c => {
    if (c.classList.contains("penuh") || c.tagName === "DETAILS") { if (kiri) kiri.classList.add("penuh"); kiri = null; }
    else if (kiri) kiri = null; else kiri = c;
  });
  if (kiri) kiri.classList.add("penuh");
  return el("section", {className: "bagian", id: "b-" + id},
    berkepala ? el("header", {}, el("div", {className: "sec-head-left"},
      el("span", {className: "sec-icon"}, svgEl(pageId)),
      el("div", {}, el("h3", {textContent: judul}), ket ? el("p", {textContent: ket}) : null))) : null,
    grid);
}

/* ---- Pages & Widgets (100% e82e08b compatible) ---- */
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

function tambahanBagian(id) {
  if (id === "karakter") return (grid, pageId, secTitle) => {
    const t = el("textarea", {id: "kepribadian", spellcheck: false, value: data.kepribadian});
    const stats = el("div", {className: "field-meta-row"});
    const updStats = () => { stats.textContent = tr("chars_lines", t.value.length, t.value ? t.value.split("\n").length : 0); };
    t.oninput = () => { updStats(); cek(); }; t.ambil = () => t.value;
    kontrolSemua.__kepribadian = t; awal.__kepribadian = t.value;
    fieldPage.__kepribadian = pageId;
    fieldMeta.__kepribadian = {label: tr("personality"), ket: tr("personality_d"), pageId, secTitle, search: ("personality kepribadian " + tr("personality_d")).toLowerCase()};
    updStats();
    grid.append(el("div", {className: "bidang penuh", data: {kunci: "__kepribadian"}},
      el("div", {className: "bidang-head"},
        el("label", {className: "judul", htmlFor: "kepribadian", textContent: tr("personality")}),
        el("span", {className: "mod-tag", textContent: tr("modified")})),
      t, stats, el("div", {className: "bantu", textContent: tr("personality_d")})));
  };
  if (id === "rvc") return grid => grid.append(el("div", {className: "bidang penuh"},
    el("span", {className: "judul", textContent: tr("reset_title")}),
    el("div", {}, el("button", {className: "tbl kedua kecil", type: "button", onclick: resetRvc}, svgEl("reset"), tr("reset_btn"))),
    el("div", {className: "bantu", textContent: tr("reset_d")})));
  return null;
}

function kartu(judul, ket, iconName, ...isi) {
  return el("section", {className: "bagian"},
    el("header", {}, el("div", {className: "sec-head-left"},
      el("span", {className: "sec-icon"}, svgEl(iconName || "studio")),
      el("div", {}, el("h3", {textContent: judul}), ket ? el("p", {textContent: ket}) : null))),
    el("div", {className: "panel-isi"}, ...isi));
}

function kartuTes() {
  const waveBars = el("div", {className: "wave-bars", aria: {hidden: "true"}},
    [[8,16,0],[14,22,.08],[10,18,.16],[18,26,.24],[12,24,.32],[16,20,.40],[9,18,.48],[13,22,.56],[7,14,.64]]
      .map(([h,hh,d]) => { const s = el("span"); s.style.cssText = `--h:${h}px;--hh:${hh}px;--d:${d}s`; return s; }));
  const waveLabel = el("span", {className: "wave-meta", textContent: tr("wave_ready")});
  const stage = el("div", {className: "wave-stage"}, waveBars, waveLabel);
  const teks = el("input", {type: "text", className: "tes-teks", value: tr("test_text")});
  const gaya = el("input", {type: "text", placeholder: "soft, calm, slow"});
  const chips = el("div", {className: "style-chips", aria: {label: "Quick speaking styles"}},
    [["soft, calm", "soft, calm, warm"], ["cheerful", "cheerful, bright, lively"], ["sleepy", "sleepy, slow, gentle"], ["playful", "playful, light teasing"]]
      .map(([lbl, val]) => el("button", {type: "button", className: "style-chip", textContent: lbl, onclick: () => {
        gaya.value = val; gaya.focus(); kabar(tr("toast_style_pick", lbl), {type: "info"});
      }})));
  const tombol = el("button", {className: "tbl utama", type: "button"}, svgEl("play"), tr("play"));
  tombol.onclick = async () => {
    tombol.disabled = true; stage.classList.add("playing"); waveLabel.textContent = tr("wave_playing");
    const started = Date.now();
    try { kabar((await kirim("/api/tes", {teks: teks.value, gaya: gaya.value})).pesan, {type: "success"}); }
    catch (e) { kabar(tr("failed") + e, {type: "error"}); }
    const wait = Math.max(0, 900 - (Date.now() - started));
    if (wait) await new Promise(r => setTimeout(r, wait));
    stage.classList.remove("playing"); waveLabel.textContent = tr("wave_ready"); tombol.disabled = false;
  };
  return kartu(tr("test"), tr("test_d"), "voice",
    stage,
    el("div", {className: "dua"},
      el("div", {}, el("label", {className: "judul", textContent: tr("sentence")}), el("div", {style: "height:6px"}), teks),
      el("div", {}, el("label", {className: "judul", textContent: tr("style")}), el("div", {style: "height:6px"}), gaya)),
    chips,
    el("div", {className: "baris"}, tombol));
}

/* ---- Person selector (Memory page) ---- */
let orangAktif = "", dataOrang = [], muatCatatan = () => {}, muatTumbuh = () => {}, muatKisah = () => {}, gantiOrang = k => { orangAktif = k; };
const kamuKan = t => String(t || "").replace(/^Dia\b/, "Kamu");
function kartuOrang() {
  const pilih = el("select", {id: "person-select"}), info = el("small", {});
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
  }).catch(() => { pilih.innerHTML = ""; pilih.append(el("option", {value: "", textContent: tr("notes_none")})); });
  return el("div", {className: "pilih-orang"}, el("label", {htmlFor: "person-select", textContent: tr("person")}), pilih, info);
}

function kartuCatatan() {
  const teks = el("textarea", {spellcheck: false}); teks.style.minHeight = "200px";
  const simpanBtn = el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("notes_save")});
  const prosesBtn = el("button", {className: "tbl utama", type: "button", textContent: tr("notes_run")});
  muatCatatan = () => {
    const d = dataOrang.find(x => x.kunci === orangAktif);
    teks.value = d ? d.catatan : ""; teks.disabled = simpanBtn.disabled = prosesBtn.disabled = !d;
    teks.placeholder = d ? "" : tr("notes_none");
  };
  simpanBtn.onclick = async () => {
    try { const h = await kirim("/api/catatan", {kunci: orangAktif, catatan: teks.value});
      const d = dataOrang.find(x => x.kunci === orangAktif); if (d) d.catatan = teks.value; kabar(h.pesan); }
    catch (e) { kabar(tr("save_failed") + e); }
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
  return kartu(tr("notes"), tr("notes_d"), "memory", teks, el("div", {className: "baris"}, prosesBtn, simpanBtn));
}

function tombolKecil(teks, onclick, bahaya) {
  return el("button", {className: "tbl kecil " + (bahaya ? "bahaya" : "kedua"), type: "button", textContent: teks, onclick});
}

/* ---- Growth & Relationship Hexagon ---- */
function kartuTumbuh() {
  const isi = el("div", {className: "tumbuh"});
  const ubah = async q => {
    try { kabar((await kirim("/api/tumbuh", {kunci: orangAktif, ...q})).pesan); muatTumbuh(); muatDash(); }
    catch (e) { kabar(tr("failed") + e); }
  };
  muatTumbuh = async () => {
    const kunci = orangAktif;
    if (!kunci) { isi.innerHTML = ""; isi.append(el("p", {className: "kosong", textContent: tr("notes_none")})); return; }
    const r = await (await fetch("/api/tumbuh?kunci=" + encodeURIComponent(kunci))).json().catch(() => null);
    if (!r || kunci !== orangAktif) return;
    const d = r.data; isi.innerHTML = "";
    const kiri = el("div", {}), kanan = el("div", {});
    isi.append(el("div", {className: "tumbuh-grid"}, kiri, kanan));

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
      if (!(await askConfirm(tr("learn_all"), tr("learn_confirm"), tr("confirm")))) return;
      try { kabar((await kirim("/api/belajar", {kunci})).pesan); setTimeout(pantau, 500); }
      catch (e) { kabar(tr("failed") + e); }
    };
    kiri.append(el("div", {className: "baris", style: "margin-top:14px"}, tombolSemua), progres,
      el("div", {className: "bantu", style: "margin-top:6px", textContent: d.semua_dipelajari ? tr("learn_last", d.semua_dipelajari) : tr("learn_never")}));
    pantau();

    const lv = makeSegmented([1, 2, 3, 4, 5], d.kedekatan, n => ubah({aksi: "kedekatan", nilai: n}), tr("growth_level"));
    kanan.append(el("span", {className: "sub", textContent: tr("growth_level")}),
      el("div", {className: "baris"}, lv,
        tombolKecil(d.kunci_kedekatan ? tr("unlock") : tr("lock"), () => ubah({aksi: "kunci"})),
        d.kunci_kedekatan ? el("span", {className: "chip warn", textContent: tr("locked")}) : null),
      el("div", {className: "bantu", style: "margin-top:6px", textContent: tr("lv" + d.kedekatan) + (d.kunci_kedekatan ? " · " + tr("locked_d") : "")}));
    if (d.kedekatan_riwayat && d.kedekatan_riwayat.length) {
      kanan.append(el("details", {className: "sub-det"}, el("summary", {textContent: tr("closeness_history")}),
        el("ul", {}, d.kedekatan_riwayat.slice(-10).map(x => el("li", {textContent: x.dari + " -> " + x.ke + " · \"" + x.kutipan + "\" · " + x.tanggal})))));
    }

    kanan.append(el("span", {className: "sub", textContent: tr("growth_points")}));
    if (!d.poin.length) kanan.append(el("p", {className: "kosong", textContent: tr("growth_none")}));
    d.poin.forEach(p => {
      const status = p.kepastian === "pasti" ? ["ok", tr("sure")] : p.aktif ? ["ok", tr("guess_on")] : ["warn", tr("guess_wait")];
      const aksi = el("div", {className: "aksi"});
      if (p.kepastian !== "pasti") aksi.append(tombolKecil(tr("make_sure"), () => ubah({aksi: "pasti", id: p.id})));
      aksi.append(tombolKecil(tr("growth_delete"), async () => {
        if (await askConfirm(tr("growth_delete"), tr("growth_delete_confirm"), tr("growth_delete"))) ubah({aksi: "hapus", id: p.id});
      }, true));
      kanan.append(el("div", {className: "poin"},
        el("div", {className: "poin-kepala"},
          el("div", {className: "judul-p"},
            el("span", {className: "chip " + status[0], textContent: status[1]}), " ",
            el("span", {className: "chip def", textContent: tr("j_" + p.jenis)}),
            el("strong", {textContent: kamuKan(p.isi)})), aksi),
        el("ul", {}, p.bukti.map(x => el("li", {textContent: "\"" + x.kutipan + "\" · " + x.tanggal})))));
    });

    if (d.contoh.length) {
      kanan.append(el("span", {className: "sub", textContent: tr("growth_examples")}));
      d.contoh.forEach((c, i) => kanan.append(el("div", {className: "poin"},
        el("div", {className: "poin-kepala"},
          el("div", {className: "judul-p"},
            el("div", {className: "bantu", textContent: (c.dia ? tr("they") + ": " + c.dia + " -> " : "") + tr("bot") + ": " + c.kamu}),
            el("div", {className: "bantu", textContent: tr("reaction") + ": " + c.reaksi + " · " + c.tanggal})),
          el("div", {className: "aksi"}, tombolKecil(tr("growth_delete"), () => ubah({aksi: "hapus_contoh", i})))))));
    }
    if (r.blokir.length) {
      kanan.append(el("span", {className: "sub", textContent: tr("growth_blocked")}),
        el("div", {className: "daftar"}, r.blokir.map((x, i) => el("div", {},
          el("div", {className: "utama-d"}, el("small", {textContent: kamuKan(x)})),
          el("div", {className: "aksi"}, tombolKecil(tr("unblock"), () => ubah({aksi: "buka_blokir", i})))))));
    }
    kanan.append(el("div", {className: "baris", style: "margin-top:18px"},
      tombolKecil(tr("growth_reset"), async () => {
        if (await askConfirm(tr("growth_reset"), tr("growth_reset_confirm"), tr("growth_reset"))) ubah({aksi: "reset"});
      }, true)));
    syncAllSegs();
  };
  return kartu(tr("growth"), tr("growth_d"), "hex", isi);
}

/* ---- Colorful Adaptive Relationship Hexagon SVG ---- */
function gambarRadar(wadah, s, ringkas) {
  const ns = "http://www.w3.org/2000/svg", L = 560, T = 360, cx = L / 2, cy = T / 2, R = 112;
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${L} ${T}`); svg.setAttribute("class", "radar");
  svg.setAttribute("role", "img"); svg.setAttribute("aria-label", tr("radar"));
  const titik = (i, r) => { const a = -Math.PI / 2 + i * Math.PI / 3; return [cx + r * Math.cos(a), cy + r * Math.sin(a)]; };
  const buat = (tag, atr) => { const e = document.createElementNS(ns, tag); for (const k in atr) e.setAttribute(k, atr[k]); svg.append(e); return e; };
  [0.25, 0.5, 0.75, 1].forEach(f => buat("polygon", {
    points: [0, 1, 2, 3, 4, 5].map(i => titik(i, R * f).join(",")).join(" "),
    fill: f === 1 ? "var(--surface-2)" : "none",
    stroke: f === 1 ? "var(--border-strong)" : "var(--radar-grid)",
    "stroke-width": f === 1 ? 2 : 1
  }));
  [0, 1, 2, 3, 4, 5].forEach(i => buat("line", {x1: cx, y1: cy, x2: titik(i, R)[0], y2: titik(i, R)[1], stroke: "var(--radar-grid)", "stroke-width": 1}));
  const nilai = s.sisi.map(x => Math.max(0.05, x[1] / 100));
  buat("polygon", {
    points: nilai.map((v, i) => titik(i, R * v).join(",")).join(" "),
    class: "radar-poly", fill: "var(--radar-fill)", stroke: "var(--accent)", "stroke-width": 2.8, "stroke-linejoin": "round"
  });
  const callName = el("span", {className: "radar-callout-name"});
  const callFill = el("i", {});
  const callScore = el("span", {className: "radar-callout-score"});
  const callout = el("div", {className: "radar-callout", aria: {live: "polite"}},
    callName, el("div", {className: "radar-callout-meter"}, callFill), callScore,
    el("span", {className: "radar-callout-hint", textContent: tr("radar_hint")}));
  const dots = [];
  const selectAxis = idx => {
    const [nm, score] = s.sisi[idx];
    dots.forEach((d, j) => d.classList.toggle("active", j === idx));
    callName.textContent = tr("ax_" + nm);
    callScore.textContent = `${score}/100`;
    callFill.style.width = Math.max(4, Math.min(100, score)) + "%";
  };
  nilai.forEach((v, i) => {
    const [px, py] = titik(i, R * v);
    const labelTxt = `${tr("ax_" + s.sisi[i][0])}: ${s.sisi[i][1]}/100`;
    const dot = buat("circle", {cx: px, cy: py, r: 5.5, class: "radar-dot", tabindex: "0", role: "button", "aria-label": labelTxt});
    const ttl = document.createElementNS(ns, "title"); ttl.textContent = labelTxt; dot.append(ttl);
    dot.addEventListener("pointerenter", () => selectAxis(i));
    dot.addEventListener("focus", () => selectAxis(i));
    dot.addEventListener("click", () => selectAxis(i));
    dot.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectAxis(i); } });
    dots.push(dot);
  });
  const bestIdx = s.sisi.reduce((best, cur, i, arr) => cur[1] > arr[best][1] ? i : best, 0);
  selectAxis(bestIdx);
  s.sisi.forEach(([nama, v], i) => {
    const [x, y] = titik(i, R + 28);
    const anchor = Math.abs(x - cx) < 5 ? "middle" : x > cx ? "start" : "end";
    const atas = i === 0 ? -14 : i === 3 ? 10 : -5;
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
  if (ringkas) { svg.style.maxWidth = "460px"; wadah.append(svg, callout); return; }
  wadah.append(el("span", {className: "sub", textContent: tr("radar")}), svg, callout, info, ket);
}

/* ---- Care: Reminders, Plans & Important Dates ---- */
let muatPengingat = () => {}, muatTanggal = () => {}, muatRencana = () => {};
async function daftarOrang() {
  const d = await (await fetch("/api/catatan")).json().catch(() => []);
  return d.filter(x => /^\d+$/.test(x.kunci));
}
function pilihOrang() {
  const p = el("select", {});
  daftarOrang().then(d => {
    d.forEach(x => p.append(el("option", {value: x.kunci, textContent: x.nama})));
    const pemilik = String(data.nilai.PEMILIK_ID || "");
    if (d.some(x => x.kunci === pemilik)) p.value = pemilik;
  });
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
      waktuPendek(r.waktu) + " · " + r.nama, "\"" + r.isi + "\"",
      tombolKecil(tr("growth_delete"), async () => { kabar((await kirim("/api/pengingat", {aksi: "hapus", id: r.id})).pesan); muatPengingat(); muatDash(); })))));
  };
  const orang = pilihOrang(), waktu = el("input", {type: "datetime-local"}), teks = el("input", {type: "text", placeholder: tr("rem_text_ph")});
  const tambah = el("button", {className: "tbl utama", type: "button", textContent: tr("add"), onclick: async () => {
    if (!waktu.value || !teks.value.trim()) { kabar(tr("toast_fill_rem"), {type: "warn"}); return; }
    kabar((await kirim("/api/pengingat", {aksi: "tambah", user_id: orang.value, waktu: waktu.value, isi: teks.value})).pesan, {type: "success"});
    teks.value = ""; muatPengingat(); muatDash();
  }});
  muatPengingat();
  return kartu(tr("rem_title"), tr("rem_d"), "care", isi,
    el("span", {className: "sub", textContent: tr("rem_add")}), el("div", {className: "form4"}, orang, waktu, teks, tambah));
}

function kartuRencana() {
  const isi = el("div", {});
  muatRencana = async () => {
    const d = await (await fetch("/api/rencana")).json().catch(() => []);
    isi.innerHTML = "";
    if (!d.length) { isi.append(el("p", {className: "kosong", textContent: tr("plans_none")})); return; }
    isi.append(el("div", {className: "daftar"}, d.map(x => {
      const aksi = [];
      if (x.status === "menunggu") aksi.push(tombolKecil(tr("dont_ask"), async () => { kabar((await kirim("/api/rencana", {aksi: "selesai", kunci: x.kunci, id: x.id})).pesan); muatRencana(); muatDash(); }));
      aksi.push(tombolKecil(tr("growth_delete"), async () => { kabar((await kirim("/api/rencana", {aksi: "hapus", kunci: x.kunci, id: x.id})).pesan); muatRencana(); muatDash(); }, true));
      return barisDaftar(el("span", {className: "chip " + (x.status === "menunggu" ? "def" : x.status === "ditanya" ? "ok" : "warn"), textContent: tr("st_" + x.status)}),
        x.tgl.split("-").reverse().join("/") + " · " + kamuKan(x.isi) + " · " + x.nama, "\"" + x.kutipan + "\"", ...aksi);
    })));
  };
  muatRencana();
  return kartu(tr("plans"), tr("plans_d"), "cal", isi);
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
      tombolKecil(tr("growth_delete"), async () => { kabar((await kirim("/api/tanggal", {aksi: "hapus", id: x.id})).pesan); muatTanggal(); muatDash(); })))));
  };
  const orang = pilihOrang(), tgl = el("input", {type: "date"}), teks = el("input", {type: "text", placeholder: tr("date_text_ph")});
  const tambah = el("button", {className: "tbl utama", type: "button", textContent: tr("add"), onclick: async () => {
    if (!tgl.value || !teks.value.trim()) { kabar(tr("toast_fill_date"), {type: "warn"}); return; }
    kabar((await kirim("/api/tanggal", {aksi: "tambah", user_id: orang.value, tgl: tgl.value.slice(5), isi: teks.value})).pesan, {type: "success"});
    teks.value = ""; muatTanggal(); muatDash();
  }});
  muatTanggal();
  return kartu(tr("date_title"), tr("date_d"), "cal", isi,
    el("span", {className: "sub", textContent: tr("date_add")}), el("div", {className: "form4"}, orang, tgl, teks, tambah));
}

/* ---- Dashboard: Relationship & Coming Up ---- */
let dashKunci = "";
async function muatDash() {
  const w = $("#dash-hidup"); if (!w) return;
  const r = await (await fetch("/api/ringkas?kunci=" + encodeURIComponent(dashKunci))).json().catch(() => null);
  if (!r) return;
  dashKunci = r.kunci; w.innerHTML = "";

  const kanan = el("div", {className: "kanan-h"});
  if (r.orang.length > 1) {
    const p = el("select", {aria: {label: tr("person")}});
    r.orang.forEach(o => p.append(el("option", {value: o.kunci, textContent: o.nama})));
    p.value = r.kunci; p.onchange = () => { dashKunci = p.value; muatDash(); };
    kanan.append(p);
  }
  kanan.append(el("a", {className: "tbl kedua kecil", href: "#memory", textContent: tr("dash_more"), onclick: () => gantiOrang(r.kunci)}));
  const radar = el("div", {className: "panel-isi", style: "padding:10px 22px 6px"});
  const hub = el("section", {className: "bagian"},
    el("header", {}, el("div", {className: "sec-head-left"},
      el("span", {className: "sec-icon"}, svgEl("hex")),
      el("div", {}, el("h3", {textContent: tr("dash_rel")}))), kanan),
    radar);
  if (r.statistik) {
    gambarRadar(radar, r.statistik, true);
    const f = r.perasaan, menit = f ? Math.floor((r.waktu - f.sejak) / 60) : 0;
    hub.append(el("div", {className: "lvl"},
      el("div", {}, el("b", {textContent: tr("growth_level")}), el("strong", {textContent: r.kedekatan + "/5"}),
        el("div", {className: "bantu", textContent: tr("lvl_short")[r.kedekatan]})),
      el("div", {}, el("b", {textContent: tr("feel")}),
        el("span", {className: "chip " + (f ? (f.rasa === "senang" ? "ok" : "warn") : "def"),
          textContent: f ? tr("f_" + f.rasa) + " · " + tr("since", menit) : tr("f_none")}),
        f && f.alasan ? el("div", {className: "bantu", style: "margin-top:4px", textContent: "\"" + f.alasan + "\""}) : null),
      el("div", {}, el("b", {textContent: tr("st_total")}), el("strong", {textContent: r.statistik.total}))));
    hub.append(el("div", {className: "panel-isi", style: "border-top:1.5px solid var(--border)"},
      el("span", {className: "sub", textContent: tr("dash_learned")}),
      (r.poin || []).length ? el("div", {className: "daftar"}, r.poin.map(p => barisDaftar(
        el("span", {className: "chip " + (p.pasti ? "ok" : "def"), textContent: tr("j_" + p.jenis)}), kamuKan(p.isi), null)))
        : el("p", {className: "kosong", textContent: tr("growth_none")})));
  } else radar.append(el("p", {className: "kosong", textContent: tr("notes_none")}));

  const badan = el("div", {className: "panel-isi"});
  const daftar = (judul, isi) => {
    badan.append(el("span", {className: "sub", textContent: judul}),
      isi.length ? el("div", {className: "daftar"}, isi) : el("p", {className: "kosong", textContent: tr("dash_nothing")}));
  };
  daftar(tr("dash_rem"), r.pengingat.map(x => barisDaftar(
    el("span", {className: "chip def", textContent: x.janji ? tr("promise") : tr("rem_wait")}),
    x.waktu - r.waktu < 3600 ? new Date(x.waktu * 1000).toLocaleTimeString([], {timeStyle: "short"}) : waktuPendek(x.waktu),
    "\"" + x.isi + "\"")));
  daftar(tr("dash_plans"), r.rencana.map(x => barisDaftar(null, x.tgl.split("-").reverse().join("/") + " · " + kamuKan(x.isi), "\"" + x.kutipan + "\"")));
  daftar(tr("dash_date"), r.tanggal ? [barisDaftar(el("span", {className: "chip ok", textContent: tr("in_days", r.tanggal.hari)}),
    r.tanggal.tgl.split("-").reverse().join("/") + " · " + r.tanggal.isi, null)] : []);
  badan.append(el("span", {className: "sub", textContent: tr("dash_day", r.bot)}));
  if (r.hari) {
    const jam = r.hari.jam, j = r.hari.jadwal;
    const lewat = j.filter(x => x.jam.padStart(5, "0") <= jam), nanti = j.filter(x => x.jam.padStart(5, "0") > jam);
    const kini = lewat[lewat.length - 1];
    badan.append(el("div", {className: "daftar"},
      kini ? barisDaftar(el("span", {className: "chip ok", textContent: tr("dash_now")}), kini.jam + " · " + kini.kegiatan, null) : null,
      nanti[0] ? barisDaftar(el("span", {className: "chip def", textContent: tr("dash_later")}), nanti[0].jam + " · " + nanti[0].kegiatan, null) : null),
      el("details", {className: "sub-det"}, el("summary", {textContent: tr("dash_whole_day")}),
        el("ul", {}, j.map(x => el("li", {textContent: x.jam + " · " + x.kegiatan})))));
  } else badan.append(el("p", {className: "kosong", textContent: tr("dash_day_none")}));

  const akan = el("section", {className: "bagian"},
    el("header", {}, el("div", {className: "sec-head-left"},
      el("span", {className: "sec-icon"}, svgEl("care")),
      el("div", {}, el("h3", {textContent: tr("dash_next")}))),
      el("div", {className: "kanan-h"}, el("a", {className: "tbl kedua kecil", href: "#care", textContent: tr("dash_more")}))),
    badan);
  w.append(hub, akan);
}

function kartuKisah() {
  const teks = el("textarea", {spellcheck: false, placeholder: tr("story_empty")}); teks.style.minHeight = "200px";
  const simpanBtn = el("button", {className: "tbl kedua kecil", type: "button", textContent: tr("story_save")});
  const bukti = el("details", {className: "sub-det"}, el("summary", {textContent: tr("story_proof")}), el("ul", {}));
  muatKisah = async () => {
    const d = await (await fetch("/api/kisah")).json().catch(() => []);
    teks.value = d.map(k => "- " + k.isi).join("\n");
    bukti.querySelector("ul").innerHTML = "";
    d.forEach(k => bukti.querySelector("ul").append(el("li", {textContent: k.isi + (k.kutipan ? " <- \"" + k.kutipan + "\"" : "") + " · " + k.tanggal})));
  };
  simpanBtn.onclick = async () => { kabar((await kirim("/api/kisah", {teks: teks.value})).pesan); muatKisah(); };
  muatKisah();
  return kartu(tr("story"), tr("story_d"), "character", teks, el("div", {className: "baris"}, simpanBtn), bukti);
}

function kartuData() {
  const ekspor = el("a", {className: "tbl kedua", href: "/api/ekspor", textContent: tr("export_btn")});
  const hapus = el("button", {className: "tbl bahaya", type: "button", textContent: tr("forget_all"), onclick: async () => {
    if (await askConfirm(tr("forget_title"), tr("forget_confirm"), tr("forget_all"))) kabar((await kirim("/api/lupa")).pesan);
  }});
  return kartu(tr("data_title"), tr("data_d"), "memory", el("div", {className: "baris"}, ekspor, hapus));
}

function buatHalaman([grup, id, isi]) {
  const skema = Object.fromEntries(data.skema.map(s => [s[0], s]));
  const bagianSkema = isi.filter(x => skema[x]);
  const judulHal = tr("p_" + id);
  const pakaiKepala = s => isi.length > 1 && s[1].toLowerCase() !== judulHal.toLowerCase();
  const ket = adaTeks("p_" + id + "_d") ? tr("p_" + id + "_d") : id === "presets" ? tr("presets_d")
    : bagianSkema.length ? skema[bagianSkema[0]][2] : "";
  const h = el("div", {className: "halaman", id: "hal-" + id},
    el("div", {className: "judul-hal"}, el("small", {textContent: tr(grup)}), el("h2", {textContent: judulHal}),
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
    else if (skema[x]) h.append(bagian(skema[x], id, tambahanBagian(x), pakaiKepala(skema[x])));
  });
  return h;
}

function buatNav() {
  const nav = $("#nav"); nav.innerHTML = "";
  const byGroup = [];
  HALAMAN.forEach(([grup, id]) => {
    let g = byGroup.find(x => x.grup === grup);
    if (!g) { g = {grup, items: []}; byGroup.push(g); }
    g.items.push(id);
  });
  byGroup.forEach(({grup, items}) => {
    const grpEl = el("div", {className: "nav-group"},
      el("div", {className: "nav-group-label", textContent: tr(grup)}),
      items.map(id => {
        const l = el("b", {className: "lencana"}); l.hidden = true;
        return el("a", {
          href: "#" + id, className: "nav-item", data: {h: id},
          aria: {label: tr("p_" + id)}, title: tr("p_" + id),
          onclick: () => closeMobileDrawer()
        }, svgEl(id), el("span", {className: "nav-label", textContent: tr("p_" + id)}), l);
      }));
    nav.append(grpEl);
  });
}

function buka(id) {
  if (!document.getElementById("hal-" + id)) id = "dashboard";
  if ($("#cari").value.trim()) { $("#cari").value = ""; applySearch(false); }
  const activePage = document.getElementById("hal-" + id);
  $$(".halaman").forEach(h => h.classList.toggle("tampil", h === activePage));
  if (activePage && !prefersReduced()) {
    const items = activePage.querySelectorAll(":scope > .bagian, :scope > .pilih-orang, :scope > .dua > .bagian, .preset-card");
    items.forEach((node, idx) => {
      node.style.setProperty("--stagger", String(Math.min(idx, 7)));
      node.classList.remove("stagger-in"); void node.offsetWidth; node.classList.add("stagger-in");
    });
  }
  $$("#nav a").forEach(a => {
    const on = a.dataset.h === id;
    a.classList.toggle("aktif", on);
    if (on) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  syncAllSegs();
}
window.addEventListener("hashchange", () => { buka(location.hash.slice(1)); window.scrollTo({top: 0, behavior: "smooth"}); });

/* Live Search across all 17 SKEMA sections */
function applySearch(restore = true) {
  const q = $("#cari").value.trim().toLowerCase();
  $("#search-wrap").classList.toggle("has-val", Boolean(q));
  const box = $("#search-results");
  if (!q) {
    box.hidden = true; box.innerHTML = "";
    if (restore) buka(location.hash.slice(1));
    return;
  }
  $$(".halaman").forEach(h => h.classList.remove("tampil"));
  box.hidden = false; box.innerHTML = "";
  const matches = Object.entries(fieldMeta).filter(([, m]) => m.search.includes(q));
  box.append(el("div", {className: "search-banner"},
    el("strong", {textContent: tr("search_results", matches.length)}),
    el("button", {type: "button", className: "tbl kedua kecil", textContent: tr("clear_search"), onclick: () => { $("#cari").value = ""; applySearch(); $("#cari").focus(); }})));
  if (!matches.length) {
    box.append(el("div", {className: "empty-box", style: "margin-top:14px"},
      el("strong", {textContent: tr("search_empty_t")}),
      el("p", {textContent: tr("search_empty_d")}),
      el("button", {type: "button", className: "tbl utama kecil", textContent: tr("clear_search"), onclick: () => { $("#cari").value = ""; applySearch(); $("#cari").focus(); }})));
  } else {
    const grid = el("div", {className: "isi", style: "padding:14px 0 0"});
    matches.forEach(([k, m]) => {
      grid.append(el("div", {className: "bidang"},
        el("div", {className: "bidang-head"}, el("span", {className: "sec-crumb", textContent: tr("p_" + m.pageId) + " / " + m.secTitle})),
        el("strong", {textContent: m.label}),
        m.ket ? el("div", {className: "bantu", textContent: m.ket}) : "",
        el("div", {style: "margin-top:6px"}, el("button", {
          type: "button", className: "tbl kedua kecil", textContent: tr("p_" + m.pageId),
          onclick: () => {
            $("#cari").value = ""; applySearch(false);
            location.hash = "#" + m.pageId; buka(m.pageId);
            const target = document.querySelector(`.bidang[data-kunci="${k}"]`);
            if (target) {
              const dr = target.closest("details"); if (dr) dr.open = true;
              setTimeout(() => { target.scrollIntoView({behavior: "smooth", block: "center"}); const inp = target.querySelector("input, select, textarea, button"); if (inp) inp.focus(); }, 60);
            }
          }
        }))));
    });
    box.append(grid);
  }
}
$("#cari").addEventListener("input", () => applySearch());
$("#cari-clear").onclick = () => { $("#cari").value = ""; applySearch(); $("#cari").focus(); };

/* Mobile drawer & desktop sidebar collapse */
function openMobileDrawer() {
  $("#rail").classList.add("open"); $("#backdrop").classList.add("open");
  $("#menu-btn").setAttribute("aria-expanded", "true"); $("#rail-close").focus();
}
function closeMobileDrawer() {
  if (!$("#rail").classList.contains("open")) return;
  $("#rail").classList.remove("open"); $("#backdrop").classList.remove("open");
  $("#menu-btn").setAttribute("aria-expanded", "false"); $("#menu-btn").focus();
}
$("#menu-btn").onclick = () => $("#rail").classList.contains("open") ? closeMobileDrawer() : openMobileDrawer();
$("#rail-close").onclick = closeMobileDrawer;
$("#backdrop").onclick = closeMobileDrawer;
$("#rail-toggle").onclick = () => {
  const collapsed = $("#shell").classList.toggle("rail-collapsed");
  $("#rail-toggle").setAttribute("aria-expanded", String(!collapsed));
  syncAllSegs();
};

window.addEventListener("keydown", e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $("#cari").focus(); $("#cari").select(); }
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { if (Object.keys(ubahan()).length) { e.preventDefault(); $("#simpan").click(); } }
  else if (e.key === "Escape") {
    if (!$("#notif-pop").hidden) closeNotifPop(true);
    else if ($("#rail").classList.contains("open")) closeMobileDrawer();
    else if (document.activeElement === $("#cari") && $("#cari").value) { $("#cari").value = ""; applySearch(); }
  }
});

function terapkanBahasa() {
  document.documentElement.lang = bhs;
  $$("[data-t]").forEach(e => e.textContent = tr(e.dataset.t));
  $("#cari").placeholder = tr("search_ph");
  $("#log-filter").placeholder = tr("log_filter") + "...";
  $("#notif-btn").setAttribute("aria-label", tr("notif_btn"));
  $("#notif-btn").title = tr("notif_btn");
  $("#notif-close").setAttribute("aria-label", tr("notif_close"));
  $$("#bhs button").forEach(b => { const on = b.dataset.b === bhs; b.className = on ? "pilih" : ""; b.setAttribute("aria-pressed", String(on)); });
  $$(".tes-teks").forEach(t => { if (!t.value || t.value === UI.en.test_text || t.value === UI.id.test_text) t.value = tr("test_text"); });
  $("#log-pause").textContent = logPaused ? tr("resume") : tr("pause");
  syncThemeBtn();
  renderNotifList();
}

async function muat() {
  $("#error-state").hidden = true;
  if (!data) $("#loading-state").hidden = false;
  try {
    const res = await fetch("/api/pengaturan");
    if (!res.ok) throw new Error("HTTP " + res.status);
    data = await res.json();
  } catch (e) {
    $("#loading-state").hidden = true; $("#error-state").hidden = false;
    $("#err-detail").textContent = tr("err_desc") + " (" + e.message + ")";
    return;
  }
  $("#loading-state").hidden = true;
  awal = {};
  Object.keys(kontrolSemua).forEach(k => delete kontrolSemua[k]);
  Object.keys(fieldPage).forEach(k => delete fieldPage[k]);
  Object.keys(fieldMeta).forEach(k => delete fieldMeta[k]);

  bhs = data.bahasa || "en"; terapkanBahasa();
  const f = $("#form"); f.innerHTML = "";
  HALAMAN.filter(h => h[2]).forEach(h => f.append(buatHalaman(h)));
  buatNav(); buka(location.hash.slice(1)); bindSpotlights(); cek(); muatDash();
  if (!welcomed) {
    welcomed = true;
    kabar(tr("toast_welcome_d"), {type: "info", title: tr("toast_welcome_t"), duration: 5400});
  }
}

function ubahan() {
  const n = {};
  for (const [k, c] of Object.entries(kontrolSemua)) { const v = c.ambil(); if (v !== awal[k]) n[k] = v; }
  return n;
}
function cek() {
  const n = ubahan(), j = Object.keys(n).length, per = {};
  $$(".bidang[data-kunci]").forEach(b => {
    const u = b.dataset.kunci in n; b.classList.toggle("ubah", u);
    if (u) { const h = b.closest(".halaman").id.slice(4); per[h] = (per[h] || 0) + 1; }
  });
  $$("#nav a").forEach(a => { const l = a.querySelector(".lencana"), c = per[a.dataset.h] || 0; l.textContent = c; l.hidden = !c; });
  $("#b-num").textContent = String(j);
  $("#b-jml").textContent = tr("changes", j);
  $("#bilah").classList.toggle("tampil", j > 0);
  document.body.classList.toggle("has-unsaved", j > 0);
  const voiceAdv = $("#voice-adv");
  if (voiceAdv && voiceAdv.querySelector(".bidang.ubah")) voiceAdv.open = true;
}

async function kirim(url, isi) {
  const r = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(isi || {})});
  return r.json();
}
$("#retry-btn").onclick = () => { muat(); status(); biaya(); cekSistem(); };
$("#simpan").onclick = async () => {
  const n = ubahan(), kep = n.__kepribadian; delete n.__kepribadian;
  $("#simpan").disabled = true;
  try {
    const h = await kirim("/api/pengaturan", kep !== undefined ? {nilai: n, kepribadian: kep} : {nilai: n});
    spawnBurst($("#simpan"));
    kabar((h.pesan || [tr("save")]).join(" "), {type: "success"});
    await muat(); cekSistem();
  } catch (e) { kabar(tr("save_failed") + e, {type: "error"}); }
  $("#simpan").disabled = false;
};
$("#batal").onclick = async () => { await muat(); kabar(tr("toast_discard"), {type: "warn"}); };
async function resetRvc() {
  if (!(await askConfirm(tr("reset_title"), tr("reset_confirm"), tr("reset_btn")))) return;
  try { kabar((await kirim("/api/reset_rvc")).pesan, {type: "warn"}); await muat(); } catch (e) { kabar(tr("failed") + e, {type: "error"}); }
}
$$("#bhs button").forEach(b => b.onclick = async () => {
  if (b.dataset.b === bhs) return;
  try {
    await kirim("/api/pengaturan", {nilai: {BAHASA_UI: b.dataset.b}});
    await muat(); status(); cekSistem();
    kabar(tr("toast_lang"), {type: "info"});
  } catch (e) { kabar(tr("failed") + e, {type: "error"}); }
});

/* Log tools */
function renderLog() {
  const log = $("#log"), q = $("#log-filter").value.trim().toLowerCase();
  const filtered = q ? logLines.filter(l => l.toLowerCase().includes(q)) : logLines;
  const bawah = log.scrollTop + log.clientHeight >= log.scrollHeight - 8;
  log.textContent = filtered.length ? filtered.join("\n") : (logLines.length ? tr("log_no_match") : tr("log_empty"));
  if (!logPaused && bawah) log.scrollTop = log.scrollHeight;
}
$("#log-filter").addEventListener("input", renderLog);
$("#log-pause").onclick = () => {
  logPaused = !logPaused; $("#log-pause").setAttribute("aria-pressed", String(logPaused));
  $("#log-pause").textContent = logPaused ? tr("resume") : tr("pause");
  if (!logPaused) { const log = $("#log"); log.scrollTop = log.scrollHeight; }
  kabar(logPaused ? tr("toast_log_pause") : tr("toast_log_resume"), {type: "info"});
};
$("#log-copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("#log").textContent); } catch (e) {}
  $("#log-copy").textContent = tr("copied");
  kabar(tr("toast_log_copy"), {type: "success"});
  setTimeout(() => { $("#log-copy").textContent = tr("copy"); }, 1600);
};

window.addEventListener("beforeunload", e => { if (Object.keys(ubahan()).length) e.preventDefault(); });
window.addEventListener("resize", syncAllSegs);
$("#logo-img").addEventListener("error", () => { $("#logo-box").textContent = "M"; });

function ind(id, teks, kelas) { const d = $(id); d.className = "tele-pill " + (kelas || ""); d.querySelector("em").textContent = teks; }
let versiBelajar = null, lastBotOnline = null, lastLimitCount = 0;
async function status() {
  try {
    const s = await (await fetch("/api/status")).json();
    if (versiBelajar !== null && s.belajar !== versiBelajar) { muatTumbuh(); muatKisah(); muatPengingat(); muatTanggal(); muatRencana(); muatDash(); }
    versiBelajar = s.belajar;
    if (lastBotOnline === false && s.bot) kabar(tr("toast_bot_on", s.bot.split("#")[0]), {type: "success"});
    lastBotOnline = Boolean(s.bot);
    if (s.limit.length > lastLimitCount) kabar(tr("toast_limit_hit", s.limit.length), {type: "warn"});
    lastLimitCount = s.limit.length;
    ind("#i-bot", s.bot ? s.bot.split("#")[0] : tr("connecting"), s.bot ? "on" : "warn");
    ind("#i-voice", s.voice[0] || tr("not_voice"), s.voice.length ? "on" : "");
    ind("#i-rvc", s.sibuk ? tr("loading") : s.rvc_nyala ? tr("on") : s.rvc ? tr("disabled") : tr("off"), s.sibuk ? "warn" : s.rvc_nyala ? "on" : "");

    const baris = [...s.log].reverse().find(l => /otak dijawab|brain answered by/.test(l)) || "";
    const o = baris.match(/(?:dijawab|answered by) (\S+) \(([\d.]+)/);
    $("#r-otak").textContent = o ? o[1] : "-"; $("#r-otak2").textContent = o ? o[2] + tr("sec") : tr("no_reply");
    const su = ([...s.log].reverse().find(l => /sumber:|source:/.test(l)) || "").replace(/.*(?:sumber|source):\s*/, "");
    $("#r-suara").textContent = su ? su.split(" (")[0].replace(/^(cadangan|backup) /, "") : "-";
    $("#r-suara2").textContent = /berbayar|paid/.test(su) ? tr("paid") : /cadangan|backup/.test(su) ? tr("no_expr") : su ? tr("free") : tr("no_reply");
    $("#r-dengar").textContent = s.dengar ? s.dengar[0] : "-"; $("#r-dengar2").textContent = s.dengar ? s.dengar[1] : "-";
    $("#r-limit").textContent = String(s.limit.length); $("#r-limit2").textContent = s.limit.length ? tr("resting") : tr("all_ok");

    const lim = $("#limit"); lim.innerHTML = "";
    if (!s.limit.length) lim.append(el("span", {className: "chip ok", textContent: tr("none")}));
    s.limit.forEach(l => lim.append(el("span", {className: "chip " + (l.menit > 10 ? "err" : "warn"), textContent: `${l.model} (${l.menit} ${tr("min")})`})));
    logLines = s.log || []; renderLog();
  } catch (e) {
    if (lastBotOnline !== false) { lastBotOnline = false; kabar(tr("toast_bot_off"), {type: "error"}); }
    ind("#i-bot", tr("bot_off"), "err");
  }
}

$("#cek-detail-close").onclick = () => {
  $("#cek-detail").classList.remove("show"); $$("#cek .chip-btn").forEach(b => b.classList.remove("selected"));
};
async function cekSistem() {
  try {
    const d = await (await fetch("/api/cek")).json(), w = $("#cek"); w.innerHTML = "";
    d.forEach(c => {
      const cls = c.ok ? "ok" : (c.kunci === "gpu" || c.kunci === "openrouter" ? "warn" : "err");
      const prefix = c.ok ? "OK" : (cls === "warn" ? "!" : "X");
      const tip = c.ok ? `${tr("ck_" + c.kunci)}: ${c.detail}` : `${tr("ck_" + c.kunci)}: ${tr("ck_tip")[c.kunci] || c.detail}`;
      const btn = el("button", {
        type: "button", className: "chip-btn " + cls, textContent: `[${prefix}] ${tr("ck_" + c.kunci)}`, title: tip,
        onclick: () => {
          const already = btn.classList.contains("selected");
          $$("#cek .chip-btn").forEach(x => x.classList.remove("selected"));
          if (already) { $("#cek-detail").classList.remove("show"); return; }
          btn.classList.add("selected"); $("#cek-detail-text").textContent = tip; $("#cek-detail").classList.add("show");
        }
      });
      w.append(btn);
    });
  } catch (e) {}
}

async function biaya() {
  try {
    const d = await (await fetch("/api/biaya")).json();
    const uang = v => v == null ? "-" : "$" + Number(v).toFixed(3);
    $("#o-pakai").textContent = d.aktif ? uang(d.terpakai) : "-";
    $("#o-sisa").textContent = d.aktif ? (d.batas == null && d.terpakai != null ? tr("or_nolimit") : uang(d.sisa)) : "-";
    $("#o-balas").textContent = d.aktif ? tr("or_replies", d.balasan) : tr("or_off");
    const bar = $("#o-bar");
    if (d.aktif && d.batas > 0 && d.terpakai != null) {
      bar.classList.add("show");
      $("#o-bar-fill").style.width = Math.min(100, Math.max(0, (d.terpakai / d.batas) * 100)).toFixed(1) + "%";
    } else bar.classList.remove("show");
  } catch (e) {}
}

mountStaticIcons();
syncThemeBtn();
muat(); status(); biaya(); cekSistem();
setInterval(status, 2000); setInterval(biaya, 30000); setInterval(muatDash, 20000); setInterval(cekSistem, 15000);
</script></body></html>
"""
