# Bar Management Dashboard - React Frontend Development Prompt

## Project Overview
Build a single-page React application (one .jsx file) to serve as the frontend for a bar inventory and sales management system. The application must connect to an existing Python Flask backend, fetch live data via API calls, and provide a professional, premium UI with a dark theme and glass-morphism design language.

---

## Technical Stack & Requirements

### Framework & Styling
- **Framework**: React with functional components and Hooks (useState, useEffect)
- **Styling**: Tailwind CSS only (no external CSS files or styled-components)
- **Icons**: lucide-react library
- **API Communication**: Fetch API with useEffect hooks (no mock data)
- **Single File**: Entire application in one .jsx file

### Color Palette & Theme
```
Background: #0F1419 (Deep Charcoal)
Surfaces: #1A1F26 (Lighter Charcoal)
Primary/Accent: #D4AF37 (Luxurious Gold)
Success: #10B981 (Green)
Alert/Warning: #EF4444 (Red)
Text: #F9FAFB (High-contrast White)
Secondary Text: #D1D5DB (Light Gray)
```

### Design Language
- **Theme**: Premium, luxurious bar atmosphere
- **Glass-Morphism**: All cards, modals, and surfaces must feature:
  - Semi-transparent background (`bg-white/10`)
  - Backdrop blur (`backdrop-blur-lg`)
  - Subtle border (`border border-white/20`)
- **Animations**: Smooth transitions (`transition-all duration-300`), subtle hover effects (`hover:scale-[1.02]`)
- **Layout**: Ultra-clean with generous white space and padding

---

## Application Structure

### State Management
Use `const [activeView, setActiveView] = useState('dashboard')` to manage which view is displayed.

