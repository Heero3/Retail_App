-- =====================================================================
--  ALGOMART - SQL Script v1 (DDL)
--  DBMS   : PostgreSQL
--  Sumber : TRD v2 Algomart (disesuaikan untuk aplikasi Python)
-- =====================================================================
--  Perbedaan dari skrip asli:
--   1. administrator.kata_sandi ditambahkan untuk login admin.
--   2. Trigger hitung_total_transaksi() mengisi transaksi.total_harga
--      otomatis dari rincian_transaksi (sesuai catatan pada file sample).
-- =====================================================================

DROP TABLE IF EXISTS keluhan_pelanggan  CASCADE;
DROP TABLE IF EXISTS pembayaran         CASCADE;
DROP TABLE IF EXISTS rincian_transaksi  CASCADE;
DROP TABLE IF EXISTS transaksi          CASCADE;
DROP TABLE IF EXISTS produk             CASCADE;
DROP TABLE IF EXISTS konsumen           CASCADE;
DROP TABLE IF EXISTS administrator      CASCADE;
DROP TABLE IF EXISTS supplier           CASCADE;

DROP FUNCTION IF EXISTS hitung_total_transaksi() CASCADE;


-- ---------------------------------------------------------------------
-- 1. TABEL INDUK (tidak punya FK)
-- ---------------------------------------------------------------------

CREATE TABLE supplier (
    id_supplier      INT           GENERATED ALWAYS AS IDENTITY,
    nama_supplier    VARCHAR(100)  NOT NULL,
    alamat_supplier  VARCHAR(255)  NOT NULL,
    kontak_supplier  VARCHAR(20)   NOT NULL,
    CONSTRAINT pk_supplier PRIMARY KEY (id_supplier)
);

CREATE TABLE administrator (
    id_admin     INT           GENERATED ALWAYS AS IDENTITY,
    nama_admin   VARCHAR(100)  NOT NULL,
    email_admin  VARCHAR(100)  NOT NULL,
    kata_sandi   VARCHAR(255)  NOT NULL DEFAULT '',
    passcode_hash VARCHAR(255) NOT NULL DEFAULT '',
    CONSTRAINT pk_administrator  PRIMARY KEY (id_admin),
    CONSTRAINT uq_admin_email    UNIQUE (email_admin),
    CONSTRAINT chk_admin_email   CHECK (email_admin LIKE '%_@_%._%')
);

CREATE TABLE konsumen (
    id_konsumen       INT           GENERATED ALWAYS AS IDENTITY,
    nama_konsumen     VARCHAR(100)  NOT NULL,
    email_konsumen    VARCHAR(100)  NOT NULL,
    telepon_konsumen  VARCHAR(20)   NOT NULL,
    CONSTRAINT pk_konsumen          PRIMARY KEY (id_konsumen),
    CONSTRAINT uq_konsumen_email    UNIQUE (email_konsumen),
    CONSTRAINT uq_konsumen_telepon  UNIQUE (telepon_konsumen),
    CONSTRAINT chk_konsumen_email   CHECK (email_konsumen LIKE '%_@_%._%')
);


-- ---------------------------------------------------------------------
-- 2. TABEL YANG BERGANTUNG PADA TABEL INDUK
-- ---------------------------------------------------------------------

CREATE TABLE produk (
    kode_sku      VARCHAR(20)    NOT NULL,
    nama_produk   VARCHAR(100)   NOT NULL,
    harga_produk  NUMERIC(12,2)  NOT NULL,
    jumlah_stok   INT            NOT NULL DEFAULT 0,
    id_supplier   INT            NOT NULL,
    id_admin      INT            NOT NULL,
    CONSTRAINT pk_produk          PRIMARY KEY (kode_sku),
    CONSTRAINT chk_produk_harga   CHECK (harga_produk >= 0),
    CONSTRAINT chk_produk_stok    CHECK (jumlah_stok >= 0),
    CONSTRAINT fk_produk_supplier FOREIGN KEY (id_supplier)
        REFERENCES supplier (id_supplier) ON DELETE RESTRICT,
    CONSTRAINT fk_produk_admin    FOREIGN KEY (id_admin)
        REFERENCES administrator (id_admin) ON DELETE RESTRICT
);

CREATE TABLE transaksi (
    id_transaksi       INT            GENERATED ALWAYS AS IDENTITY,
    tanggal_transaksi  TIMESTAMP      NOT NULL DEFAULT now(),
    total_harga        NUMERIC(14,2)  NOT NULL DEFAULT 0,
    status_transaksi   VARCHAR(20)    NOT NULL DEFAULT 'pending',
    id_konsumen        INT            NOT NULL,
    CONSTRAINT pk_transaksi          PRIMARY KEY (id_transaksi),
    CONSTRAINT chk_transaksi_total   CHECK (total_harga >= 0),
    CONSTRAINT chk_transaksi_status  CHECK (status_transaksi IN ('pending', 'lunas', 'batal')),
    CONSTRAINT fk_transaksi_konsumen FOREIGN KEY (id_konsumen)
        REFERENCES konsumen (id_konsumen) ON DELETE RESTRICT
);


