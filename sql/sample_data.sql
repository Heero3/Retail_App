-- =====================================================================
--  ALGOMART - Sample Data (untuk uji coba)
--  Jalankan SETELAH schema.sql
--  Kolom IDENTITY tidak diisi manual: nilainya otomatis 1, 2, 3, ...
--
--  Catatan aplikasi:
--   - Kata sandi admin diisi otomatis oleh setup_database.py
--     (hash PBKDF2, bukan teks biasa).
--   - total_harga kini diisi otomatis oleh trigger, tetapi UPDATE di
--     bawah dibiarkan agar file ini tetap sama dengan dokumen aslinya.
-- =====================================================================

BEGIN;

INSERT INTO supplier (nama_supplier, alamat_supplier, kontak_supplier) VALUES
    ('PT Sumber Pangan Jaya', 'Jl. Daan Mogot No. 12, Jakarta Barat', '021-5551234'),
    ('CV Segar Abadi',        'Jl. Raya Serpong No. 8, Tangerang',    '0812-1111-2222'),
    ('PT Rumah Tangga Makmur','Jl. Gatot Subroto No. 45, Jakarta',    '021-5559876');

INSERT INTO administrator (nama_admin, email_admin) VALUES
    ('Rina Kusuma', 'rina@algomart.id'),
    ('Budi Santoso', 'budi@algomart.id');

INSERT INTO produk (kode_sku, nama_produk, harga_produk, jumlah_stok, id_supplier, id_admin) VALUES
    ('SKU-BRS-001', 'Beras Premium 5kg',     72000.00, 40, 1, 1),
    ('SKU-MYK-001', 'Minyak Goreng 2L',      38500.00, 60, 1, 1),
    ('SKU-SYR-001', 'Sayur Bayam 250g',       6000.00, 25, 2, 2),
    ('SKU-DTJ-001', 'Deterjen Bubuk 800g',   24000.00, 30, 3, 2),
    ('SKU-SBN-001', 'Sabun Mandi Cair 450ml',29500.00,  0, 3, 1);

INSERT INTO konsumen (nama_konsumen, email_konsumen, telepon_konsumen) VALUES
    ('Andi Wijaya',   'andi.w@mail.com',   '0813-2000-0001'),
    ('Siti Rahma',    'siti.r@mail.com',   '0813-2000-0002'),
    ('Kevin Hartono', 'kevin.h@mail.com',  '0813-2000-0003');

INSERT INTO transaksi (id_konsumen, status_transaksi) VALUES
    (1, 'pending'),
    (2, 'pending'),
    (1, 'pending');

INSERT INTO rincian_transaksi (id_transaksi, kode_sku, jumlah_beli, harga_satuan) VALUES
    (1, 'SKU-BRS-001', 1, 72000.00),
    (1, 'SKU-MYK-001', 2, 38500.00),
    (2, 'SKU-SYR-001', 3,  6000.00),
    (2, 'SKU-DTJ-001', 1, 24000.00),
    (3, 'SKU-MYK-001', 1, 38500.00);

-- Sementara total_harga dihitung manual dengan UPDATE.
-- (Di database aplikasi, trigger sudah mengisinya otomatis.)
UPDATE transaksi t
SET total_harga = (SELECT COALESCE(SUM(r.subtotal), 0)
                   FROM rincian_transaksi r
                   WHERE r.id_transaksi = t.id_transaksi);

INSERT INTO pembayaran (id_transaksi, no_pembayaran, jenis_pembayaran, jumlah_pembayaran) VALUES
    (1, 'PAY-20261119-0001', 'e-wallet', 149000.00),
    (2, 'PAY-20261119-0002', 'tunai',     42000.00);

UPDATE transaksi SET status_transaksi = 'lunas' WHERE id_transaksi IN (1, 2);

INSERT INTO keluhan_pelanggan (jenis_kendala, deskripsi_keluhan, id_konsumen, id_admin, status_keluhan) VALUES
    ('Produk rusak',     'Kemasan minyak goreng bocor saat diterima.', 1, 1,    'diproses'),
    ('Pembayaran gagal', 'Saldo terpotong tapi status masih pending.', 2, NULL, 'baru');

COMMIT;
