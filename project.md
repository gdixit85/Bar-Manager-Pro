<project>
    <title>Bar Management Flask App</title>
    <description>
        Develop a Flask web application for bar management focused on data entry, price management, and inventory tracking. The app should have a modern, sleek, minimal, and professional design optimized for desktop use on Windows 11, featuring a professional dark theme with gold accents to reflect a premium bar atmosphere, clean minimal interface optimized for data entry and reporting, sophisticated color palette with excellent contrast, and smooth animations with modern card-based layouts. It includes login, dashboard, data entry, reports, settings, and inventory management pages. The app manages alcohol brands (e.g., Royal Stag, Blenders Pride) and their SKUs (e.g., 90ml, 180ml, 750ml) with associated prices, stock levels, expiry dates, and a global VAT rate (default 10%). Users can add/modify/delete brands/SKUs, perform daily sales data entry with auto stock deduction, manage purchases and stock inwards, adjust inventory for breakage/theft, calculate revenue and VAT, generate reports with low stock and expiry alerts, and handle Excel import/export for initial data and monthly reports. It includes Chart.js for visualizations and logs access/errors with rotating files.
    </description>
    <requirements>
        <environment>
            <python_version>3.9+</python_version>
            <dependencies>
                <dependency>Flask==2.3.2</dependency>
                <dependency>SQLAlchemy==2.0.20</dependency>
                <dependency>pandas==2.0.3</dependency>
                <dependency>openpyxl==3.1.2</dependency>
                <dependency>python-dateutil==2.8.2</dependency>
                <dependency>Flask-SQLAlchemy==3.0.5</dependency>
            </dependencies>
            <frontend>
                <library>Bootstrap==5.3.0 (via CDN)</library>
                <library>Chart.js==4.4.0 (via CDN)</library>
                <library>Select2==4.1.0 (via CDN for autocomplete dropdowns)</library>
                <library>Bootstrap Datepicker==1.10.0 (via CDN)</library>
            </frontend>
        </environment>
        <database>
            <type>SQLite</type>
            <schema>
                <table name="brands">
                    <column>id (integer, primary key, auto-increment)</column>
                    <column>name (string, unique, not null)</column>
                </table>
                <table name="skus">
                    <column>id (integer, primary key, auto-increment)</column>
                    <column>brand_id (integer, foreign key to brands.id)</column>
                    <column>size (string, not null, e.g., '750ml')</column>
                </table>
                <table name="prices">
                    <column>id (integer, primary key, auto-increment)</column>
                    <column>sku_id (integer, foreign key to skus.id)</column>
                    <column>price (float, not null, default 0.0)</column>
                    <column>effective_date (date, not null, default current date)</column>
                </table>
                <table name="stock">
                    <column>id (integer, primary key, auto-increment)</column>
                    <column>sku_id (integer, foreign key to skus.id)</column>
                    <column>quantity_in_stock (integer, not null, default 0, >= 0)</column>
                    <column>expiry_date (date, nullable)</column>
                    <column>last_updated (datetime, not null, default current datetime)</column>
                </table>
                <table name="purchases">
                    <column>id (integer, primary key, auto-increment)</column>
                    <column>date (date, not null)</column>
                    <column>sku_id (integer, foreign key to skus.id)</column>
                    <column>quantity (integer, not null, >= 0)</column>
                    <column>purchase_price (float, not null)</column>
                </table>
                <table name="adjustments">
                    <column>id (integer, primary key, auto-increment)</column>
                    <column>date (date, not null)</column>
                    <column>sku_id (integer, foreign key to skus.id)</column>
                    <column>quantity_adjusted (integer, not null, can be negative for deductions)</column>
                    <column>reason (string, not null, e.g., 'breakage', 'theft')</column>
                    <column>notes (string, nullable)</column>
                </table>
                <table name="sales">
                    <column>id (integer, primary key, auto-increment)</column>
                    <column>date (date, not null)</column>
                    <column>sku_id (integer, foreign key to skus.id)</column>
                    <column>quantity (integer, not null, >= 0)</column>
                    <column>revenue (float, not null, MRP before VAT)</column>
                    <column>vat_amount (float, not null, 10% of MRP)</column>
                    <column>finalized (boolean, default False)</column>
                </table>
                <table name="settings">
                    <column>id (integer, primary key, auto-increment)</column>
                    <column>vat_rate (float, not null, default 0.10)</column>
                    <column>updated_at (datetime, not null)</column>
                    <column>low_stock_threshold (integer, not null, default 10)</column>
                </table>
            </schema>
        </database>
        <features>
            <feature name="Login">
                <description>Hardcoded login with username 'admin' and password '12345'. Redirect to dashboard on success, show error on failure.</description>
                <route path="/login" method="GET, POST">
                    <template>login.html</template>
                    <functionality>Render login form. On POST, validate credentials and set session. Redirect to dashboard.</functionality>
                </route>
            </feature>
            <feature name="Dashboard">
                <description>Displays previous day’s revenue, today’s revenue (0 if no entry or holiday), monthly total revenue, monthly total tax, daily revenue, daily tax, current stock levels summary, low stock alerts (quantity below threshold), and expiry alerts (SKUs expiring within 30 days). Use Bootstrap for a sleek, minimal design with card-based layouts and smooth animations.</description>
                <route path="/dashboard" method="GET">
                    <template>dashboard.html</template>
                    <functionality>Query sales, stock, and adjustments tables for revenue, tax, stock, and alert calculations. Display metrics in cards with gold accents on dark theme.</functionality>
                </route>
            </feature>
            <feature name="Data Entry">
                <description>
                    Form with date picker (Bootstrap Datepicker), autocomplete dropdowns (Select2) for brand and SKU, and quantity input. Add rows dynamically to a table showing brand, SKU, quantity, price, VAT, total, and available stock. Prevent negative quantities and quantities exceeding stock. Auto-deduct from stock on save. 'Finalize Day' button shows a summary modal and locks data (sets finalized=True). Enter key moves to next field. Show low stock warnings during entry.
                </description>
                <route path="/data_entry" method="GET, POST">
                    <template>data_entry.html</template>
                    <functionality>
                        GET: Render form with dropdowns populated from brands, skus, and current stock levels.
                        POST: Validate inputs (quantity <= stock), calculate revenue (price * quantity), VAT (revenue * vat_rate), deduct from stock, and save to sales table. Allow multiple rows before finalizing. On finalize, show summary and lock data.
                    </functionality>
                </route>
            </feature>
            <feature name="Inventory Management">
                <description>
                    Track stock levels with auto-updates on sales/purchases/adjustments. Manage stock inwards via purchase form (date, SKU, quantity, purchase price). Allow adjustments for breakage/theft (select SKU, quantity, reason). Display consumption analytics via Chart.js (e.g., monthly consumption trends, top consumed SKUs). Generate inventory reports with low stock and expiry alerts.
                </description>
                <route path="/inventory/purchases" method="GET, POST">
                    <template>inventory_purchases.html</template>
                    <functionality>GET: List purchases with filters. POST: Add purchase, update stock quantity.</functionality>
                </route>
                <route path="/inventory/adjustments" method="GET, POST">
                    <template>inventory_adjustments.html</template>
                    <functionality>GET: List adjustments. POST: Add adjustment (e.g., negative for breakage), update stock.</functionality>
                </route>
                <route path="/inventory/reports" method="GET">
                    <template>inventory_reports.html</template>
                    <functionality>Render Chart.js charts for consumption analytics, low stock list, and expiry alerts.</functionality>
                </route>
            </feature>
            <feature name="Reports">
                <description>
                    Export Excel report named 'Month-year-revenue-report.xls'. First sheet: Total Revenue, Total VAT for the month. Subsequent sheets: One per day with details (brands in columns, SKUs in rows, showing quantities sold, price, total revenue per day, total VAT per day). Include inventory sheets for stock summary, consumption analytics, low stock alerts, and expiry alerts. Show monthly revenue trends, top-selling brands/SKUs (by revenue, quantity, both), and consumption charts using Chart.js bar/pie charts.
                </description>
                <route path="/reports" method="GET, POST">
                    <template>reports.html</template>
                    <functionality>
                        GET: Render charts and export button for selected month.
                        POST: Generate Excel report using pandas/openpyxl (structured as specified) and trigger download, including inventory data.
                    </functionality>
                </route>
            </feature>
            <feature name="Settings">
                <description>
                    Manage brands/SKUs/prices/stock (add/modify/delete, check duplicates), change VAT rate and low stock threshold, edit finalized day entries/sales/stock, and export/import settings as JSON/CSV/Excel.
                </description>
                <route path="/settings/brands" method="GET, POST">
                    <template>settings_brands.html</template>
                    <functionality>CRUD operations for brands, SKUs, prices, and initial stock with price entry. Validate for duplicates.</functionality>
                </route>
                <route path="/settings/vat" method="GET, POST">
                    <template>settings_vat.html</template>
                    <functionality>Update global VAT rate and low stock threshold, store in settings table with timestamp.</functionality>
                </route>
                <route path="/settings/edit_day" method="GET, POST">
                    <template>settings_edit_day.html</template>
                    <functionality>Select date, view/edit finalized sales entries and corresponding stock adjustments.</functionality>
                </route>
                <route path="/settings/export" method="GET">
                    <functionality>Export brands, SKUs, prices, stock, purchases, adjustments, and VAT as JSON/CSV/Excel.</functionality>
                </route>
                <route path="/settings/import" method="GET, POST">
                    <template>settings_import.html</template>
                    <functionality>Import Excel file (brands in columns, SKUs in rows, prices/stock in cells). Validate but allow missing prices/stock, log warnings.</functionality>
                </route>
            </feature>
        </features>
        <logging>
            <description>Log access and errors using Python’s logging module with RotatingFileHandler (max 10MB, rotate files). Include logs for stock updates, adjustments, and alerts.</description>
            <files>
                <file>access.log (log all requests)</file>
                <file>error.log (log errors and exceptions)</file>
            </files>
        </logging>
        <validation>
            <rule>Prevent negative quantities in data entry, purchases, and stock.</rule>
            <rule>Validate dates using date picker (no future dates).</rule>
            <rule>Check for duplicate brands/SKUs in settings.</rule>
            <rule>Allow Excel imports with missing prices/stock, log warnings.</rule>
            <rule>Prevent sales quantity exceeding available stock.</rule>
            <rule>Validate expiry dates (not in past for new stock).</rule>
        </validation>
        <ui>
            <description>Modern, sleek, minimal, professional design using Bootstrap 5 with a professional dark theme (e.g., dark backgrounds, gold text/buttons for accents), clean minimal interface optimized for data entry and reporting, sophisticated color palette (e.g., #1a1a1a background, #D4AF37 gold, high-contrast whites/grays) with excellent contrast, and smooth animations (e.g., fade-ins for cards) with modern card-based layouts. Use Select2 for autocomplete dropdowns, Bootstrap Datepicker for fast date selection. Optimize for desktop (Windows 11). Enter key navigates form fields.</description>
            <templates>
                <template>base.html (base template with navigation, dark theme CSS)</template>
                <template>login.html</template>
                <template>dashboard.html</template>
                <template>data_entry.html</template>
                <template>reports.html</template>
                <template>inventory_purchases.html</template>
                <template>inventory_adjustments.html</template>
                <template>inventory_reports.html</template>
                <template>settings_brands.html</template>
                <template>settings_vat.html</template>
                <template>settings_edit_day.html</template>
                <template>settings_import.html</template>
            </templates>
            <css>
                <![CDATA[
/* Bar Management Design System - Professional Dark Theme */

@layer
 base {
  :root {
    /* Professional Bar Management Color Palette */
    --background: 215 28% 8%;
    --foreground: 210 20% 98%;--card: 217 33% 11%;
--card-foreground: 210 20% 98%;--popover: 217 33% 11%;
--popover-foreground: 210 20% 98%;/* Premium Gold Accent - reflects luxury bar atmosphere */
--primary: 42 87% 55%;
--primary-foreground: 215 28% 8%;/* Sophisticated Secondary */
--secondary: 217 32% 17%;
--secondary-foreground: 210 20% 98%;/* Elegant Muted Tones */
--muted: 217 32% 15%;
--muted-foreground: 215 20% 65%;/* Refined Accent */
--accent: 217 32% 17%;
--accent-foreground: 210 20% 98%;/* Revenue Green */
--success: 142 76% 36%;
--success-foreground: 210 20% 98%;/* Professional Destructive */
--destructive: 0 84% 60%;
--destructive-foreground: 210 20% 98%;/* Elegant Borders */
--border: 217 32% 17%;
--input: 217 32% 17%;
--ring: 42 87% 55%;--radius: 0.75rem;/* Custom Design Tokens */
--revenue-positive: 142 76% 36%;
--revenue-neutral: 215 20% 65%;
--premium-gradient: linear-gradient(135deg, hsl(42 87% 55%), hsl(45 93% 47%));
--dark-gradient: linear-gradient(135deg, hsl(217 33% 11%), hsl(215 28% 8%));
--glass-effect: rgba(255, 255, 255, 0.05);
--shadow-elegant: 0 8px 32px rgba(0, 0, 0, 0.37);
--shadow-premium: 0 4px 20px rgba(251, 191, 36, 0.15);
--transition-smooth: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);  }
}@layer
 base {{
@apply
 border-border;
  }  body {
    @apply
 bg-background text-foreground;
    font-feature-settings: "rlig" 1, "calt" 1;
  }  /* Professional scrollbars */
  ::-webkit-scrollbar {
    width: 6px;
  }  ::-webkit-scrollbar-track {
    background: hsl(var(--background));
  }  ::-webkit-scrollbar-thumb {
    background: hsl(var(--border));
    border-radius: 3px;
  }  ::-webkit-scrollbar-thumb:hover {
    background: hsl(var(--accent));
  }
}@layer
 components {
  /* Custom component styles */
  .glass-card {
    backdrop-filter: blur(16px);
    background: var(--glass-effect);
    border: 1px solid hsl(var(--border));
  }  .premium-gradient {
    background: var(--premium-gradient);
  }  .revenue-positive {
    color: hsl(var(--revenue-positive));
  }  .revenue-neutral {
    color: hsl(var(--revenue-neutral));
  }
}
                ]]>
            </css>
            <js>scripts.js (handle autocomplete, date picker, dynamic rows, Enter key navigation, stock validation)</js>
        </ui>
        <instructions>
            <setup>
                1. Create a virtual environment and install dependencies.
                2. Initialize SQLite database with schema.
                3. Create folders: templates, static/css, static/js.
                4. Place templates, CSS, and JS files in respective folders.
                5. Configure logging with RotatingFileHandler (10MB).
            </setup>
            <run>
                Run python app.py to start the Flask app on localhost:5000.
            </run>
            <structure>
                <file>app.py (main Flask app with routes and logic)</file>
                <file>models.py (SQLAlchemy models for database)</file>
                <file>templates/*.html (HTML templates)</file>
                <file>static/css/styles.css (custom CSS)</file>
                <file>static/js/scripts.js (custom JS)</file>
                <file>access.log (access logs)</file>
                <file>error.log (error logs)</file>
            </structure>
        </instructions>
    </requirements>
</project>

