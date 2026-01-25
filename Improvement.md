# BAR V3 – Improvement Plan

## Current Implementation Status

- [ ] API Contracts (Type & Contract Clarity)
- [ ] Centralized VAT & Low Stock Threshold
- [ ] Cache Invalidation for Brands/SKUs
- [ ] React Dashboard Navigation Clarity
- [ ] Inventory Summary Usability Improvements
- [ ] Consistent Styling & Legacy Templates
- [ ] Stock Adjustments & Consistency (Conceptual Guardrail)

This document is the **authoritative, implementation-ready runbook** for BAR V3 improvements.
Follow the tasks **in order** unless there is a strong reason not to. Each section includes:

- **Objective** – why it matters.
- **Where** – concrete files/endpoints to touch.
- **Tasks** – ordered, actionable steps.
- **Notes** – dependencies or cautions.

---

## 0. Recommended Execution Order (High-Level)

1. API contracts (stabilize interface)
2. Centralized VAT & low stock thresholds
3. Cache invalidation for brands/SKUs
4. React dashboard navigation clarity
5. Inventory Summary usability improvements
6. Consistent styling & legacy templates alignment
7. Ongoing: stock adjustments & consistency (conceptual guardrail)

Use this list as your master sequence when planning work.

---

## 1. API Contracts (Type & Contract Clarity)

**Objective**  
Make backend–frontend communication explicit and stable to prevent integration bugs (e.g. low-stock mismatch).

**Where**

- Backend: [`app.py`](app.py:1), [`models.py`](models.py:1)
- Potential docs: `docs/api-contracts.md` (to be created) or this file
- Frontend: 
  - [`src/apiService.js`](src/apiService.js:1)
  - [`src/components/InventorySummaryView.jsx`](src/components/InventorySummaryView.jsx:1)
  - [`src/components/PurchasesView.jsx`](src/components/PurchasesView.jsx:1)
  - [`src/components/AdjustmentsView.jsx`](src/components/AdjustmentsView.jsx:1)
  - [`src/components/ReportsView.jsx`](src/components/ReportsView.jsx:1)
  - Any component consuming inventory/settings/brands endpoints

**Tasks (do in this order)**

1. **Document contracts**
   - Create `docs/api-contracts.md` (or extend this file) defining for each key endpoint:
     - Request: method, path, query/body params.
     - Response: JSON shape, data types.
     - Required vs optional fields.
   - Include at minimum:
     - `/settings` (GET, POST)
     - `/inventory/summary`
     - `/inventory/reports`
     - `/brands` and related CRUD
     - `/inventory/purchases`
     - `/inventory/adjustments`
     - `/reports/<report_type>`

2. **Normalize backend responses**
   - Update handlers in [`app.py`](app.py:1) to match the documented contracts exactly:
     - Stable naming: e.g. `low_stock_threshold`, `low_stock_count`, `pagination`, `current_stock`.
     - Use numeric types for numeric values; avoid encoding numbers as strings.
     - Ensure all fields marked “required” are always present.

3. **Align frontend consumers**
   - Update all API calls in [`src/apiService.js`](src/apiService.js:1) and views to rely on the documented fields.
   - Remove “magic” fallbacks like `data.something || '10'` where backend guarantees a value.
   - Keep explicit handling for true error/exception cases only.

**Notes**

- **Everything else in this plan assumes these contracts are stable.**  
  Do not start UI tuning based on fields that might change later.

---

## 2. Centralized Defaults for VAT & Low Stock Threshold

**Objective**  
Eliminate scattered magic values (`10` for low stock, `10%` VAT). Use one source of truth.

**Where**

- Backend:
  - [`app.py`](app.py:1)
  - [`models.py`](models.py:1) (`Setting` model)
- Frontend:
  - Settings-related UI
  - Inventory-related views

**Tasks (after Section 1)**

1. **Define canonical defaults**
   - In a dedicated module (recommended: `app_defaults.py`) or top of [`app.py`](app.py:1), define:
     ```python
     DEFAULT_VAT_PERCENT = 10
     DEFAULT_LOW_STOCK_THRESHOLD = 10
     ```

2. **Enforce defaults via `Setting`**
   - On startup / first run:
     - Ensure a `Setting` row exists; if not, create one with the default values.
   - In all routes:
     - Read VAT and low stock from `Setting` (or shared helper), not hardcoded literals.
     - Do **not** silently recreate hardcoded defaults inside individual routes.

