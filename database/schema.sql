-- PostgreSQL-compatible schema for AgriConnect AI
-- Mirrors Django ORM models in core/models.py

CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(150) UNIQUE NOT NULL,
    password VARCHAR(128) NOT NULL,
    role VARCHAR(16) NOT NULL CHECK (role IN ('farmer', 'buyer', 'admin')),
    full_name VARCHAR(120) DEFAULT '',
    mobile VARCHAR(15) UNIQUE,
    aadhaar_hash VARCHAR(64) DEFAULT '',
    aadhaar_last4 VARCHAR(4) DEFAULT '',
    aadhaar_verified BOOLEAN DEFAULT FALSE,
    preferred_language VARCHAR(10) DEFAULT 'en',
    location VARCHAR(120) DEFAULT '',
    business_name VARCHAR(150) DEFAULT '',
    is_suspended BOOLEAN DEFAULT FALSE,
    is_demo BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE crop_categories (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(80) UNIQUE NOT NULL,
    slug VARCHAR(90) UNIQUE NOT NULL,
    display_order SMALLINT DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE crop_subcategories (
    id BIGSERIAL PRIMARY KEY,
    category_id BIGINT NOT NULL REFERENCES crop_categories(id) ON DELETE CASCADE,
    name VARCHAR(100) UNIQUE NOT NULL,
    kannada_name VARCHAR(100) DEFAULT '',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE crop_listings (
    id BIGSERIAL PRIMARY KEY,
    farmer_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    crop_name VARCHAR(100) NOT NULL,
    category VARCHAR(60) DEFAULT 'VEGETABLES',
    subcategory_id BIGINT REFERENCES crop_subcategories(id) ON DELETE SET NULL,
    quantity NUMERIC(10, 2) NOT NULL,
    unit VARCHAR(20) DEFAULT 'Quintal',
    quality_grade VARCHAR(2) DEFAULT 'A',
    min_price NUMERIC(12, 2) NOT NULL,
    current_highest_bid NUMERIC(12, 2) DEFAULT 0.00,
    location VARCHAR(120) NOT NULL,
    harvest_date DATE,
    description TEXT DEFAULT '',
    photo VARCHAR(255),
    status VARCHAR(20) DEFAULT 'open',
    is_demo BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE bids (
    id BIGSERIAL PRIMARY KEY,
    listing_id BIGINT NOT NULL REFERENCES crop_listings(id) ON DELETE CASCADE,
    buyer_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount NUMERIC(12, 2) NOT NULL,
    quantity_requested NUMERIC(10, 2),
    delivery_terms VARCHAR(160) DEFAULT '',
    status VARCHAR(16) DEFAULT 'active',
    note VARCHAR(200) DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE UNIQUE INDEX unique_open_bid_per_buyer_listing
    ON bids (listing_id, buyer_id)
    WHERE status IN ('active', 'outbid');

CREATE TABLE transactions (
    id BIGSERIAL PRIMARY KEY,
    listing_id BIGINT UNIQUE NOT NULL REFERENCES crop_listings(id) ON DELETE CASCADE,
    bid_id BIGINT UNIQUE NOT NULL REFERENCES bids(id) ON DELETE CASCADE,
    farmer_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    buyer_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount NUMERIC(12, 2) NOT NULL,
    payment_method VARCHAR(20) DEFAULT 'upi',
    utr_number VARCHAR(32) UNIQUE,
    payment_screenshot VARCHAR(255),
    verification_status VARCHAR(24) DEFAULT 'awaiting_proof',
    admin_notes TEXT DEFAULT '',
    verified_by_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    receipt_number VARCHAR(40) UNIQUE NOT NULL,
    proof_submitted_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE wallets (
    id BIGSERIAL PRIMARY KEY,
    buyer_id BIGINT UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    balance NUMERIC(12, 2) DEFAULT 0.00,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE wallet_transactions (
    id BIGSERIAL PRIMARY KEY,
    wallet_id BIGINT NOT NULL REFERENCES wallets(id) ON DELETE CASCADE,
    tx_type VARCHAR(16) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    reference_code VARCHAR(48) UNIQUE NOT NULL,
    description VARCHAR(255) NOT NULL,
    status VARCHAR(20) DEFAULT 'completed',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE reward_point_ledger (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    points_delta INTEGER NOT NULL,
    reason VARCHAR(160) NOT NULL,
    reference_code VARCHAR(64) DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE equipment_items (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(24) DEFAULT 'seeds',
    description TEXT DEFAULT '',
    price NUMERIC(10, 2) NOT NULL,
    sponsor_name VARCHAR(100) DEFAULT 'AgriCare Sponsor',
    sponsor_discount_pct SMALLINT DEFAULT 10,
    member_discount_pct SMALLINT DEFAULT 0,
    exclusive_tag VARCHAR(60) DEFAULT 'Verified Farmer Exclusive',
    max_points_redeemable INTEGER DEFAULT 100,
    stock INTEGER DEFAULT 50,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE market_price_records (
    id BIGSERIAL PRIMARY KEY,
    crop_name VARCHAR(80) NOT NULL,
    variety VARCHAR(80) DEFAULT 'FAQ',
    mandi_name VARCHAR(100) NOT NULL,
    district VARCHAR(80) DEFAULT '',
    state VARCHAR(60) DEFAULT 'Karnataka',
    min_price NUMERIC(10, 2) NOT NULL,
    max_price NUMERIC(10, 2) NOT NULL,
    modal_price NUMERIC(10, 2) NOT NULL,
    arrival_tonnes NUMERIC(8, 2) DEFAULT 25.00,
    unit VARCHAR(24) DEFAULT 'INR/Quintal',
    price_date DATE NOT NULL,
    source VARCHAR(60) DEFAULT 'Agmarknet (Demo Sample)',
    is_demo BOOLEAN DEFAULT TRUE,
    fetched_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (crop_name, variety, mandi_name, price_date, source)
);

CREATE TABLE search_query_stats (
    id BIGSERIAL PRIMARY KEY,
    keyword VARCHAR(80) UNIQUE NOT NULL,
    matched_crop VARCHAR(100) DEFAULT '',
    search_count INTEGER DEFAULT 1,
    last_searched_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE admin_audit_logs (
    id BIGSERIAL PRIMARY KEY,
    admin_user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(48) NOT NULL,
    target_type VARCHAR(40) NOT NULL,
    target_id INTEGER,
    summary VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE farmer_withdrawals (
    id BIGSERIAL PRIMARY KEY,
    farmer_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount NUMERIC(12, 2) NOT NULL,
    payout_method VARCHAR(20) DEFAULT 'upi',
    destination_label VARCHAR(120) NOT NULL,
    ifsc_code VARCHAR(16) DEFAULT '',
    account_holder VARCHAR(120) DEFAULT '',
    reference_code VARCHAR(48) UNIQUE NOT NULL,
    status VARCHAR(20) DEFAULT 'completed',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE notifications (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(120) NOT NULL,
    message VARCHAR(320) NOT NULL,
    category VARCHAR(16) DEFAULT 'bid',
    link_tab VARCHAR(40) DEFAULT '',
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
