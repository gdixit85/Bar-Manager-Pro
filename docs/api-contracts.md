# API Contracts

This document defines the API contracts for the Bar Manager Pro application.

## Base URL
`http://127.0.0.1:5000`

## Endpoints

### 1. Settings

#### GET `/settings`
Retrieves the current application settings.

**Response:**
```json
{
  "vat_rate": 10.0,
  "low_stock_threshold": 10
}
```
- `vat_rate` (float): The VAT percentage (e.g., 10.0 for 10%).
- `low_stock_threshold` (int): The quantity below which an item is considered low stock.

#### POST `/settings`
Updates the application settings.

**Request Body:**
```form-data
vat_rate: 10
low_stock_threshold: 10
```
- `vat_rate` (float): The VAT percentage.
- `low_stock_threshold` (int): The low stock threshold.

**Response:**
```json
{
  "success": true,
  "message": "Settings updated successfully"
}
```

### 2. Inventory Summary

#### GET `/inventory/summary`
Retrieves a paginated list of inventory items.

**Query Parameters:**
- `page` (int, optional): Page number (default: 1).
- `per_page` (int, optional): Items per page (default: 20).
- `brand_id` (int, optional): Filter by brand ID.

**Response:**
```json
{
  "inventory_data": [
    {
      "brand_name": "Brand Name",
      "sku_size": "750ml",
      "current_stock": 50,
      "unit_price": 150.0,
      "value": 7500.0,
      "purchase_price": 100.0,
      "purchase_value": 5000.0,
      "purchase_date": "2023-10-27",
      "last_updated": "2023-10-27 10:00:00",
      "adjustments": -5
    }
  ],
  "total_value": 50000.0,
  "total_items": 500,
  "low_stock_count": 5,
  "low_stock_threshold": 10,
  "pagination": {
    "page": 1,
    "pages": 10,
    "total": 200,
    "per_page": 20,
    "has_next": true,
    "has_prev": false
  }
}
```

### 3. Inventory Reports

#### GET `/inventory/reports`
Retrieves data for the reports dashboard (low stock and expiry alerts).

**Response:**
```json
{
  "low_stock_items": [
    {
      "brand": "Brand Name",
      "sku": "750ml",
      "stock": 5,
      "price": 150.0
    }
  ],
  "expiry_alerts": [
    {
      "brand": "Brand Name",
      "sku": "750ml",
      "expiry_date": "2023-11-01",
      "days_left": 5,
      "stock": 10
    }
  ]
}
```

### 4. Brands

#### GET `/brands`
Retrieves a list of all brands.

**Response:**
```json
[
  {
    "id": 1,
    "name": "Brand Name"
  }
]
```

### 5. Inventory Purchases

#### GET `/inventory/purchases`
Retrieves a list of recent purchases.

**Response:**
```json
[
  {
    "date": "2023-10-27",
    "brand": "Brand Name",
    "sku": "750ml",
    "quantity": 100,
    "purchase_price": 100.0
  }
]
```

#### POST `/inventory/purchases`
Records a new purchase.

**Request Body:**
```form-data
date: "2023-10-27"
sku_id: 1
quantity: 100
purchase_price: 100.0
expiry_date: "2024-10-27" (optional)
selling_price: 150.0 (optional)
```

**Response:**
```json
{
  "success": true,
  "message": "Purchase of 100 units of Brand Name 750ml added successfully"
}
```

### 6. Inventory Adjustments

#### GET `/inventory/adjustments`
Retrieves a list of recent adjustments.

**Response:**
```json
[
  {
    "date": "2023-10-27",
    "brand": "Brand Name",
    "sku": "750ml",
    "quantity_adjusted": -5,
    "reason": "Breakage",
    "notes": "Fell off shelf"
  }
]
```

#### POST `/inventory/adjustments`
Records a new adjustment.

**Request Body:**
```form-data
date: "2023-10-27"
sku_id: 1
batch_id: 10
quantity_adjusted: 5 (positive integer, will be negated for deduction)
reason: "Breakage"
notes: "Optional notes"
```

**Response:**
```json
{
  "success": true,
  "message": "Adjustment of 5 units for Brand Name 750ml recorded successfully."
}
```

### 7. Reports

#### GET `/reports/<report_type>`
Retrieves specific report data.
`report_type` can be: `sales`, `inventory`, `purchases`, `adjustments`.

**Query Parameters:**
- `start_date` (YYYY-MM-DD)
- `end_date` (YYYY-MM-DD)
- `page` (int, optional) - for inventory report
- `per_page` (int, optional) - for inventory report

**Response (Sales):**
```json
[
  {
    "date": "2023-10-27",
    "brand": "Brand Name",
    "sku": "750ml",
    "quantity": 10,
    "revenue": 1500.0,
    "vat": 150.0
  }
]
```

**Response (Inventory):**
Same as `/inventory/summary` `inventory_data` item structure.

**Response (Purchases):**
```json
[
  {
    "date": "2023-10-27",
    "brand": "Brand Name",
    "sku": "750ml",
    "quantity": 100,
    "purchase_price": 100.0,
    "total_value": 10000.0
  }
]
```

**Response (Adjustments):**
Same as `/inventory/adjustments` GET response.