3. **Align frontend**
   - Settings UI:
     - Fetch values from `/settings`.
     - Only fall back to defaults when the `/settings` endpoint itself fails completely.
   - Inventory UIs:
     - Use values returned from `/settings` or inventory endpoints (as per the contracts from Section 1).
     - Remove usages that assume `10` directly.

**Notes**

- This step depends on **Section 1**: the `/settings` contract must be clear and stable.

---

## 3. Cache Invalidation for Brands/SKUs

**Objective**  
Ensure brand/SKU dropdowns and related views are always up-to-date after changes.

**Where**

- Backend: [`app.py`](app.py:1)
  - `/brands` GET (currently cached with `@cache.cached(timeout=300)`)
  - Brand/SKU mutation routes, e.g. near [`app.py`](app.py:1425):
    - `settings_brands` POST
    - `delete_brand`
    - `delete_sku`
    - `edit_brand`
    - `edit_sku`

**Tasks (after Sections 1–2)**

1. **Identify cache usage**
   - Locate `/brands` handler and confirm caching behavior.

2. **Add invalidation on mutations**
   - After successful brand/SKU create/update/delete:
     - Call:
       ```python
       cache.delete_memoized(get_brands)
       ```
       where `get_brands` is the function backing `/brands`.
   - Ensure this is invoked in all relevant mutation endpoints.

3. **Adjust strategy if needed**
   - If invalidation is fragile:
     - Shorten cache duration **or**
     - Remove caching for `/brands` to favor consistency over minor performance gain.

**Notes**

- This should be done **before** heavy UI work that relies on brand/SKU lists.

---

## 4. Navigation Clarity (React Dashboard)

**Objective**  
Make the main React shell behave like a predictable “desktop-style” app.

**Where**

- Frontend:
  - [`src/BarManagementDashboard.jsx`](src/BarManagementDashboard.jsx:1)
  - Any related layout/navigation components

**Tasks (after Sections 1–3)**

1. **Single source of truth**
   - Ensure `activeView` is the authoritative indicator of what content is shown.
   - Use `activeView` to render the correct child component.

2. **Parent/child active behavior**
   - Consider Inventory/Settings “active” when any of their children views is active.
   - This is purely UI logic in [`BarManagementDashboard.jsx`](src/BarManagementDashboard.jsx:1).

3. **Expand/Collapse with `openMenus`**
   - Maintain `openMenus` state keyed by IDs like `inventory_menu`, `settings_menu`.
   - Clicking a parent toggles open/closed.
   - When a child is selected, keep its parent open (do **not** collapse).

4. **Persistence**
   - Persist `activeView` and `openMenus` to `localStorage`.
   - On load, restore:
     - Last `activeView`.
     - Appropriate menu(s) expanded.

**Notes**

- This step is UI-only but benefits from stable endpoints (Section 1). It can be implemented in parallel with Section 3 if contracts are already locked.

---

## 5. Inventory Table Usability (Inventory Summary)

**Objective**  
Make the Inventory Summary view fast for scanning and focusing on problems.

**Where**

- Frontend:
  - [`src/components/InventorySummaryView.jsx`](src/components/InventorySummaryView.jsx:1)
- Backend:
  - `/inventory/summary` endpoint in [`app.py`](app.py:1)

**Tasks (after Sections 1–2; can follow Section 4)**

1. **Sorting (client-side first)**
   - Add clickable column headers: Brand, SKU, Current Inventory, Last Updated.
   - Track `sortBy` and `sortDirection` in component state.
   - Sort the **current page’s** `inventory_data` before rendering.

2. **Page size control**
   - Use existing `per_page` support in `/inventory/summary`.
   - Add selector (e.g. 20 / 50 / 100).
   - On change:
     - Call `fetchInventorySummary(1, selectedBrand, perPage)` and reset to page 1.

3. **Low-stock focus**
   - Add “Show only low stock” toggle.
   - Filter rows where `current_stock < low_stock_threshold` (from API/Settings).
   - Implement as a client-side filter; no backend change required.

4. **Visual clarity**
   - Use consistent badges/icons for low-stock.
   - Add small legend text:
     - “Low Stock Threshold: X – rows in red are below this threshold.”

**Notes**

