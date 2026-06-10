-- =============================================================================
-- Supabase SQL Schema
-- Run this in: Supabase Dashboard -> SQL Editor -> New query -> Run
-- =============================================================================

-- -----------------------------------------------------------------------------
-- TABLE: products
-- Stores men's clothing catalog (images live in Flask static/uploads folder)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('Shirt', 'Pant', 'Kurta')),
    sub_category TEXT NOT NULL,
    image_path TEXT NOT NULL,
    price NUMERIC(10, 2),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- -----------------------------------------------------------------------------
-- TABLE: bookings
-- Home measurement slot bookings (address, phone, date, time)
-- UNIQUE on (slot_date, slot_time) prevents double-booking the same slot
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    user_email TEXT,
    address TEXT NOT NULL,
    phone TEXT NOT NULL,
    slot_date DATE NOT NULL,
    slot_time TEXT NOT NULL,
    status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'confirmed', 'completed', 'cancelled')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (slot_date, slot_time)
);

-- Helpful indexes for faster filtering
CREATE INDEX IF NOT EXISTS idx_products_category ON products (category);
CREATE INDEX IF NOT EXISTS idx_products_sub_category ON products (sub_category);
CREATE INDEX IF NOT EXISTS idx_bookings_user_id ON bookings (user_id);
CREATE INDEX IF NOT EXISTS idx_bookings_slot_date ON bookings (slot_date);

-- -----------------------------------------------------------------------------
-- Row Level Security (RLS)
-- Beginner-friendly policies: open read for products; controlled bookings
-- -----------------------------------------------------------------------------
ALTER TABLE products ENABLE ROW LEVEL SECURITY;
ALTER TABLE bookings ENABLE ROW LEVEL SECURITY;

-- Anyone can view the men's catalog
CREATE POLICY "Public can read products"
    ON products FOR SELECT
    USING (true);

-- Admin uploads use anon key from Flask server (open insert for MVP)
-- Tighten this in production with a service role or admin role
CREATE POLICY "Allow product inserts"
    ON products FOR INSERT
    WITH CHECK (true);

-- Anyone can read bookings (admin page); users insert their own bookings
CREATE POLICY "Public can read bookings"
    ON bookings FOR SELECT
    USING (true);

CREATE POLICY "Authenticated users can insert bookings"
    ON bookings FOR INSERT
    WITH CHECK (auth.uid() = user_id);
