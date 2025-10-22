// Initialize Select2 for autocomplete dropdowns
$(document).ready(function() {
    console.log('🔍 Checking available jQuery plugins...');
    console.log('- jQuery version:', $.fn.jquery);
    console.log('- Select2 available:', typeof $.fn.select2 === 'function');
    console.log('- Datepicker available:', typeof $.fn.datepicker === 'function');

    // Check if Select2 is available before initializing
    if (typeof $.fn.select2 === 'function') {
        $('.select2').select2({
            theme: 'bootstrap-5'
        });
        console.log('✅ Select2 initialized successfully for', $('.select2').length, 'elements');
    } else {
        console.warn('⚠️ Select2 not available - check if library loaded properly');
    }

    // Initialize Bootstrap Datepicker (simple and reliable)
    if (typeof $.fn.datepicker === 'function') {
        $('.datepicker').datepicker({
            format: 'yyyy-mm-dd',
            autoclose: true,
            todayHighlight: true,
            clearBtn: true
        });

        console.log('✅ Bootstrap Datepicker initialized successfully for', $('.datepicker').length, 'elements');
    } else {
        console.warn('⚠️ Bootstrap Datepicker not available - check if library loaded properly');
    }

    // Data Entry specific functionality
    if ($('#data-entry-form').length > 0) {
        console.log('✅ Initializing data entry functionality');
        initializeDataEntry();
    }

    // Settings Edit Day functionality
    if ($('button[data-sale-id]').length > 0) {
        initializeEditDay();
    }
});

function initializeEditDay() {
    // Handle delete sale buttons
    $('button[data-sale-id]').on('click', function() {
        const saleId = $(this).data('sale-id');
        const row = $(this).closest('tr');

        if (confirm('Are you sure you want to delete this sale? This will restore the stock to inventory.')) {
            $.ajax({
                url: '/delete_sale/' + saleId,
                type: 'POST',
                success: function(response) {
                    if (response.success) {
                        row.fadeOut(300, function() {
                            $(this).remove();
                        });
                        alert('Sale deleted successfully. Stock has been restored.');
                        location.reload(); // Refresh to update stock levels
                    } else {
                        alert('Error deleting sale: ' + response.error);
                    }
                },
                error: function(xhr, status, error) {
                    alert('Error deleting sale: ' + error);
                }
            });
        }
    });
}

