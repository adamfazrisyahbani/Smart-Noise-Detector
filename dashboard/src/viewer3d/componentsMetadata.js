/**
 * Metadata komponen perangkat fisik CNMS untuk visualisasi 3D interaktif.
 * Membedakan secara tegas antara:
 * - "confirmed": Komponen yang sudah ditentukan di kode/rancangan proyek.
 * - "proposed": Komponen konseptual / usulan placeholder (belum final manufaktur).
 */

export const PRODUCT_BRANDING = {
  title: "SMART CAMPUS NOISE MONITORING DEVICE",
  subtitle: "IoT-Based Intelligent Environmental Noise Monitoring System.",
  stageBadge: "Prototype Konsep 3D · Non-Manufaktur Final",
};

export const DESIGN_DISCLAIMERS = [
  "Visualisasi ini adalah prototype konsep desain fisik, bukan gambar teknik manufaktur final maupun bukti pengujian kelistrikan atau ketahanan IP rating.",
  "Komponen ESP32 dan mikrofon I2S INMP441 berasal dari rancangan proyek berjalan, sedangkan carrier PCB, modul proteksi daya, LED light-pipe, dan bentuk casing masih berstatus usulan (placeholder).",
  "Perangkat menghitung estimasi Leq/Lmax/Lmin ber-A-weighting secara lokal dan tidak pernah merekam, menyimpan, atau mengirim audio mentah.",
];

