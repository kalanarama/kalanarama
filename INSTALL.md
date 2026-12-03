# SUN Pixel Studio V4

Profil GitHub untuk **@kalanarama**. Ekstrak `SUN-Pixel-Studio-v4.zip`, lalu buka **`preview/index.html`** untuk melihat README bergerak di browser. Semua gambar untuk preview sudah disertakan. File `SUN-README-v4.html` yang dibagikan terpisah menampilkan profil yang sama dan bisa dibuka sendiri.

## Apa yang berubah dari V3

| Bagian | Perubahan di V4 |
| --- | --- |
| Studio | Ilustrasi sumber tetap 1.672 × 941 piksel. Tangan menopang dagu sepanjang loop. Kepala, jari, pergelangan, dan lengan memakai geometri pada ilustrasi asli. Pantulan CRT terlihat pada lingkungan, rambut, dan bahu. |
| Gerak ruangan | Kucing bernapas. Gerakan telinga dan ekor memiliki waktu sendiri. Zzz terangkat lalu memudar. Uap bergerak dan menipis, lampu serta headphone berpendar, dan indikator audio bergerak. Awan, bintang, lampu kota, dan daun mendapat gerak lokal. Jam tetap menunjukkan 22.14 dengan titik dua yang berdenyut. |
| CRT | Delapan commit publik terbaru pada snapshot mengisi panel terminal bawah. Panel bergulir hingga pecahan piksel dan mengikuti perspektif layar. Editor berwarna, bilah file, dan bingkai kaca memakai ilustrasi asli. |
| Tech Arsenal | Dua puluh tile logo asli tersusun 7–7–6. Di bawahnya ada “Software Development · Continuous Learning” dan tujuh badge. Judul menggunakan heading Markdown `Tech Arsenal`. |
| Solar System | Dua puluh planet bergerak dalam satu tata surya. Satu putaran berlangsung 264 detik. Konten planet, nama, urutan, dan orbit berasal dari konfigurasi yang sama dengan Tech Arsenal. Label tetap tegak. Area potret memberi lebih banyak ruang antarlabel di ponsel. |
| Aktivitas | Satu meteor tipis melintas diagonal, lalu meredup. Dalam snapshot ini ada tiga tanggal push yang berbeda. Lima satelit menghubungkan planet dengan repository publik yang bahasa utamanya cocok. |
| Bagian lain | About, statistik, keempat kartu proyek, kota kontribusi, arcade, dan empat varian divider memakai desain V3. Kontak mengarah ke profil GitHub. SkillShare tetap ditautkan ke repository kolaborasinya. |

## Isi paket

| Lokasi | Isi |
| --- | --- |
| `README.md` | Halaman profil untuk branch `main`. Gambar dibaca dari branch `sun-assets`, tempat Actions memperbarui hasil render. Preview lokal membaca direktori `assets/`. |
| `config.json` | Pengaturan profil, teknologi, orbit, badge, pilihan proyek dan kontak. |
| `art/` | Ilustrasi master, logo, font, lisensi dan atribusi. |
| `assets/` | Hero WebP/GIF/PNG dan semua gambar README. Varian potret dan varian pengurangan gerak ikut disertakan. |
| `data/public.json`, `data/avatar.png` | Snapshot data publik yang dipakai untuk membangun gambar, serta avatar aslinya dalam ukuran 192 × 192. |
| `generate.py`, `studio/`, `requirements.txt` | Generator Python, tata letak, pemuat data GitHub, dan dependensi. |
| `tests/`, `preview/index.html` | Pengujian lokal dan preview yang merujuk ke aset paket. |
| `.github/workflows/update.yml` | Pembaruan terjadwal di GitHub Actions. |

## Mengubah teknologi dari satu tempat

Edit daftar **`technology` di `config.json`**. Posisi entri menentukan urutan Arsenal serta urutan planet di dalam orbitnya. Generator meratakan baris logo ke tengah dan menghitung ulang jalur planet serta labelnya saat jumlah atau urutan berubah.