- Relies on:
  - `/inventory/summary` contract (Section 1).
  - Centralized threshold (Section 2).

---

## 6. Consistent Styling & Legacy Templates

**Objective**  
Avoid divergent UX between React (modern) and Jinja (legacy) paths.

**Where**

- Templates:
  - [`templates/base.html`](templates/base.html:1)
  - [`templates/login.html`](templates/login.html:1)
  - [`templates/inventory_summary.html`](templates/inventory_summary.html:1)
  - [`templates/inventory_purchases.html`](templates/inventory_purchases.html:1)
  - [`templates/inventory_adjustments.html`](templates/inventory_adjustments.html:1)
  - [`templates/inventory_reports.html`](templates/inventory_reports.html:1)
  - [`templates/reports.html`](templates/reports.html:1)
  - [`templates/settings_brands.html`](templates/settings_brands.html:1)
  - [`templates/settings_vat.html`](templates/settings_vat.html:1)
  - [`templates/settings_edit_day.html`](templates/settings_edit_day.html:1)
  - [`templates/settings_import.html`](templates/settings_import.html:1)
- Static:
  - [`static/css/styles.css`](static/css/styles.css:1)
  - [`static/js/scripts.js`](static/js/scripts.js:1)

**Tasks (after Sections 1–5)**

1. **Assess usage**
   - For each template, determine:
     - **Active**: part of normal user flow.
     - **Legacy/Fallback**: kept for safety or rare flows.

2. **Active templates: theme & behavior**
   - Align with React/Tailwind:
     - Dark theme + same accent colors.
     - Consistent typography, spacing, table styles.
   - Ensure business behavior consistency:
     - Low-stock indicators read actual `low_stock_threshold` from backend context.
     - VAT display uses values from `Setting`.
     - Avoid hard-coded magic numbers.

3. **Legacy templates: mark & reduce**
   - Add comments indicating legacy status.
   - Remove from primary navigation where safe.
   - Keep only when required for backup/export/debug flows.

**Notes**

- Do this **after** contracts and thresholds are stable, so templates can rely on them.

---

## 7. Stock Adjustments & Consistency (Conceptual Guidance)

**Objective**  
Guard against inventory drift as new features are added. This is a **guiding principle**, not a fixed checklist.

**Where**

- Backend:
  - Data model in [`models.py`](models.py:1)
    - `Purchase`, `PurchaseBatch`, `Sale`, `DraftSale`, `Adjustment`, `Stock`
  - Related routes in [`app.py`](app.py:1)

**Guidance**

- Recognize two representations of inventory:
  - Sum of `PurchaseBatch.remaining_quantity`
  - `Stock.quantity_in_stock`
- When implementing new flows (returns, transfers, bulk adjustments, imports):
  - Route **all** stock changes through well-defined, shared helpers.
  - Maintain clear invariants connecting batches and stock.
  - Provide admin/internal tools or reports to detect mismatches.

**Notes**

- Do **not** refactor everything now.
- Apply this discipline as you implement tasks from Sections 1–6 to avoid future integrity issues.

---

## Quick Runbook (Daily Use for Implementers)

Use this condensed list when deciding “what next”:

1. **Lock API contracts**
   - Update [`app.py`](app.py:1) + `docs/api-contracts.md` and align [`src/apiService.js`](src/apiService.js:1).
2. **Centralize VAT & thresholds**
   - Implement `DEFAULT_VAT_PERCENT` / `DEFAULT_LOW_STOCK_THRESHOLD`, wire through `Setting`, update usages.
3. **Fix `/brands` caching behavior**
   - Add `cache.delete_memoized(get_brands)` to all relevant mutations.
4. **Improve React navigation**
   - Adjust [`BarManagementDashboard.jsx`](src/BarManagementDashboard.jsx:1) for `activeView`, `openMenus`, persistence.
5. **Upgrade Inventory Summary UX**
   - Implement sort, page size, low-stock toggle, legend in [`InventorySummaryView.jsx`](src/components/InventorySummaryView.jsx:1).
6. **Align templates**
   - Standardize active templates (theme + behavior), mark/hide legacy ones.
7. **Maintain stock consistency**
   - For any new feature that touches stock, ensure it respects the model invariants and centralized logic.

This file is now the **canonical sequence and reference** for running BAR V3 improvement tasks.