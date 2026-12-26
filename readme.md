# Blueprint Aplikasi ERP Penjualan, Pembelian, dan Produksi

## 📥 Unduhan

### Versi Terbaru — v1.0.0

| Platform | File | Ukuran | Unduhan |
|---|---|---|---|
| Windows | `GSP-ERP.exe` | 14 MB | [⬇️ Download GSP-ERP.exe](https://github.com/kenediperes1998/GSP-Software/releases/download/v1.0.0/GSP-ERP.exe) |

> ⚠️ **Catatan:** Aplikasi ini dibuild untuk Windows.

### 📖 Dokumentasi

- 📁 [Dokumentasi Lengkap](Dokumentasi/)
- 📄 [README](readme.md)

### 🏷️ Riwayat Rilis

Semua versi rilis tersedia di halaman [Releases](https://github.com/kenediperes1998/GSP-Software/releases).

## 1. Tujuan dan batas spesifikasi

Dokumen ini merangkum rancangan aplikasi ERP berdasarkan gambar antarmuka yang tersedia. Sistem yang terlihat adalah aplikasi desktop operasional PT Global Sejahtera Polymer, dengan menu **Master**, **Transaction**, **Report**, dan **General Ledger**. Fokus bisnisnya meliputi data barang dan mitra, pembelian, penjualan, persediaan, produksi, piutang, utang, serta kas/bank.

Blueprint ini menjelaskan fungsi dan struktur yang tampak atau dapat disimpulkan dari layar. Gambar tidak menunjukkan aturan validasi lengkap, isi seluruh form, hak akses, prosedur akuntansi, maupun perilaku saat penyimpanan. Karena itu, bagian yang belum terkonfirmasi diberi label **perlu dikonfirmasi**. Replikasi piksel demi piksel juga memerlukan font, ikon, logo, ukuran layar, dan aset asli.

## 2. Bentuk aplikasi dan pola antarmuka

- **Jenis aplikasi:** desktop multi-window/MDI. Jendela utama menampung beberapa form yang dapat dibuka dari menu.
- **Tata letak:** menu utama horizontal di bagian atas; area kerja abu-abu; form anak berwarna biru muda; toolbar berisi tindakan; tabel detail di area tengah; ringkasan angka di bagian bawah.
- **Ukuran acuan tangkapan layar:** 1366 × 768. Form dan kontrol perlu menyesuaikan resolusi tanpa menghilangkan kolom penting.
- **Pola form transaksi:** toolbar `New`, `Save`, `Find`, `Print`, `Delete` (tindakan berbeda per form); nomor dokumen dan tanggal; pihak terkait; referensi dokumen; tabel item; ringkasan kuantitas dan nilai; pesan bantuan pintasan seperti F2.
- **Pola laporan:** filter di bagian atas, tombol `Clear` dan `Process`, hasil dalam grid, ringkasan di bawah, serta opsi cetak dan ekspor Excel. Sebagian laporan memiliki pilihan Summary/Detail, status, atau cetak ringkasan/rincian.
- **Navigasi data master:** tab `Editing` dan `Browsing`, kontrol pindah record, pencarian, serta status aktif.
- **Bahasa:** label UI pada tangkapan layar campuran Inggris dan Indonesia. Tentukan kamus istilah dan konsistensi bahasa sebelum implementasi.

## 3. Peta modul

### Master

1. **Items**
   - Data terlihat: Item ID, nama dan alias, grup, merek, gudang, rak, status Active, Non Stock, Assemblies.
   - Harga: Last Purchase, Sales Price, Margin %, Bottom Price, Margin %.
   - Satuan: unit default untuk pembelian/penjualan dan konversi unit besar.
   - Informasi tambahan: dimensi panjang/lebar/tinggi/volume, metode average cost.
   - Tab yang tampak: Editing, Unit of Measure, Assemblies, Others, Picture, Browsing.
2. **Supplier**
   - Supplier ID, nama, badan usaha, kontak, email, telepon/faks, NPWP, batas kredit, termin kredit, tanggal bergabung, lokal/impor, jam kerja, area, rute, alamat, info/bank, status aktif.
3. **Customer**
   - Customer ID, nama, badan usaha, kontak, email, telepon/faks, NPWP, batas kredit, termin, tanggal bergabung, tipe harga, salesman, jam kerja, area, rute, alamat, delivery, info lain, status aktif.
4. **Master referensi yang dibutuhkan dari form/menu:** gudang, grup/merek barang, satuan dan konversi, area/rute, salesman, buyer, metode pembayaran, kurs/mata uang, akun buku besar, mesin produksi. Keberadaan layar pengelolaan masing-masing belum terlihat.

### Transaction

**Pembelian**
- Purchase Order (PO)
- Goods Received Note (GRN/Receive)
- Purchase Invoice (PI)
- Direct Purchase
- Purchase Return
- Purchase Payment

**Penjualan**
- Pre-SO Header dan Pre-SO Detail
- Sales Order (SO)
- Delivery Order (DO)
- Sales Invoice (SI)
- Direct Sales
- Sales Return
- Sales Receipt

**Produksi**
- Work Order / Job Order
- Work Order with Sales
- Penerbitan bahan baku, BOM/assembly, proses cutting dan printing, biaya produksi, gudang dan mesin.

### Report

**Pembelian:** PO Summary/Detail/Outstanding; Receive Summary/Detail/Outstanding; Purchase Invoice Summary/Detail; Direct Purchase Summary/Detail; Purchase Return Summary/Detail; Purchase Analysis; Aging, Mutation, Card, Payment, dan Outstanding of Payable.

**Penjualan:** SO Summary/Detail/Outstanding; Delivery Summary/Detail/Outstanding; Sales Invoice Summary/Detail/Tracking; Direct Sales Summary/Detail/Payment; Sales Return Summary/Detail; Aging, Mutation, Card, Payment, dan Outstanding of Receivable.

**Produksi:** Work Order dan Work Order with Sales.

### General Ledger

- Account
- Cash and Bank Payment
- Cash and Bank Deposit
- Subsidiary Ledger

Detail posting jurnal, periode akuntansi, dan laporan buku besar lainnya belum terlihat.

## 4. Alur operasional utama

### Pembelian reguler

1. Buat PO: pilih supplier, tanggal, gudang, buyer, mode Cash/Credit, kurs, referensi, PPN, lalu masukkan item, kuantitas, satuan, harga, dan diskon.
2. Simpan PO dan pantau status outstanding.
3. Buat GRN dengan mengambil PO; catat jumlah diterima per item dan gudang. Sistem memperbarui penerimaan dan saldo stok.
4. Buat PI dengan mengambil GRN; masukkan tanggal jatuh tempo, mode pembayaran, referensi, PPN, dan nilai item.
5. Catat pembayaran supplier; kurangi saldo utang dan catat transaksi kas/bank.
6. Untuk retur, referensikan dokumen pembelian/penerimaan/invoice yang sesuai, catat item dan kuantitas retur, lalu sesuaikan stok dan utang.

### Pembelian langsung

Direct Purchase memasukkan supplier, tanggal, gudang, pembayaran/kredit dan rincian barang tanpa rangkaian PO–GRN. Form yang terlihat memiliki kolom tanggal kedaluwarsa per item, kurs, referensi, PPN, DP, diskon, dan total.

### Penjualan

1. Pre-SO dapat mencatat kebutuhan atau spesifikasi awal pelanggan, termasuk alamat, salesman, PIC, PPN, nilai owing, tujuan PO, konfirmasi alamat, opsi produksi/ukuran/warna, jadwal kirim, pembayaran, ekspedisi, packing, dan komisi.
2. Buat SO: pilih customer, gudang, salesman, mode pembayaran, kurs, toleransi DO, PPN, referensi, dan item. Tab Production, Delivery, Finance menyimpan informasi terkait.
3. Buat DO dari SO; catat barang dan kuantitas yang dikirim. Pantau jumlah yang belum dikirim.
4. Buat SI dari DO; catat jatuh tempo, PPN, referensi dan nilai tagihan.
5. Catat Sales Receipt untuk pelunasan; saldo piutang dan kas/bank diperbarui.
6. Direct Sales menangani transaksi tanpa alur SO/DO terpisah. Sales Return mencatat barang kembali dan penyesuaian yang relevan.

### Produksi

1. Buat Work Order dan tentukan tanggal, tanggal target, gudang, mesin, referensi, serta SO opsional.
2. Catat bahan baku yang dikeluarkan.
3. Ambil/komposisikan BOM atau assembly, jumlah hasil, dan catatan proses cutting/printing.
4. Catat biaya berdasarkan akun, keterangan, dan nilai.
5. Saat diselesaikan, kurangi bahan baku dan tambahkan hasil produksi ke persediaan; simpan keterkaitan ke SO bila ada.

Langkah posting, pembatalan, revisi dokumen, dan kapan stok/utang/piutang berubah **perlu dikonfirmasi**.

## 5. Rancangan data inti

Gunakan basis data relasional. Setiap tabel transaksi memiliki primary key internal, nomor dokumen unik, tanggal, status, pembuat, waktu dibuat/diubah, dan bila diperlukan informasi pembatalan. Jangan memakai nama tampilan sebagai foreign key.

| Entitas | Isi utama dan hubungan |
|---|---|
| `items` | kode, nama, alias, grup, merek, status, jenis stok/non-stok/assembly, gudang/rak default, harga, metode biaya, dimensi |
| `item_uoms` | item, satuan, faktor konversi, satuan pembelian/penjualan |
| `item_boms` | barang hasil, komponen, kuantitas komponen, satuan, versi/aktif |
| `partners` | tipe supplier/customer, kode, nama, badan usaha, kontak, identitas pajak, alamat, status, termin dan batas kredit |
| `warehouses` | kode, nama, lokasi dan status |
| `users`, `roles`, `permissions` | identitas pengguna, role, hak modul dan tindakan |
| `purchase_orders`, `purchase_order_lines` | header PO dan detail barang; status, supplier, gudang, buyer, mata uang, PPN, diskon, total |
| `goods_receipts`, `goods_receipt_lines` | penerimaan; referensi PO, supplier, gudang, item, kuantitas diterima |
| `purchase_invoices`, `purchase_invoice_lines` | invoice supplier; referensi GRN, jatuh tempo, pajak, nilai dan status pembayaran |
| `purchase_returns`, `purchase_return_lines` | retur pembelian, referensi, item dan kuantitas |
| `sales_orders`, `sales_order_lines` | SO, customer, gudang, salesman, terms, pajak, item/harga/kuantitas dan status |
| `deliveries`, `delivery_lines` | DO, referensi SO, item dikirim dan status |
| `sales_invoices`, `sales_invoice_lines` | SI, referensi DO, jatuh tempo, pajak, nilai dan status penerimaan |
| `sales_returns`, `sales_return_lines` | retur penjualan dan item/kuantitas yang dikembalikan |
| `payments` | penerimaan/pembayaran, partner, invoice terkait, tanggal, metode, akun kas/bank, jumlah dan referensi |
| `direct_purchases`, `direct_sales` + lines | dokumen pembelian/penjualan langsung beserta baris detail |
| `pre_sales_orders`, `pre_sales_order_lines` | header/detail spesifikasi awal yang mendahului SO |
| `work_orders`, `work_order_materials`, `work_order_costs` | Work Order, bahan keluar, hasil, proses, mesin, biaya dan link SO |
| `stock_movements` | ledger pergerakan stok: tanggal, item, gudang, sumber dokumen, masuk, keluar, biaya |
| `accounts`, `journal_entries`, `journal_lines` | bagan akun dan jurnal debit/kredit yang dihasilkan/diinput |
| `audit_logs` | pengguna, tindakan, entitas, record, waktu dan perubahan penting |

Semua kuantitas dan nominal sebaiknya menggunakan tipe desimal presisi tetap. Simpan mata uang, nilai kurs, dan nilai pajak pada dokumen agar transaksi historis tidak berubah saat master diperbarui.

## 6. Perhitungan dan aturan bisnis awal

- Subtotal baris = kuantitas × harga, dengan aturan satuan dan pembulatan yang dikonfirmasi.
- Diskon dapat berupa persen dan/atau nominal; urutan penerapan diskon terhadap PPN **perlu dikonfirmasi**.
- Total dokumen menampilkan subtotal, diskon, PPN, DP/DP PPN bila berlaku, biaya CIF bila berlaku, dan net total sebagaimana terlihat di form pembelian/penjualan.
- PPN pada layar menyediakan pilihan Yes/No dan Include/Exclude/None. Definisi setiap pilihan serta tarif harus dikonfigurasi, tidak di-hard-code.
- PO/SO outstanding = kuantitas pesanan − kuantitas diterima/dikirim yang sah.
- Piutang/utang = nilai invoice − alokasi pembayaran/retur/kredit yang sah. Dukung pembayaran sebagian dan lebih dari satu invoice jika aturan bisnis mengizinkan.
- Stok dihitung dari ledger mutasi per item, gudang, dan satuan dasar. Transaksi yang telah diposting tidak boleh menghapus jejak; koreksi memakai pembatalan atau dokumen koreksi.
- Nomor dokumen tampak memiliki prefiks jenis dan tanggal, tetapi format, reset sequence, dan konkurensi nomor **perlu dikonfirmasi**.
- Simpan seluruh header, baris detail, mutasi stok, dan posting akuntansi dalam satu transaksi database agar tidak terjadi data parsial.

## 7. Spesifikasi layar dan tindakan umum

### Layar Master

Sediakan mode tambah, ubah, simpan, hapus/nonaktifkan, cari, navigasi record, dan browsing. Gunakan validasi kode unik, field wajib, relasi master, serta konfirmasi untuk perubahan yang memengaruhi transaksi. Master yang telah dipakai transaksi sebaiknya dinonaktifkan, bukan dihapus.

### Layar Transaksi

Header mencakup nomor otomatis/manual sesuai kebijakan, tanggal, pihak, alamat, referensi, gudang, mode pembayaran, kurs, informasi lain, buyer/salesman, dan pajak sesuai tipe dokumen. Grid detail mendukung pemilihan item, kuantitas, UOM, harga, diskon, total, serta penambahan beberapa baris. Ringkasan dihitung ulang ketika baris berubah.

Tindakan minimum: buat baru, simpan, cari/buka, cetak, hapus atau batalkan sesuai status, dan ambil sumber dokumen (mis. `Get Purchase Order`, `Get Receive Note`, `Get Delivery Order`). Cegah pengambilan kuantitas melebihi sisa sumber dokumen.

### Layar Laporan

Filter umum: periode awal/akhir, partner, item, gudang, nomor dokumen, status; filter khusus disesuaikan jenis laporan. `Process` memuat hasil; `Clear` mengembalikan filter. Sediakan ringkasan dan detail, total footer, cetak, dan ekspor Excel. Laporan Outstanding dan Aging harus mengikuti tanggal cut-off dan aturan alokasi pembayaran.

## 8. Hak akses, audit, dan keamanan operasional

Role contoh yang perlu dikonfirmasi: Admin, Purchasing, Gudang, Sales, Produksi, Finance, dan Viewer. Hak akses dipisah untuk melihat, membuat, mengubah, menghapus/membatalkan, menyetujui, mencetak, mengekspor, dan mengubah master. Catat audit untuk perubahan master dan transaksi penting. Jangan menaruh password atau kredensial database pada konfigurasi yang dapat dibaca pengguna. Batasi akses jaringan/database sesuai kebijakan perusahaan.

## 9. Rekomendasi urutan implementasi

1. **Konfirmasi proses:** aturan posting, status dokumen, pajak, kurs, satuan, persediaan, termin, pembayaran, approval, role, format nomor, cetak dan ekspor.
2. **Fondasi:** autentikasi/role, master barang/partner/gudang/satuan, audit, konfigurasi perusahaan.
3. **Pembelian dan stok:** PO → GRN → PI → pembayaran/retur, direct purchase, outstanding.
4. **Penjualan dan piutang:** Pre-SO → SO → DO → SI → penerimaan, direct sales, retur.
5. **Produksi:** BOM, Work Order, konsumsi bahan, hasil, biaya dan kaitan SO.
6. **Akuntansi dan laporan:** kas/bank, akun/jurnal, aging/card/mutation, ringkasan/detail dan ekspor.
7. **Uji penerimaan:** uji alur ujung-ke-ujung, stok parsial, pembayaran parsial, retur, pembatalan, duplikasi, hak akses, pembulatan, dan ekspor/cetak.

## 10. Hal yang perlu dikonfirmasi sebelum membangun versi “sama persis”

1. Apakah targetnya aplikasi desktop Windows seperti contoh, atau aplikasi web?
2. Apakah tersedia akses ke sistem lama untuk menguji klik dan alur, bukan hanya screenshot?
3. Mohon sediakan contoh data anonim, format laporan/cetak, daftar seluruh field, dan aturan pajak/stok/akuntansi.
4. Tentukan basis data, jumlah pengguna bersamaan, cara deployment, backup/restore, dan integrasi yang dibutuhkan.
5. Pastikan hak penggunaan logo, ikon, nama, dan aset UI yang akan ditiru.

Dengan bukti saat ini, blueprint ini dapat menjadi dasar membuat aplikasi ERP dengan cakupan dan pola layar yang serupa. Kesamaan fungsi dapat ditingkatkan setelah aturan bisnis dan perilaku layar dikonfirmasi; kesamaan visual penuh memerlukan aset dan spesifikasi UI tambahan.

## 11. Alur fungsi yang tersedia pada implementasi

1. Isi master Items, Supplier, Customer, dan Warehouses terlebih dahulu. Kode master harus unik; master yang sudah dipakai dinonaktifkan, bukan dihapus.
2. Dokumen transaksi disimpan sebagai **draft**. Periksa nomor/tanggal, partner, gudang, item, kuantitas, harga, diskon, dan tarif pajak sebelum memilih **Post**. Dokumen posted tidak dapat diubah atau dihapus.
3. Alur pembelian reguler: Purchase Order → Goods Received Note → Purchase Invoice → Purchase Payment. Alur penjualan reguler: Sales Order → Delivery Order → Sales Invoice → Sales Receipt. GRN/DO/invoice mengambil nomor sumber; posting menolak kuantitas yang melebihi sisa sumber.
4. Posting penerimaan/pengeluaran memperbarui ledger stok per barang dan gudang. Barang keluar ditolak bila stok tidak mencukupi; biaya stok menggunakan biaya rata-rata bergerak.
5. Untuk produksi, buat BOM barang hasil terlebih dahulu. Work Order mengonsumsi komponen sesuai BOM dan menambahkan barang hasil ke stok secara atomik.
6. Sales Receipt dan Purchase Payment memerlukan invoice posted dan membatasi pembayaran pada sisa tagihan. Cash & Bank Deposit/Payment memerlukan akun kas/bank dan akun lawan yang aktif.
7. Laporan menyediakan Summary, Detail, Outstanding, Aging, Payment, dan Mutation sesuai kategorinya. Hasil laporan dapat diekspor sebagai CSV. General Ledger menampilkan saldo akun dan subsidiary ledger dari jurnal posted.

Chart of accounts awal yang dibuat otomatis menggunakan kode `1000` (Cash and Bank), `1100` (Accounts Receivable), `1200` (Inventory), `2000` (Accounts Payable), `2050` (Goods Received Not Invoiced), `4000` (Sales Revenue), dan `5000` (Cost of Goods Sold). Tarif pajak dokumen dimulai dari 0% dan harus diisi sesuai kebijakan perusahaan; perlakuan pajak dan pemetaan akun pajak masih perlu dikonfirmasi.