export const COMPONENT_METADATA = {
  inmp441_sensor: {
    id: "inmp441_sensor",
    order: 1,
    name: "Sensor Suara I2S INMP441",
    shortLabel: "Mikrofon I2S INMP441",
    category: "Sensor Akustik Utama",
    status: "confirmed",
    statusLabel: "Komponen Terpilih Proyek",
    dimensions:
      "Breakout PCB ~14,0 × 14,0 × 1,6 mm; paket MEMS ~4,72 × 3,76 × 1,0 mm (acuan datasheet)",
    functionSummary:
      "Menangkap gelombang tekanan suara melalui antarmuka digital I2S (24-bit dalam frame 32-bit, 48 kHz) menuju ESP32 untuk estimasi tingkat kebisingan ber-A-weighting.",
    placementNote:
      "Diposisikan di ruang akustik bagian atas casing dan terisolasi dari area panas regulator/RF ESP32, tepat menghadap lubang masuk suara depan agar sensitivitas tidak terhalang.",
    technicalNotes: [
      "Pin I2S rancangan firmware (TODO-VERIFY per board): SCK=GPIO26, WS=GPIO25, SD=GPIO33, L/R=GND.",
      "Sensitivitas datasheet: -26 dBFS @ 94 dB SPL, AOP 120 dB SPL; wajib offset kalibrasi per unit.",
      "Privasi terjaga: audio mentah hanya diproses di RAM lalu dibuang setelah agregat Leq selesai.",
    ],
  },
  esp32_devkit: {
    id: "esp32_devkit",
    order: 2,
    name: "Mikrokontroler ESP32-DevKitC V4",
    shortLabel: "ESP32-DevKitC V4",
    category: "Komputasi & Komunikasi IoT",
    status: "confirmed",
    statusLabel: "Komponen Terpilih Proyek",
    dimensions:
      "PCB ~27,9 × 54,4 × 1,6 mm; 2×19 pin header jarak baris 25,4 mm & pitch 2,54 mm (acuan datasheet)",
    functionSummary:
      "Menjalankan DSP IIR A-weighting biquad 48 kHz, agregasi Leq/Lmax/Lmin, ring buffer offline LittleFS, sinkronisasi NTP, dan publikasi MQTT JSON v1 via Wi-Fi.",
    placementNote:
      "Dipasang vertikal di bagian bawah-kiri carrier PCB dengan port Micro-USB mengarah ke bukaan bawah casing serta antena meander PCB menghadap ke atas menjauhi bidang tembaga.",
    technicalNotes: [
      "PlatformIO target: esp32dev (framework Arduino).",
      "Mendukung mode Wi-Fi/MQTT TLS opsional dan penyimpanan antrean lokal hingga 720 record (12 jam @ 60 dtk) saat internet terputus.",
      "Konektor Micro-USB sejajar bukaan bawah casing untuk daya 5V maupun pemrograman/serial debug.",
    ],
  },
  acoustic_guard: {
    id: "acoustic_guard",
    order: 3,
    name: "Bezel, Mesh & Collar Akustik",
    shortLabel: "Port & Mesh Akustik",
    category: "Proteksi Sensor Suara",
    status: "proposed",
    statusLabel: "Usulan / Placeholder",
    dimensions:
      "Bezel luar ~Ø 21 mm; bukaan akustik efektif ~Ø 13,6 mm dengan mesh berlubang & collar EPDM (estimasi konsep)",
    functionSummary:
      "Melindungi diafragma MEMS dari debu ringan dan sentuhan jari sambil menjaga jalur masuk gelombang suara tetap terbuka tanpa redaman berlebih.",
    placementNote:
      "Terpasang tepat di muka depan casing bagian atas dan menyambung dengan collar EPDM ke modul INMP441 untuk mengurangi pantulan rongga internal.",
    technicalNotes: [
      "Desain lubang simetris memastikan mikrofon tidak tertutup dinding solid casing.",
      "Untuk pemakaian luar ruang (konsep terpisah), elemen ini perlu diganti membran hidrofobik ePTFE.",
    ],
  },
  carrier_pcb: {
    id: "carrier_pcb",
    order: 4,
    name: "Carrier / Prototype PCB Penghubung",
    shortLabel: "Carrier PCB (Usulan)",
    category: "Komponen Pendukung",
    status: "proposed",
    statusLabel: "Usulan / Placeholder",
    dimensions: "~70 × 98 × 1,6 mm material FR4 (estimasi konsep)",
    functionSummary:
      "Menyatukan dudukan socket ESP32, jalur sinyal I2S menuju INMP441, titik LED status, dan subsistem daya secara rapi tanpa kabel melayang.",
    placementNote:
      "Terpasang pada 4 standoff kuningan M2.5 di dalam casing belakang sebagai bidang acuan mekanis utama.",
    technicalNotes: [
      "Pada prototype awal dapat berupa perfboard/veroboard sebelum dicetak sebagai PCB 2-layer.",
      "Mempermudah penggantian modul ESP32 atau INMP441 melalui pin socket betina tanpa menyolder ulang.",
    ],
  },
  power_module: {
    id: "power_module",
    order: 5,
    name: "Sub-Modul Daya & Proteksi 5V",
    shortLabel: "Modul Daya & Proteksi",
    category: "Kelompok Catu Daya",
    status: "proposed",
    statusLabel: "Usulan / Placeholder",
    dimensions: "~18 × 32 mm dengan terminal sekrup 2-pin & filter LC/TVS (estimasi konsep)",
    functionSummary:
      "Usulan jalur input daya alternatif 5V DC terproteksi (filter kapasitor, choke, dan dioda TVS) di samping port Micro-USB standar ESP32.",
    placementNote:
      "Ditempatkan di sisi kanan-bawah carrier PCB terpisah dari sensor akustik INMP441.",
    technicalNotes: [
      "Belum merupakan skema kelistrikan final; belum diuji keandalan surge/ESD di laboratorium.",
      "Saat menggunakan adaptor USB 5V standar langsung ke ESP32, blok terminal opsional ini dapat tidak dipasang.",
    ],
  },
  status_led: {
    id: "status_led",
    order: 6,
    name: "Indikator Status LED & Light-Pipe",
    shortLabel: "Indikator Status LED",
    category: "Antarmuka Visual Perangkat",
    status: "proposed",
    statusLabel: "Usulan / Placeholder",
    dimensions: "Diffuser light-pipe ~13,2 × 3,0 mm di panel depan (estimasi konsep)",
    functionSummary:
      "Menampilkan status operasional node (Wi-Fi terhubung, kirim MQTT, atau kondisi peringatan/offline) langsung di bodi perangkat.",
    placementNote:
      "Emitter SMD berada di tepi bawah carrier PCB dan diteruskan ke panel depan melalui light-pipe polikarbonat buram.",
    technicalNotes: [
      "Indikasi visual non-suara agar perangkat tidak menimbulkan gangguan akustik tambahan di ruang sunyi.",
    ],
  },
  mounting_hardware: {
    id: "mounting_hardware",
    order: 7,
    name: "Standoff, Harness I2S & Pengencang",
    shortLabel: "Dudukan & Kabel I2S",
    category: "Mekanik & Koneksi Internal",
    status: "proposed",
    statusLabel: "Usulan / Placeholder",
    dimensions: "4 standoff M2.5 (10 mm), sekrup M3 sudut, dan harness 6 kabel I2S (estimasi)",
    functionSummary:
      "Menjaga kekakuan pemasangan PCB terhadap getaran struktur dinding sekaligus mengorganisir 6 jalur koneksi antara modul mikrofon dan mikrokontroler.",
    placementNote:
      "Standoff berada di keempat sudut carrier PCB; harness kabel melintang singkat dari atas ESP32 ke header INMP441.",
    technicalNotes: [
      "Sekrup belakang memungkinkan casing dibuka cepat saat kalibrasi lapangan atau penggantian sensor.",
    ],
  },
  front_shell: {
    id: "front_shell",
    order: 8,
    name: "Casing Penutup Depan (ABS Matte)",
    shortLabel: "Casing Depan",
    category: "Casing Industrial",
    status: "proposed",
    statusLabel: "Usulan / Placeholder",
    dimensions: "Dimensi total rakitan ~84 × 118 × 42 mm, dinding ~2,5 mm (estimasi konsep)",
    functionSummary:
      "Pelindung muka bernuansa industrial modern minimalis dengan bukaan akustik khusus, jendela LED status, dan kisi ventilasi samping pasif.",
    placementNote:
      "Menutup seluruh rangkaian dari sisi depan (+Z) tanpa sekrup yang terlihat agar menyatu dengan interior ruang kampus.",
    technicalNotes: [
      "Kisi ventilasi ditempatkan di sisi kiri/kanan (bukan sisi atas) untuk mengurangi penumpukan debu vertikal.",
      "Warna putih-abu matte + aksen biru slate agar mudah dikenali sebagai perangkat monitoring kampus.",
    ],
  },
  back_shell: {
    id: "back_shell",
    order: 9,
    name: "Casing Belakang & Bracket Dinding",
    shortLabel: "Casing Belakang & Bracket",
    category: "Casing & Pemasangan",
    status: "proposed",
    statusLabel: "Usulan / Placeholder",
    dimensions: "Rumah belakang ~84 × 118 mm dengan pelat bracket ~56 × 86 mm (estimasi konsep)",
    functionSummary:
      "Menampung dudukan PCB, alur keluar kabel Micro-USB di sisi bawah, 4 bos sekrup perawatan, lubang keyhole, dan pelat bracket pemasangan dinding/tiang.",
    placementNote:
      "Menempel pada dinding koridor, ruang kelas, perpustakaan, atau tiang lab dengan kabel daya mengarah rapi ke bawah.",
    technicalNotes: [
      "Akses perawatan dibuka dari 4 sekrup belakang sehingga perawatan tidak merusak klip snap.",
    ],
  },
};