function initializeDataEntry() {
    console.log('🎯 Initializing Data Entry functionality');

    // Load brands and SKUs on page load
    loadBrands();

    // Brand change handler
    $(document).on('change', '.brand-select', function() {
        const brandId = $(this).val();
        const row = $(this).closest('.entry-row');
        const skuSelect = row.find('.sku-select');

        if (brandId) {
            loadSKUs(brandId, skuSelect);
            skuSelect.prop('disabled', false);
        } else {
            skuSelect.html('<option value="">Select SKU</option>');
            skuSelect.prop('disabled', true);
            clearRowData(row);
        }
    });

    // SKU change handler
    $(document).on('change', '.sku-select', function() {
        const skuId = $(this).val();
        const row = $(this).closest('.entry-row');

        if (skuId) {
            loadSKUData(skuId, row);
        } else {
            clearRowData(row);
        }
    });

    // Quantity change handler
    $(document).on('input', '.quantity-input', function() {
        const quantity = parseInt($(this).val()) || 0;
        const row = $(this).closest('.entry-row');
        const inventory = parseInt(row.find('.inventory-display').val()) || 0;

        // Validate quantity against inventory
        if (quantity > inventory) {
            $(this).addClass('is-invalid');
            row.find('.low-stock-warning').remove();
            row.find('td:last').append('<small class="text-danger low-stock-warning">Insufficient inventory!</small>');
        } else {
            $(this).removeClass('is-invalid');
            row.find('.low-stock-warning').remove();

            // Show low inventory warning if quantity approaches inventory limit
            if (inventory > 0 && quantity >= inventory * 0.8) {
                row.find('.low-stock-warning').remove();
                row.find('td:last').append('<small class="text-warning low-stock-warning">Low inventory warning</small>');
            }
        }
    });

    // Add row functionality
    $('#add-row').on('click', function() {
        const newRow = $('#entry-rows .entry-row:first').clone();
        clearRowData(newRow);
        newRow.find('.brand-select').val('');
        $('#entry-rows').append(newRow);
        initializeSelect2ForRow(newRow);
    });

    // Remove row functionality
    $(document).on('click', '.remove-row', function() {
        if ($('.entry-row').length > 1) {
            $(this).closest('.entry-row').remove();
            updateSummary();
        } else {
            alert('At least one row is required');
        }
    });

    // Calculate summary
    $('#calculate-summary').on('click', function() {
        updateSummary();
        $('#summary-display').show();
    });

    // Finalize day - Custom overlay approach (no Bootstrap modal dependency)
    $('#finalize-btn').on('click', function(e) {
        e.preventDefault();
        console.log('🎯 Finalize button clicked');

        // Validate all rows
        let isValid = true;
        let hasData = false;

        $('.entry-row').each(function() {
            const quantity = parseInt($(this).find('.quantity-input').val()) || 0;
            const inventory = parseInt($(this).find('.inventory-display').val()) || 0;
            const brand = $(this).find('.brand-select').val();
            const sku = $(this).find('.sku-select').val();

            if (quantity > 0) {
                hasData = true;

                if (!brand || !sku) {
                    isValid = false;
                    return false;
                }

                if (quantity > inventory) {
                    isValid = false;
                    alert('One or more items have insufficient inventory');
                    return false;
                }
            }
        });

        if (!hasData) {
            alert('Please add at least one sale entry before finalizing');
            return;
        }

        if (!isValid) {
            alert('Please fill all required fields and ensure sufficient stock');
            return;
        }

        console.log('✅ Validation passed, generating summary...');

        // Generate summary
        const summaryHtml = generateFinalizeSummary();
        console.log('📄 Generated summary HTML length:', summaryHtml.length);

        // Set summary content in custom overlay
        $('#finalize-summary').html(summaryHtml);
        console.log('📝 Summary content set in custom overlay');

        // Show custom overlay
        $('#finalize-overlay').fadeIn(300, function() {
            console.log('🎪 Custom overlay is now visible');
            console.log('📊 Summary content in overlay:', $('#finalize-summary').html().substring(0, 200) + '...');
        });
    });

    // Confirm finalize - Custom overlay approach
    $('#confirm-finalize').on('click', function(e) {
        e.preventDefault();
        console.log('🔒 Confirm finalize clicked');

        // Remove any existing finalize input to avoid duplicates
        $('#data-entry-form input[name="finalize"]').remove();

        // Add finalize flag
        $('#data-entry-form').append('<input type="hidden" name="finalize" value="1">');

        // Hide overlay and submit form
        $('#finalize-overlay').fadeOut(300, function() {
            console.log('📤 Submitting form after overlay hidden');
            $('#data-entry-form').submit();
        });
    });

    // Cancel finalize - Custom overlay approach
    $('#cancel-finalize').on('click', function(e) {
        e.preventDefault();
        console.log('❌ Cancel finalize clicked');

        // Hide overlay
        $('#finalize-overlay').fadeOut(300);
    });

    // Close overlay with X button
    $('#finalize-close').on('click', function(e) {
        e.preventDefault();
        console.log('❌ Close finalize clicked');

        // Hide overlay
        $('#finalize-overlay').fadeOut(300);
    });

    // Close overlay when clicking outside
    $('#finalize-overlay').on('click', function(e) {
        if (e.target === this) {
            console.log('❌ Overlay background clicked');
            $('#finalize-overlay').fadeOut(300);
        }
    });

    // Enter key navigation
    $(document).on('keydown', 'input, select', function(e) {
        if (e.key === 'Enter') {
            e.preventDefault();
            const currentElement = $(this);
            const currentRow = currentElement.closest('.entry-row');
            const currentInputs = currentRow.find('input, select');
            const currentIndex = currentInputs.index(currentElement);

            if (currentIndex < currentInputs.length - 1) {
                // Move to next field in same row
                currentInputs.eq(currentIndex + 1).focus();
            } else {
                // Move to next row or add new row
                const nextRow = currentRow.next('.entry-row');
                if (nextRow.length) {
                    nextRow.find('input, select').first().focus();
                } else {
                    // Add new row and focus first field
                    $('#add-row').click();
                    setTimeout(() => {
                        $('#entry-rows .entry-row:last input, #entry-rows .entry-row:last select').first().focus();
                    }, 100);
                }
            }
        }
    });
}