### Main Layout Components
1. **Fixed Sidebar** (left side)
   - Bar name: "The Gilded Glass"
   - Navigation links: Dashboard, Inventory Summary, Sales Entry, Purchases, Adjustments, Reports
   - Active link highlighted in gold (#D4AF37)
   - Logout button at bottom

2. **Main Content Area** (right side)
   - Renders the active view based on `activeView` state
   - Header with view title
   - Dynamic content based on selected view

---

## API Endpoints & Views

### 1. Dashboard View (Default)
**Endpoint**: `GET /dashboard`

**Components**:
- **Header**: "Dashboard Overview"
- **Metric Cards** (use glass-morphism, arrange in 2x3 grid):
  - Today's Revenue (currency symbol ₹, green text if positive)
  - Previous Day Revenue
  - Monthly Revenue
  - Monthly Tax (VAT)
  - Low Stock Alerts (red badge with count)
  - Expiry Alerts (red badge with count)
- **Revenue Trend Chart**: 
  - Bar chart using recharts library
  - X-axis: Months (last 12 months)
  - Y-axis: Revenue amounts
  - Use gold accent color for bars

**Data Mapping**:
```javascript
{
  today_revenue: number,
  previous_day_revenue: number,
  monthly_revenue: number,
  monthly_tax: number,
  low_stock_alerts: [string], // array of alert descriptions
  expiry_alerts: [string], // array of alert descriptions
  revenue_trend: [{month: string, revenue: number}]
}
```

---

### 2. Inventory Summary View
**Endpoint**: `GET /inventory/summary`

**Components**:
- **Header**: "Inventory Summary"
- **Summary Stats** (above table):
  - Total Items in Stock
  - Total Inventory Value
  - Low Stock Count
- **Table** (glass-morphism card):
  - Columns: Brand, SKU Size, Current Stock, Total Purchased, Total Adjusted, Total Sold, Unit Price, Value
  - **Status Column** (calculated frontend):
    - "Low Stock" badge (red) if current_stock < 10
    - "In Stock" badge (green) otherwise
  - Pagination controls (if available in API response)
  - Sortable columns (click header to sort)

**Data Mapping**:
```javascript
{
  inventory_data: [
    {
      brand_name: string,
      sku_size: string,
      current_stock: number,
      total_purchased: number,
      total_adjusted: number,
      total_sold: number,
      unit_price: number,
      value: number
    }
  ],
  total_value: number,
  total_items: number,
  low_stock_count: number,
  skus_page: {page: number, pages: number} // pagination info
}
```

---

### 3. Sales Entry View
**Endpoint**: `POST /data_entry` (submit) + `GET /dashboard` (initial data load for brands)

**Components**:
- **Header**: "Daily Sales Entry"
- **Date Picker**: Single date for all entries in the form
- **Dynamic Form Rows**:
  - Column 1: Brand dropdown (populated from /settings/brands or initial dashboard data)
  - Column 2: SKU dropdown (populated dynamically based on selected brand, fetch from `/get_skus/<brand_id>`)
  - Column 3: Quantity input (numeric, positive integers)
  - Column 4: Remove button (red X icon)
  - Add Row button below the table
- **Action Buttons**:
  - "Save Draft" button (styled in secondary color)
  - "Finalize Day" button (styled in gold/primary color)
- **Form Validation**:
  - Ensure date is not empty
  - Ensure at least one row is complete
  - Ensure quantities are positive integers
  - Show error messages in toast notifications

**Request Format**:
```javascript
POST /data_entry
{
  sale_date: "YYYY-MM-DD",
  brand_id: [id1, id2, ...],
  sku_id: [id1, id2, ...],
  quantity: [qty1, qty2, ...],
  finalize: 0 or 1
}
```

---

### 4. Purchases View
**Endpoint**: `GET /inventory/purchases` + `POST /inventory/purchases`

**Components**:
- **Header**: "Log New Purchases"
- **Add Purchase Form** (glass-morphism card):
  - Date picker
  - SKU dropdown (dynamically populated from `/get_skus/<brand_id>`)
  - Quantity input (positive integer)
  - Purchase Price input (decimal)
  - Expiry Date picker (optional, must be future date)
  - Submit button
  - Form validation and error handling
- **Recent Purchases Table** (glass-morphism card below form):
  - Columns: Date, Brand, SKU, Quantity, Purchase Price, Total Cost
  - Pagination
  - Filter options (date range, brand)

**Data Mapping**:
```javascript
{
  purchases: [
    {
      date: "YYYY-MM-DD",
      brand: string,
      sku: string,
      quantity: number,
      purchase_price: number
    }
  ],
  purchases_page: {page: number, pages: number}
}
```

---

### 5. Adjustments View
**Endpoint**: `GET /inventory/adjustments` + `POST /inventory/adjustments`

**Components**:
- **Header**: "Log Inventory Adjustments"
- **Add Adjustment Form** (glass-morphism card):
  - Date picker
  - SKU dropdown (dynamically populated)
  - Quantity Adjusted input (positive integer, represents absolute value; UI clarifies it will be deducted)
  - Reason dropdown (Wastage, Breakage, Damage, Other)
  - Notes textarea (optional)
  - Submit button
  - Form validation and error handling
- **Recent Adjustments Table** (glass-morphism card below form):
  - Columns: Date, Brand, SKU, Quantity Adjusted, Reason, Notes
  - Pagination
  - Filter options (date range, brand, reason)

**Data Mapping**:
```javascript
{
  adjustments: [
    {
      date: "YYYY-MM-DD",
      brand: string,
      sku: string,
      quantity_adjusted: number,
      reason: string,
      notes: string
    }
  ],
  adjustments_page: {page: number, pages: number}
}
```

---

### 6. Reports View (Optional/Bonus)
**Endpoint**: `GET /reports`

**Components**:
- **Header**: "Sales Reports"
- **Revenue Trend Chart**: 12-month bar chart
- **Top Brands Chart**: Pie or bar chart showing top-selling brands by revenue
- **Monthly Summary**: Cards showing current month KPIs

---

## Helper Endpoints (Used Dynamically)

### Get SKUs by Brand
**Endpoint**: `GET /get_skus/<brand_id>`
**Response**: `[{id: number, size: string}]`
**Usage**: Populate SKU dropdowns after brand selection

### Get Inventory for SKU
**Endpoint**: `GET /get_inventory/<sku_id>`
**Response**: `{inventory: number}`
**Usage**: Display available inventory (optional, for user information)

---

## UI/UX Specifications

### Metric Cards
- Grid layout: 2 columns on desktop, 1 on mobile
- Height: `h-32` or similar
- Padding: `p-6`
- Flexbox centered content
- Icon on left, value and label on right
- Hover effect: `hover:scale-[1.02] transition-all duration-300`

### Tables
- Full width within glass-morphism container
- Header row: darker background with text in gold for active/important columns
- Alternating row colors (subtle) for readability
- Striped effect using `odd:bg-white/5` and `even:bg-white/10`
- Hover row effect: slight background color change

### Buttons
- Primary (Gold): `bg-[#D4AF37] text-black font-semibold`
- Secondary: `bg-white/10 text-white border border-white/20`
- Danger (Red): `bg-[#EF4444] text-white`
- Success (Green): `bg-[#10B981] text-white`
- All buttons: `rounded-lg px-4 py-2 transition-all duration-300 hover:scale-[1.02]`

### Forms
- Input fields: `bg-white/5 border border-white/20 rounded-lg px-4 py-2 text-white placeholder-gray-400`
- Labels: `text-sm font-semibold text-gray-300`
- Dropdowns: Same styling as inputs
- Date pickers: Use HTML5 date input with custom styling
- Error messages: Red text below invalid fields

### Badges
- Low Stock: `bg-[#EF4444] text-white px-3 py-1 rounded-full text-xs font-semibold`
- In Stock: `bg-[#10B981] text-white px-3 py-1 rounded-full text-xs font-semibold`

---

## Error Handling & User Feedback

### Toast Notifications
- Success: Green background with checkmark icon
- Error: Red background with X icon
- Warning: Yellow/orange background
- Info: Blue background
- Auto-dismiss after 3-4 seconds
- Position: Top-right corner

### Loading States
- Skeleton loaders for tables and metric cards during data fetch
- Disable buttons during API calls
- Show loading spinner overlays for critical operations

### Error States
- Display error message if API call fails
- Provide "Retry" button
- Log errors to console (development mode)

---

## Session & Authentication

- Check for authentication on app mount
- If not authenticated, redirect to login view
- Logout button in sidebar that clears session and redirects to login
- Session check should happen before making API calls

---

## Performance & Best Practices

- Use `useCallback` for event handlers passed to child components
- Implement lazy loading for tables (pagination)
- Debounce search/filter inputs
- Memoize expensive computations
- Use React DevTools to check for unnecessary re-renders
- Minimize API calls (batch requests where possible)
- Cache API responses where appropriate (e.g., brands list)

---

## Responsive Design

- Desktop-first approach with Tailwind breakpoints
- Mobile: Stack layout vertically, single-column tables
- Tablet: Adjust grid columns and padding
- Hide non-essential UI elements on small screens
- Sidebar: Collapsible on mobile
- Tables: Horizontal scroll on small screens if necessary

---

## Testing Checklist

1. All API endpoints respond correctly and data displays accurately
2. Form submissions POST data in correct format
3. Validation works (required fields, data types, date ranges)
4. Navigation between views works smoothly
5. Glass-morphism styling renders correctly across browsers
6. Responsive design works on mobile, tablet, desktop
7. Error handling displays appropriate messages
8. Loading states prevent user confusion
9. Session/authentication prevents unauthorized access
10. All buttons and links are functional

---

## Deployment Notes

- Ensure Flask backend is running and accessible
- Update API base URL if backend is on different domain
- CORS must be enabled on Flask backend for cross-origin requests
- Test in production environment before release

---

## File Structure Output

Single file: `BarManagementDashboard.jsx`

Export: `export default BarManagementDashboard;`

---

## Success Criteria

- ✅ Single .jsx file with no external imports except React, Tailwind, lucide-react, and recharts
- ✅ All styling via Tailwind classes (no inline styles or CSS files)
- ✅ Live data fetched from Flask backend (no mock data)
- ✅ Professional, premium dark theme with glass-morphism
- ✅ All specified views fully functional
- ✅ Responsive design working on all screen sizes
- ✅ Error handling and user feedback in place
- ✅ Code is clean, well-commented, and maintainable