export const COMPONENT_LIST = Object.values(COMPONENT_METADATA).sort((a, b) => a.order - b.order);

export const ENCLOSURE_ENVIRONMENTS = [
  {
    id: "indoor",
    title: "Desain Utama — Area Indoor Kampus",
    locations: "Ruang Kelas, Koridor Tertutup, Perpustakaan, Laboratorium",
    badge: "Model 3D yang Ditampilkan",
    summary:
      "Menggunakan casing ABS berventilasi samping pasif dengan lubang akustik langsung ber-grille terbuka agar sensitivitas mikrofon MEMS optimal dan panas ESP32 terdisipasi alami.",
    specs: [
      "Ventilasi: Kisi louver pasif kiri-kanan untuk aliran udara alami.",
      "Port Suara: Grille berlubang terbuka + collar isolasi EPDM (tanpa lapisan kedap air tebal).",
      "Catu Daya: Adaptor USB 5V standar melalui bukaan bawah dengan pengunci kabel.",
      "Perawatan: 4 sekrup pojok M3 dari belakang; modul socket mudah dicabut-pasang.",
    ],
  },
  {
    id: "outdoor",
    title: "Adaptasi Konsep — Area Semi-Outdoor / Luar Ruangan",
    locations: "Teras Terbuka, Selasar Luar, Area Parkir/Taman Kampus",
    badge: "Memerlukan Modifikasi Casing (Belum Diuji IP)",
    summary:
      "Casing indoor berventilasi pada visualisasi ini TIDAK langsung cocok untuk paparan hujan atau kelembapan tinggi. Pemasangan luar ruang membutuhkan desain enclosure tertutup khusus.",
    specs: [
      "Penutup Akustik: Mengganti grille terbuka dengan membran hidrofobik/oleofobik (mis. ePTFE) + tudung pelindung hujan.",
      "Kelistrikan & Kabel: Menggunakan cable gland kedap pada lubang kabel serta seal gasket karet penuh antar belahan casing.",
      "Ventilasi: Menghilangkan lubang kisi samping terbuka dan memakai katup penyeimbang tekanan jika diperlukan.",
      "Catatan Penting: Belum ada klaim kepatuhan IP65/IP67 pada tahap konsep 3D ini.",
    ],
  },
];

export const CAMERA_PRESETS = [
  { id: "perspective", label: "3D Perspektif" },
  { id: "front", label: "Depan" },
  { id: "back", label: "Belakang" },
  { id: "side", label: "Samping" },
  { id: "top", label: "Atas" },
  { id: "exploded", label: "Exploded" },
  { id: "internal", label: "Potongan Internal" },
];