| Properti per teknologi | Penggunaan |
| --- | --- |
| `name` | Nama pada planet dan teks alternatif Arsenal. |
| `icon` | `skill:Java-Dark` memilih tile Skill Icons. `devicon:numpy` memilih logo dari katalog Devicon. Refresh daring mengunduh ikon katalog baru yang dipilih ke cache. `bundled:Pygame` dan `bundled:AndroidStudio-Dark` memakai aset yang sudah disertakan dalam paket. |
| `orbit` | Bilangan bulat mulai dari 1. Nomor yang sama berarti satu orbit. Generator memecah orbit yang berisi lebih dari tujuh planet dan menyesuaikan kanvas bila diperlukan. |
| `color` | Warna planet dalam format heksadesimal enam digit. Semua planet memiliki ukuran yang sama pada satu tampilan. |
| `badge` | Opsional. Berisi `label` dan `color`. Tujuh entri awal yang memiliki properti ini menghasilkan tujuh badge bawah. |
| `github_language` | Opsional. Gunakan nama bahasa yang diberikan GitHub bila pemetaan ini tepat. Satelit memerlukan repository publik non-fork dengan bahasa utama yang cocok serta jumlah byte positif untuk bahasa itu. |

Contoh entri Java dalam konfigurasi bawaan.

```json
{
  "name": "Java",
  "icon": "skill:Java-Dark",
  "orbit": 1,
  "color": "#f29360",
  "badge": {"label": "JAVA", "color": "#a33820"},
  "github_language": "Java"
}
```

