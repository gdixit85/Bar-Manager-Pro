-- Database Performance Optimization Indexes
-- Execute these indexes on your SQLite database for optimal performance

-- Sales Table Indexes (Most Critical)
CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(date);
CREATE INDEX IF NOT EXISTS idx_sales_sku_id ON sales(sku_id);
CREATE INDEX IF NOT EXISTS idx_sales_date_sku ON sales(date, sku_id);
CREATE INDEX IF NOT EXISTS idx_sales_date_revenue ON sales(date, revenue);

-- Stock Table Indexes
CREATE INDEX IF NOT EXISTS idx_stock_quantity ON stock(quantity_in_stock);
CREATE INDEX IF NOT EXISTS idx_stock_sku_id ON stock(sku_id);
CREATE INDEX IF NOT EXISTS idx_stock_expiry ON stock(expiry_date) WHERE expiry_date IS NOT NULL;

-- SKU Table Indexes
CREATE INDEX IF NOT EXISTS idx_sku_brand_id ON skus(brand_id);
CREATE INDEX IF NOT EXISTS idx_sku_brand_size ON skus(brand_id, size);

-- Price Table Indexes
CREATE INDEX IF NOT EXISTS idx_price_sku_date ON prices(sku_id, effective_date DESC);
CREATE INDEX IF NOT EXISTS idx_price_sku_id ON prices(sku_id);

-- Purchase Table Indexes
CREATE INDEX IF NOT EXISTS idx_purchases_date ON purchases(date);
CREATE INDEX IF NOT EXISTS idx_purchases_sku_id ON purchases(sku_id);
CREATE INDEX IF NOT EXISTS idx_purchases_date_sku ON purchases(date, sku_id);

-- Adjustment Table Indexes
CREATE INDEX IF NOT EXISTS idx_adjustments_date ON adjustments(date);
CREATE INDEX IF NOT EXISTS idx_adjustments_sku_id ON adjustments(sku_id);
CREATE INDEX IF NOT EXISTS idx_adjustments_date_sku ON adjustments(date, sku_id);

-- Draft Sales Table Indexes
CREATE INDEX IF NOT EXISTS idx_draft_sales_date ON draft_sales(date);
CREATE INDEX IF NOT EXISTS idx_draft_sales_sku_id ON draft_sales(sku_id);

-- Brand Table Indexes
CREATE INDEX IF NOT EXISTS idx_brands_name ON brands(name);

-- Settings Table Indexes (Less critical but good to have)
CREATE INDEX IF NOT EXISTS idx_settings_updated ON settings(updated_at);

-- Composite indexes for complex queries
CREATE INDEX IF NOT EXISTS idx_sales_brand_date ON sales(date) WHERE EXISTS (
    SELECT 1 FROM skus WHERE skus.id = sales.sku_id
);

-- Index for low stock queries
CREATE INDEX IF NOT EXISTS idx_stock_low_stock ON stock(quantity_in_stock, sku_id)
WHERE quantity_in_stock > 0 AND quantity_in_stock < 20;