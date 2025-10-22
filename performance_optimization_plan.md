# Performance Optimization Plan for Bar Management System

## Database Schema Analysis

### Current Schema Issues:
- **No indexes** on frequently queried columns (date, sku_id, brand_id)
- **Inefficient joins** in reporting queries
- **No composite indexes** for common query patterns
- **Missing pagination** on large result sets

### Expected Data Growth:
- **~1000 sales entries per year** (20-30 entries/day × 365 days)
- **~50-100 SKUs** (brands × sizes)
- **~500-1000 inventory transactions** per year

## Database Indexes Strategy

### Critical Indexes Needed:

#### Sales Table Indexes:
```sql
-- Date-based queries (dashboard, reports)
CREATE INDEX idx_sales_date ON sales(date);

-- SKU-based queries (inventory tracking)
CREATE INDEX idx_sales_sku_id ON sales(sku_id);

-- Composite index for date + sku queries
CREATE INDEX idx_sales_date_sku ON sales(date, sku_id);

-- Revenue queries (monthly totals)
CREATE INDEX idx_sales_date_revenue ON sales(date, revenue);
```

#### Stock Table Indexes:
```sql
-- Low stock alerts
CREATE INDEX idx_stock_quantity ON stock(quantity_in_stock);

-- SKU lookups
CREATE INDEX idx_stock_sku_id ON stock(sku_id);

-- Expiry date queries
CREATE INDEX idx_stock_expiry ON stock(expiry_date) WHERE expiry_date IS NOT NULL;
```

#### SKU Table Indexes:
```sql
-- Brand-based SKU queries
CREATE INDEX idx_sku_brand_id ON skus(brand_id);

-- Composite for brand + size uniqueness
CREATE INDEX idx_sku_brand_size ON skus(brand_id, size);
```

#### Price Table Indexes:
```sql
-- Current price lookups
CREATE INDEX idx_price_sku_date ON prices(sku_id, effective_date DESC);

-- SKU-based price queries
CREATE INDEX idx_price_sku_id ON prices(sku_id);
```

#### Purchase/Adjustment Table Indexes:
```sql
-- Date-based queries
CREATE INDEX idx_purchases_date ON purchases(date);
CREATE INDEX idx_adjustments_date ON adjustments(date);

-- SKU-based queries
CREATE INDEX idx_purchases_sku_id ON purchases(sku_id);
CREATE INDEX idx_adjustments_sku_id ON adjustments(sku_id);
```

## API Pagination Strategy

### Current Issues:
- `/inventory/summary` returns all SKUs at once
- `/reports` can return large datasets
- No page size limits

### Pagination Implementation:

#### Inventory Summary Pagination:
```python
@app.route("/inventory/summary")
def inventory_summary():
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))  # Configurable page size

    skus_query = SKU.query.join(Brand).order_by(Brand.name, SKU.size)
    skus_page = skus_query.paginate(page=page, per_page=per_page, error_out=False)

    # Return paginated data with metadata
    return jsonify({
        "inventory_data": [...],
        "pagination": {
            "page": skus_page.page,
            "pages": skus_page.pages,
            "total": skus_page.total,
            "per_page": per_page,
            "has_next": skus_page.has_next,
            "has_prev": skus_page.has_prev
        }
    })
```

#### Reports Pagination:
```python
@app.route("/reports")
def reports():
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))

    # Apply pagination to large result sets
    # Return paginated report data
```

## React Performance Optimizations

### Lazy Loading Strategy:
```jsx
// Lazy load heavy components
const InventorySummaryView = lazy(() => import('./InventorySummaryView'));
const ReportsView = lazy(() => import('./ReportsView'));

// Use Suspense boundaries
<Suspense fallback={<div>Loading...</div>}>
  <InventorySummaryView />
</Suspense>
```

### Memoization Strategy:
```jsx
// Memoize expensive calculations
const DashboardView = memo(({ data }) => {
  const metrics = useMemo(() => calculateMetrics(data), [data]);

  return (
    <div>
      {/* Render metrics */}
    </div>
  );
});

// Memoize data transformations
const InventoryTable = memo(({ inventoryData }) => {
  const processedData = useMemo(() =>
    inventoryData.map(item => ({
      ...item,
      displayValue: formatCurrency(item.value)
    })), [inventoryData]
  );

  return (
    <table>
      {/* Render processed data */}
    </table>
  );
});
```

### API Response Optimization:
```jsx
// Implement response caching
const useApiCache = (endpoint, ttl = 300000) => { // 5 minutes
  const [cache, setCache] = useState({});

  const fetchData = useCallback(async () => {
    const now = Date.now();
    const cached = cache[endpoint];

    if (cached && (now - cached.timestamp) < ttl) {
      return cached.data;
    }

    const response = await apiService.get(endpoint);
    setCache(prev => ({
      ...prev,
      [endpoint]: { data: response, timestamp: now }
    }));

    return response;
  }, [endpoint, cache, ttl]);

  return fetchData;
};
```

## Query Optimization Strategy

### Dashboard Queries:
```python
# Optimize revenue calculations
today_revenue = db.session.query(
    db.func.sum(Sale.revenue)
).filter(
    Sale.date == today
).scalar() or 0

# Use indexed queries for monthly data
monthly_sales = db.session.query(
    db.func.sum(Sale.revenue).label("revenue"),
    db.func.sum(Sale.vat_amount).label("vat")
).filter(
    Sale.date >= month_start,
    Sale.date <= today
).first()
```

### Inventory Queries:
```python
# Optimize stock queries with indexes
low_stock_items = db.session.query(
    SKU, Stock, Brand, Price
).join(Stock).join(Brand).join(Price).filter(
    Stock.quantity_in_stock < threshold,
    Stock.quantity_in_stock > 0
).all()
```

## Implementation Priority

### Phase 1: Database Indexes (High Impact)
1. Add all critical indexes
2. Test query performance improvements

### Phase 2: API Pagination (Medium Impact)
1. Implement pagination on inventory summary
2. Add pagination to reports
3. Update frontend to handle paginated responses

### Phase 3: React Optimizations (Low-Medium Impact)
1. Add lazy loading for heavy components
2. Implement memoization where beneficial
3. Add API response caching

### Phase 4: Advanced Optimizations (Future)
1. Database query result caching
2. CDN for static assets
3. Database connection pooling
4. Background job processing for heavy reports

## Performance Monitoring

### Key Metrics to Track:
- Dashboard load time (< 2 seconds)
- Inventory summary page load (< 3 seconds for 1000 items)
- Report generation time (< 10 seconds for large datasets)
- Database query execution times
- API response times

### Monitoring Implementation:
```python
import time

@app.before_request
def start_timer():
    g.start = time.time()

@app.after_request
def log_request(response):
    if hasattr(g, 'start'):
        duration = time.time() - g.start
        if duration > 1.0:  # Log slow requests
            app.logger.info(f"Slow request: {request.path} took {duration:.2f}s")
    return response
```

This optimization plan will ensure the system scales efficiently with the expected ~1000 annual sales entries while maintaining good performance for users.