-- ---------------------------------------------------------------------
-- 3. TABEL ANAK DARI TRANSAKSI / PRODUK / KONSUMEN
-- ---------------------------------------------------------------------

CREATE TABLE rincian_transaksi (
    id_rincian    INT            GENERATED ALWAYS AS IDENTITY,
    id_transaksi  INT            NOT NULL,
    kode_sku      VARCHAR(20)    NOT NULL,
    jumlah_beli   INT            NOT NULL,
    harga_satuan  NUMERIC(12,2)  NOT NULL,
    subtotal      NUMERIC(14,2)  GENERATED ALWAYS AS (jumlah_beli * harga_satuan) STORED,
    CONSTRAINT pk_rincian            PRIMARY KEY (id_rincian),
    CONSTRAINT uq_rincian_trx_sku    UNIQUE (id_transaksi, kode_sku),
    CONSTRAINT chk_rincian_jumlah    CHECK (jumlah_beli > 0),
    CONSTRAINT chk_rincian_harga     CHECK (harga_satuan >= 0),
    CONSTRAINT fk_rincian_transaksi  FOREIGN KEY (id_transaksi)
        REFERENCES transaksi (id_transaksi) ON DELETE CASCADE,
    CONSTRAINT fk_rincian_produk     FOREIGN KEY (kode_sku)
        REFERENCES produk (kode_sku) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE pembayaran (
    id_pembayaran       INT            GENERATED ALWAYS AS IDENTITY,
    id_transaksi        INT            NOT NULL,
    no_pembayaran       VARCHAR(30)    NOT NULL,
    jenis_pembayaran    VARCHAR(20)    NOT NULL,
    jumlah_pembayaran   NUMERIC(14,2)  NOT NULL,
    tanggal_pembayaran  TIMESTAMP      NOT NULL DEFAULT now(),
    CONSTRAINT pk_pembayaran            PRIMARY KEY (id_pembayaran),
    CONSTRAINT uq_pembayaran_transaksi  UNIQUE (id_transaksi),
    CONSTRAINT uq_pembayaran_no         UNIQUE (no_pembayaran),
    CONSTRAINT chk_pembayaran_jenis     CHECK (jenis_pembayaran IN ('tunai', 'transfer', 'e-wallet', 'kartu')),
    CONSTRAINT chk_pembayaran_jumlah    CHECK (jumlah_pembayaran >= 0),
    CONSTRAINT fk_pembayaran_transaksi  FOREIGN KEY (id_transaksi)
        REFERENCES transaksi (id_transaksi) ON DELETE CASCADE
);

CREATE TABLE keluhan_pelanggan (
    id_form            INT          GENERATED ALWAYS AS IDENTITY,
    jenis_kendala      VARCHAR(50)  NOT NULL,
    deskripsi_keluhan  TEXT,
    tanggal_keluhan    TIMESTAMP    NOT NULL DEFAULT now(),
    status_keluhan     VARCHAR(20)  NOT NULL DEFAULT 'baru',
    id_konsumen        INT          NOT NULL,
    id_admin           INT,
    CONSTRAINT pk_keluhan           PRIMARY KEY (id_form),
    CONSTRAINT chk_keluhan_status   CHECK (status_keluhan IN ('baru', 'diproses', 'selesai')),
    CONSTRAINT fk_keluhan_konsumen  FOREIGN KEY (id_konsumen)
        REFERENCES konsumen (id_konsumen) ON DELETE RESTRICT,
    CONSTRAINT fk_keluhan_admin     FOREIGN KEY (id_admin)
        REFERENCES administrator (id_admin) ON DELETE SET NULL
);


-- ---------------------------------------------------------------------
-- 4. TRIGGER: total_harga transaksi dihitung otomatis
-- ---------------------------------------------------------------------

CREATE OR REPLACE FUNCTION hitung_total_transaksi() RETURNS TRIGGER AS $$
BEGIN
    UPDATE transaksi
    SET total_harga = COALESCE(
        (SELECT SUM(subtotal)
         FROM rincian_transaksi
         WHERE id_transaksi = COALESCE(NEW.id_transaksi, OLD.id_transaksi)),
        0)
    WHERE id_transaksi = COALESCE(NEW.id_transaksi, OLD.id_transaksi);
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_total_transaksi
AFTER INSERT OR UPDATE OR DELETE ON rincian_transaksi
FOR EACH ROW EXECUTE FUNCTION hitung_total_transaksi();


-- ---------------------------------------------------------------------
-- 5. INDEX bantu pencarian
-- ---------------------------------------------------------------------

CREATE INDEX idx_produk_nama     ON produk (nama_produk);
CREATE INDEX idx_transaksi_waktu ON transaksi (tanggal_transaksi DESC);
CREATE INDEX idx_transaksi_status ON transaksi (status_transaksi);