function loadBrands() {
    // Brands are already loaded in template
    $('.brand-select').each(function() {
        initializeSelect2ForElement($(this));
    });
}

function loadSKUs(brandId, skuSelect) {
    $.get(`/get_skus/${brandId}`)
        .done(function(data) {
            skuSelect.html('<option value="">Select SKU</option>');
            data.forEach(function(sku) {
                skuSelect.append(`<option value="${sku.id}">${sku.size}</option>`);
            });
            initializeSelect2ForElement(skuSelect);
        })
        .fail(function() {
            console.error('Failed to load SKUs');
        });
}

function loadSKUData(skuId, row) {
    // Get inventory for SKU (Purchases - Adjustments)
    $.get(`/get_inventory/${skuId}`)
        .done(function(data) {
            row.find('.inventory-display').val(data.inventory);
        })
        .fail(function() {
            console.error('Failed to load inventory data');
        });
}

function clearRowData(row) {
    row.find('input').val('');
    row.find('.low-stock-warning').remove();
    row.find('.quantity-input').removeClass('is-invalid');
    row.find('.inventory-display').val('');
    row.find('.sku-select').html('<option value="">Select SKU</option>').prop('disabled', true);
}

function updateSummary() {
    let totalItems = 0;
    let totalRevenue = 0;
    let totalVat = 0;

    $('.entry-row').each(function() {
        const quantity = parseInt($(this).find('.quantity-input').val()) || 0;
        const price = parseFloat($(this).find('.price-display').val()) || 0;
        const vat = parseFloat($(this).find('.vat-display').val()) || 0;

        totalItems += quantity;
        totalRevenue += quantity * price;
        totalVat += vat;
    });

    const netTotal = totalRevenue + totalVat;

    $('#total-items').text(totalItems);
    $('#total-revenue').text('₹' + totalRevenue.toFixed(2));
    $('#total-vat').text('₹' + totalVat.toFixed(2));
    $('#net-total').text('₹' + netTotal.toFixed(2));
}

function generateFinalizeSummary() {
    console.log('🔄 Generating finalize summary...');

    // Get the selected date
    const selectedDate = $('#sale_date').val();

    let summary = `<div class="row"><div class="col-12"><h6 class="mb-3">📋 Sales Summary for ${selectedDate}:</h6><div class="table-responsive"><table class="table table-sm table-dark"><thead><tr><th>Brand & SKU</th><th>Inventory</th><th>Qty Sold</th><th>Remaining</th></tr></thead><tbody>`;
    let totalItems = 0;

    $('.entry-row').each(function() {
        const brand = $(this).find('.brand-select option:selected').text();
        const sku = $(this).find('.sku-select option:selected').text();
        const quantity = parseInt($(this).find('.quantity-input').val()) || 0;
        const inventory = parseInt($(this).find('.inventory-display').val()) || 0;
        const remaining = inventory - quantity;

        if (quantity > 0) {
            summary += `<tr><td>${brand} ${sku}</td><td>${inventory}</td><td class="text-warning">${quantity}</td><td class="${remaining <= 0 ? 'text-danger' : remaining < 10 ? 'text-warning' : 'text-success'}">${remaining}</td></tr>`;
            totalItems += quantity;
        }
    });

    summary += `</tbody></table></div></div></div>`;

    summary += `<div class="row mt-3"><div class="col-12"><div class="card glass-card"><div class="card-body text-center"><div class="row"><div class="col-md-6"><h6>Total Items Sold</h6><h4 class="text-warning">${totalItems}</h4></div><div class="col-md-6"><h6>Date</h6><h4>${selectedDate}</h4></div></div></div></div></div>`;

    console.log('✅ Summary generated successfully');
    return summary;
}

function initializeSelect2ForRow(row) {
    row.find('.brand-select, .sku-select').each(function() {
        initializeSelect2ForElement($(this));
    });
}

function initializeSelect2ForElement(element) {
    if (typeof $.fn.select2 === 'function') {
        element.select2({
            theme: 'bootstrap-5',
            width: '100%'
        });
    }
}