Untuk memindahkan Bootstrap, cukup pindahkan entrinya dalam daftar atau ubah angka `orbit`. Menghapus satu entri juga menghapus planet dan badge miliknya. Warna dan nama logo dari katalog dapat dipilih lewat konfigurasi. Jika menggunakan desain ikon buatan sendiri, sertakan asetnya dalam `art/skill-icons/` dan catat sumbernya. [Skill Icons](https://github.com/tandpfun/skill-icons/tree/7f7e691e71aec64e8354bf697835e009d1ad80f8/icons) · [Katalog Devicon](https://github.com/devicons/devicon/tree/v2.16.0/icons)

## Pengaturan profil dan data GitHub

| Isi | Asal dan aturan |
| --- | --- |
| About dan Contact | `display_name`, `bio` dan `contacts` di konfigurasi. Foto diambil ulang dari URL avatar publik akun. |
| Featured Projects | `featured_mode: manual` dan `featured` menetapkan pilihan serta urutan. Data GitHub mengisi nama, bahasa, stars, dan deskripsi. `descriptions_if_empty` memberi deskripsi cadangan untuk repo yang kolom deskripsinya kosong. Identicon dibuat dari hash nama lengkap `owner/repo`. |
| Statistik | Jumlah repo publik milik akun, total stars yang diterima repo tersebut, pengikut, dan kontribusi harian yang ditampilkan GitHub ke publik. |
| Terminal CRT | Maksimal delapan commit oleh akun pada branch default repo publik miliknya dan repo featured. SHA, baris pertama pesan, dan waktu committer berasal dari REST API. |
| Meteor | Memakai hingga tiga waktu push terbaru yang berbeda dari daftar aktivitas repo kode publik non-fork milik akun dalam 90 hari. Waktu push mencakup aktivitas kolaborator. Ketika datanya kosong, langit hanya menampilkan bintang latar. |
| Satelit | Untuk setiap teknologi yang cocok, ditampilkan satu repo dengan push terbaru. Alat dan framework memperoleh satelit hanya bila pemetaan didukung data. Keterangan satelit muncul hanya bila ada satelit. |
| Kota dan arcade | Keduanya membaca kalender kontribusi publik untuk 365 tanggal terakhir. Tinggi bangunan mengikuti akar kuadrat jumlah kontribusi. Pesawat arcade menyoroti tanggal aktif. |

Pada snapshot **3 Desember 2026** terdapat **16 repository publik, 15 stars, 3 pengikut, dan 319 kontribusi**. Periode kalender adalah 4 Desember 2025 sampai 3 Desember 2026, dengan 57 hari aktif. Puncaknya 67 kontribusi pada 10 Mei 2026. File `data/public.json` menyimpan bukti dasar per tanggal dan per repo.

## Membangun ulang di Windows

Gunakan Python 3.12 dan jalankan perintah berikut dari folder hasil ekstraksi di PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python generate.py --offline
.\.venv\Scripts\python -m unittest discover -s tests
```

`--offline` merender ulang snapshot terakhir. Untuk mengambil data GitHub publik terbaru, jalankan perintah berikut. Build membuat set keluaran sementara dan mengganti keluaran sebelumnya setelah proses berhasil.

```powershell
.\.venv\Scripts\python generate.py
```

Di Linux atau macOS, buat lingkungan dengan `python3 -m venv .venv` dan gunakan `.venv/bin/python` sebagai interpreter. Refresh lokal memakai akses publik anonim. Apabila batas API tercapai, preview terakhir tetap tersedia dan refresh dapat diulang seusai batas waktu GitHub.

## Pemasangan dan identitas commit

1. Sesudah pemilik profil menyetujui V4, buka repository tujuan dan tinjau perubahan lokal yang sudah ada. [kalanarama/kalanarama](https://github.com/kalanarama/kalanarama)
2. Salin isi ZIP ke root repository. Tempatkan `README.md`, `config.json`, dan `generate.py` sejajar. Sertakan `.github/workflows/` beserta `art/`, `assets/`, `data/`, `preview/` dan `studio/`.
3. Periksa **kedua identitas** di checkout yang akan dipakai. Untuk menerbitkan dengan identitas pemilik, cocokkan nama dan alamat email commit dengan identitas yang memang terverifikasi untuk akun tersebut. Tinjau diff di GitHub Desktop atau Git sebelum commit dan push.

```powershell
git var GIT_AUTHOR_IDENT
git var GIT_COMMITTER_IDENT
git diff
```

Saat penyerahan V4, akun GitHub terautentikasi adalah `kalanarama`, dengan izin **admin** dan **push** pada repository tujuan. Checkout publikasi disiapkan dengan nama **sun** serta alamat noreply berbasis ID akun **kalanarama**, untuk author dan committer. Sebelum memperbarui branch utama, cocokkan kedua identitas commit dengan akun pemilik. Publikasi awal memerlukan persetujuan pemilik.

Workflow `Refresh SUN profile` memeriksa GitHub **setiap lima menit**, pada menit 00, 05, hingga 55 tiap jam. Perubahan konfigurasi atau generator juga memicu pemeriksaan, dan pemilik dapat menjalankannya dari tab **Actions**. GitHub dapat menunda jadwal saat sibuk. Hitungan kontribusi memakai 365 tanggal dari kalender publik GitHub sampai hari ini dalam WIB (`contribution_timezone`).

Setiap pemeriksaan dimulai dari snapshot terakhir di `sun-assets`. Statistik, bahasa, proyek pilihan, aktivitas, delapan commit terbaru, dan foto diperiksa dengan token bawaan Actions. Permintaan bahasa digabungkan, sedangkan permintaan GET memakai validator HTTP bila tersedia. Bila API membatasi atau gagal melengkapi data, profil tetap menyajikan snapshot lengkap terakhir. Waktu tunggu yang diberikan GitHub disimpan di cache Actions.

Statistik dan SVG yang terdampak terbit lebih dulu. Kota dan arcade mengikuti kalender, sedangkan tata surya mengikuti foto, satelit, dan jumlah meteor yang ditampilkan. Commit terbaru langsung tersedia dalam `data/public.json` di `sun-assets`. Terminal hero menggunakan data itu saat render berikutnya, setelah enam jam sejak render terakhir jika isi terminal berubah. Perubahan ilustrasi atau renderer hero serta hilangnya file hero memicu render pada pemeriksaan berikutnya.

Workflow berjalan bergiliran pada runner standar GitHub untuk repository publik. Hasil yang berubah disimpan ke `sun-assets` sebagai `github-actions[bot]`. Pemeriksaan dengan hasil identik selesai tanpa commit. README di `main` merujuk gambar di branch aset. Saat mengubah daftar proyek manual, sertakan README dan konfigurasi dalam commit pemilik agar tautan kartunya ikut berubah. [Workflow](.github/workflows/update.yml)

## Pemeriksaan V4

| Pemeriksaan | Hasil |
| --- | --- |
| Master dan anatomi | SHA-256 master identik dengan artwork pengguna dan V3. Kedua file animasi dibaca ulang sampai frame ke-288. Pada 18.361 piksel interior dari area pose, nilai setiap kanal sama dengan frame pertama di seluruh 288 frame kedua format. |
| Loop dan gerak | WebP dan GIF masing-masing berdurasi 12.000 ms pada ukuran 960 × 540. Selisih rata-rata kanal saat kembali ke awal adalah 0,077 untuk WebP dan 0,092 untuk GIF pada skala 0–255. Keduanya berada di bawah persentil ke-95 selisih antarframe di format masing-masing. Area kucing, telinga, ekor, Zzz, CRT, lampu, headphone, uap, daun, awan, indikator, jam, bintang dan jendela kota memperlihatkan perubahan. Bulan tetap stabil. |
| Bobot aset | Hero utama WebP sekitar 5,53 MiB dan GIF 2,98 MiB. Browser yang mendukung WebP dapat menampilkan lebih banyak warna. PNG dipilih ketika preferensi pengurangan gerak aktif. |
| Teknologi dan orbit | Urutan 7–7–6, tujuh badge, dan keempat kelompok orbit sesuai konfigurasi. Android Studio memakai ikon stabil resmi Android Developers, satu kali di sebelah kanan Visual Studio Code dan satu kali sebagai planet orbit keempat. Pengujian geometri mencakup pergerakan di antara 120 titik lintasan dan sambungan akhir. Di Chromium, 528 posisi per ukuran diuji lintas satu putaran. Semua 20 planet dan label tetap terlihat tanpa tumpang tindih antarnama. Jarak terdekat antartepi planet dalam sampel browser sekitar 33 piksel di desktop dan 12 piksel di kanvas potret. |
| Meteor | Maksimal satu meteor terlihat pada satu waktu. Markup meteor bebas teks. GIF cuplikan empat detik berasal dari lintasan, kepala dan ekor yang dirender langsung dari SVG tata surya. |
| Edit konfigurasi | Generator diperiksa dengan menghapus, menambah, mengurutkan ulang teknologi, menambah orbit, dan mengosongkan daftar. Perubahan diterapkan ke Arsenal dan kedua ukuran tata surya. |
| Bagian V3 | Ke-18 SVG untuk About, statistik, empat kartu proyek, kota, arcade, dan divider identik per byte. Isi Contact identik. Tautan SkillShare menuju `arsenicbreaker/skillShare`. |
| API dan Markdown | Delapan SHA, akun author, tanggal committer, dan baris pertama pesan cocok dengan endpoint commit. Seluruh 365 nilai harian cocok dengan permintaan kalender publik terpisah. Renderer Markdown resmi GitHub memproses 61 rujukan gambar dan varian serta empat tautan proyek. |
| Preview dan paket | Preview diuji pada lebar 1.100, 390 dan 320 piksel, tema terang/gelap serta preferensi pengurangan gerak. Ke-61 rujukan preview cocok dengan file paket. Membangun ulang dari ZIP dengan akses jaringan diblokir menghasilkan 37 keluaran identik per byte. Delapan pengujian lokal lulus. Percobaan dengan pilihan proyek yang tidak terdapat dalam snapshot mempertahankan seluruh hasil build sebelumnya. |
| Workflow | Workflow lolos pemeriksaan actionlint 1.7.7. Struktur YAML, pemicu, izin, identitas bot, dan sintaks shell juga diperiksa. Riwayat eksekusi produksi tersedia di tab Actions. Halaman profil membaca gambar hasil eksekusi dari branch sun-assets. |

Pembesaran atau pengecilan oleh browser memengaruhi keterbacaan huruf kecil pada CRT. Teks alternatif README mencantumkan nama seluruh teknologi. Browser yang membatasi animasi SVG masih mendapat posisi awal dengan seluruh planet. Kualitas warna tertinggi ada pada versi WebP dan ilustrasi sumber. [Atribusi dan lisensi aset](art/CREDITS.md)
