/**
 * POS Billing Workstation Script
 * Cart Management, Product Filtering, Real-time Taxes/Discounts,
 * Checkout Transactions, Thermal/A4 Receipt & QR Code Generation
 */

let cart = [];
let currentPaymentMethod = 'cash';
let activeCategory = 'All';

document.addEventListener('DOMContentLoaded', () => {
    initCategoryFilter();
    initProductSearch();
    initPaymentTabs();
    initDiscountAndTaxListeners();
    renderCart();
});

/* Category Filter Pills */
function initCategoryFilter() {
    const pills = document.querySelectorAll('.cat-pill');
    pills.forEach(pill => {
        pill.addEventListener('click', () => {
            pills.forEach(p => p.classList.remove('active'));
            pill.classList.add('active');
            activeCategory = pill.getAttribute('data-category');
            filterCatalog();
        });
    });
}

/* Product Search Input */
function initProductSearch() {
    const searchInput = document.getElementById('posProductSearch');
    if (searchInput) {
        searchInput.addEventListener('input', () => {
            filterCatalog();
        });

        // Press Enter to trigger instant barcode lookup
        searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                const code = searchInput.value.trim();
                if (code) {
                    lookupBarcodeDirectly(code);
                }
            }
        });
    }
}

function filterCatalog() {
    const searchInput = document.getElementById('posProductSearch');
    const query = searchInput ? searchInput.value.toLowerCase().trim() : '';
    const cards = document.querySelectorAll('.pos-product-card');

    cards.forEach(card => {
        const name = card.getAttribute('data-name').toLowerCase();
        const barcode = (card.getAttribute('data-barcode') || '').toLowerCase();
        const category = card.getAttribute('data-category');

        const matchesQuery = !query || name.includes(query) || barcode.includes(query);
        const matchesCategory = activeCategory === 'All' || category === activeCategory;

        if (matchesQuery && matchesCategory) {
            card.style.display = 'flex';
        } else {
            card.style.display = 'none';
        }
    });
}

/* Payment Method Tabs */
function initPaymentTabs() {
    const tabs = document.querySelectorAll('.pay-tab-btn');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            currentPaymentMethod = tab.getAttribute('data-method');
            showToast('info', 'Payment Method', `Selected ${currentPaymentMethod.toUpperCase()} payment.`);
        });
    });
}

/* Discount & Tax Listeners */
function initDiscountAndTaxListeners() {
    const discountInput = document.getElementById('cartDiscount');
    const taxSelect = document.getElementById('cartTaxRate');

    if (discountInput) discountInput.addEventListener('input', calculateCartTotals);
    if (taxSelect) taxSelect.addEventListener('change', calculateCartTotals);
}

/* Add Product To Cart */
function addToCart(product) {
    if (product.stock_quantity <= 0) {
        AudioFeedback.beepError();
        showToast('warning', 'Out of Stock', `'${product.product_name}' is currently out of stock.`);
        return;
    }

    const existing = cart.find(item => item.product_id === product.product_id);

    if (existing) {
        if (existing.quantity + 1 > product.stock_quantity) {
            AudioFeedback.beepError();
            showToast('warning', 'Stock Limit Reached', `Only ${product.stock_quantity} units available in stock.`);
            return;
        }
        existing.quantity += 1;
        existing.subtotal = existing.quantity * existing.selling_price;
    } else {
        cart.push({
            product_id: product.product_id,
            product_name: product.product_name,
            barcode: product.barcode || '',
            selling_price: parseFloat(product.selling_price),
            stock_quantity: parseInt(product.stock_quantity),
            quantity: 1,
            subtotal: parseFloat(product.selling_price)
        });
    }

    AudioFeedback.beepSuccess();
    renderCart();
}

function updateCartQuantity(productId, delta) {
    const item = cart.find(i => i.product_id === productId);
    if (!item) return;

    const newQty = item.quantity + delta;

    if (newQty <= 0) {
        removeFromCart(productId);
        return;
    }

    if (newQty > item.stock_quantity) {
        AudioFeedback.beepError();
        showToast('warning', 'Stock Limit', `Cannot exceed available inventory (${item.stock_quantity} units).`);
        return;
    }

    item.quantity = newQty;
    item.subtotal = item.quantity * item.selling_price;
    renderCart();
}

function removeFromCart(productId) {
    cart = cart.filter(i => i.product_id !== productId);
    renderCart();
}

function clearCart() {
    if (cart.length === 0) return;
    if (confirm("Are you sure you want to clear the current cart?")) {
        cart = [];
        renderCart();
        showToast('info', 'Cart Cleared', 'All items removed from billing cart.');
    }
}

/* Render Cart Items */
function renderCart() {
    const container = document.getElementById('cartItemsContainer');
    const emptyState = document.getElementById('cartEmptyState');
    const cartCountBadge = document.getElementById('cartItemCount');

    if (!container) return;

    if (cart.length === 0) {
        container.innerHTML = `
            <div class="empty-state" id="cartEmptyState">
                <div class="empty-state-icon">🛒</div>
                <h4>Cart is Empty</h4>
                <p>Click on products or scan barcodes to begin billing</p>
            </div>
        `;
        if (cartCountBadge) cartCountBadge.textContent = '0 items';
        calculateCartTotals();
        return;
    }

    let totalItems = 0;
    let html = '';

    cart.forEach(item => {
        totalItems += item.quantity;
        html += `
            <div class="cart-item-row">
                <div class="cart-item-info">
                    <div class="item-name">${escapeHtml(item.product_name)}</div>
                    <div class="item-price">₹${item.selling_price.toFixed(2)} each</div>
                </div>
                <div class="cart-qty-control">
                    <button class="qty-btn" onclick="updateCartQuantity(${item.product_id}, -1)">−</button>
                    <span class="qty-display">${item.quantity}</span>
                    <button class="qty-btn" onclick="updateCartQuantity(${item.product_id}, 1)">+</button>
                </div>
                <div class="cart-item-subtotal">₹${item.subtotal.toFixed(2)}</div>
                <button class="cart-item-remove-btn" onclick="removeFromCart(${item.product_id})" title="Remove item">✕</button>
            </div>
        `;
    });

    container.innerHTML = html;
    if (cartCountBadge) cartCountBadge.textContent = `${totalItems} ${totalItems === 1 ? 'item' : 'items'}`;
    calculateCartTotals();
}

/* Totals Calculation */
function calculateCartTotals() {
    const subtotalEl = document.getElementById('cartSubtotalDisplay');
    const taxEl = document.getElementById('cartTaxDisplay');
    const grandTotalEl = document.getElementById('cartGrandTotalDisplay');
    const discountInput = document.getElementById('cartDiscount');
    const taxSelect = document.getElementById('cartTaxRate');

    const subtotal = cart.reduce((sum, item) => sum + item.subtotal, 0);
    const discount = parseFloat(discountInput ? discountInput.value : 0) || 0;
    const taxRate = parseFloat(taxSelect ? taxSelect.value : 18) || 0;

    const netTaxable = Math.max(0, subtotal - discount);
    const taxAmount = netTaxable * (taxRate / 100);
    const grandTotal = netTaxable + taxAmount;

    if (subtotalEl) subtotalEl.textContent = `₹${subtotal.toFixed(2)}`;
    if (taxEl) taxEl.textContent = `+₹${taxAmount.toFixed(2)}`;
    if (grandTotalEl) grandTotalEl.textContent = `₹${grandTotal.toFixed(2)}`;

    return {
        subtotal: subtotal,
        discount: discount,
        taxRate: taxRate,
        taxAmount: taxAmount,
        grandTotal: grandTotal
    };
}

/* Lookup Barcode via API */
function lookupBarcodeDirectly(barcode) {
    fetch(`/api/products/barcode/${encodeURIComponent(barcode)}`)
        .then(res => res.json())
        .then(data => {
            if (data.success && data.product) {
                addToCart(data.product);
                showToast('success', 'Product Found', `Added ${data.product.product_name} to cart.`);
                const searchInput = document.getElementById('posProductSearch');
                if (searchInput) searchInput.value = '';
                filterCatalog();
            } else {
                AudioFeedback.beepError();
                showToast('error', 'Barcode Not Found', data.message || `No product matches barcode ${barcode}`);
            }
        })
        .catch(err => {
            AudioFeedback.beepError();
            showToast('error', 'Lookup Error', 'Failed to communicate with store server.');
        });
}

/* Complete Sale & Checkout Transaction */
function completeSale() {
    if (cart.length === 0) {
        AudioFeedback.beepError();
        showToast('warning', 'Empty Cart', 'Please add products to cart before completing sale.');
        return;
    }

    const customerSelect = document.getElementById('cartCustomerSelect');
    const customerId = customerSelect ? customerSelect.value : null;
    const totals = calculateCartTotals();

    const payload = {
        customer_id: customerId ? parseInt(customerId) : null,
        items: cart.map(item => ({
            product_id: item.product_id,
            quantity: item.quantity,
            price: item.selling_price
        })),
        discount: totals.discount,
        tax_rate: totals.taxRate,
        payment_method: currentPaymentMethod
    };

    const checkoutBtn = document.getElementById('checkoutCompleteBtn');
    if (checkoutBtn) {
        checkoutBtn.disabled = true;
        checkoutBtn.innerHTML = `<span>⏳ Processing Sale...</span>`;
    }

    fetch('/api/sales/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
        if (checkoutBtn) {
            checkoutBtn.disabled = false;
            checkoutBtn.innerHTML = `<span>💳 Complete Sale & Print Bill</span>`;
        }

        if (data.success) {
            AudioFeedback.beepSuccess();
            showToast('success', 'Sale Completed!', `Invoice ${data.invoice_no} recorded successfully.`);
            
            // Show Invoice Receipt Modal
            displayInvoiceReceipt(data);

            // Update UI Stock counts
            cart.forEach(item => {
                const stockBadge = document.getElementById(`stock-badge-${item.product_id}`);
                const card = document.getElementById(`prod-card-${item.product_id}`);
                if (stockBadge) {
                    const remaining = item.stock_quantity - item.quantity;
                    stockBadge.textContent = `${remaining} left`;
                    if (remaining <= 0) {
                        stockBadge.className = 'badge badge-danger';
                        if (card) card.classList.add('out-of-stock');
                    }
                }
            });

            // Reset Cart
            cart = [];
            renderCart();
        } else {
            AudioFeedback.beepError();
            showToast('error', 'Checkout Failed', data.message || 'Transaction could not be completed.');
        }
    })
    .catch(err => {
        if (checkoutBtn) {
            checkoutBtn.disabled = false;
            checkoutBtn.innerHTML = `<span>💳 Complete Sale & Print Bill</span>`;
        }
        AudioFeedback.beepError();
        showToast('error', 'Transaction Error', 'Network or server error during checkout.');
    });
}

/* Display Invoice Receipt Modal with QR Code */
function displayInvoiceReceipt(invoiceData) {
    document.getElementById('receiptInvoiceNo').textContent = invoiceData.invoice_no;
    document.getElementById('receiptDate').textContent = invoiceData.sale_date;
    document.getElementById('receiptCustomerName').textContent = invoiceData.customer_name;
    document.getElementById('receiptPaymentMethod').textContent = invoiceData.payment_method.toUpperCase();

    // Items table
    const tableBody = document.getElementById('receiptItemsBody');
    let itemsHtml = '';
    invoiceData.items.forEach((it, idx) => {
        itemsHtml += `
            <tr>
                <td>${idx + 1}</td>
                <td><strong>${escapeHtml(it.product_name)}</strong></td>
                <td style="text-align: center;">${it.quantity}</td>
                <td style="text-align: right;">₹${it.price.toFixed(2)}</td>
                <td style="text-align: right;"><strong>₹${it.subtotal.toFixed(2)}</strong></td>
            </tr>
        `;
    });
    tableBody.innerHTML = itemsHtml;

    // Totals
    document.getElementById('receiptSubtotal').textContent = `₹${invoiceData.subtotal.toFixed(2)}`;
    document.getElementById('receiptDiscount').textContent = `-₹${invoiceData.discount.toFixed(2)}`;
    document.getElementById('receiptTax').textContent = `+₹${invoiceData.tax_amount.toFixed(2)} (${invoiceData.tax_rate}%)`;
    document.getElementById('receiptGrandTotal').textContent = `₹${invoiceData.final_amount.toFixed(2)}`;

    // Set download PDF link
    const pdfBtn = document.getElementById('receiptDownloadPdfBtn');
    if (pdfBtn) {
        pdfBtn.href = `/sales/${invoiceData.sale_id}/pdf`;
    }

    // Dynamic QR Code Generation
    const qrContainer = document.getElementById('receiptQrCodeBox');
    qrContainer.innerHTML = '';
    if (typeof QRCode !== 'undefined') {
        new QRCode(qrContainer, {
            text: invoiceData.qr_payload,
            width: 110,
            height: 110,
            colorDark: "#0f172a",
            colorLight: "#ffffff",
            correctLevel: QRCode.CorrectLevel.M
        });
    }

    openModal('invoiceReceiptModal');
}

/* Quick Add Customer from POS */
function submitQuickCustomer() {
    const name = document.getElementById('quickCustName').value.trim();
    const phone = document.getElementById('quickCustPhone').value.trim();
    const email = document.getElementById('quickCustEmail').value.trim();
    const address = document.getElementById('quickCustAddress').value.trim();

    if (!name) {
        showToast('warning', 'Missing Name', 'Customer name is required.');
        return;
    }

    fetch('/customers/add', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: JSON.stringify({
            customer_name: name,
            phone: phone,
            email: email,
            address: address
        })
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            showToast('success', 'Customer Added', `Added ${data.customer_name}`);
            const select = document.getElementById('cartCustomerSelect');
            if (select) {
                const opt = document.createElement('option');
                opt.value = data.customer_id;
                opt.textContent = `${data.customer_name} (${data.phone || 'No phone'})`;
                opt.selected = true;
                select.appendChild(opt);
            }
            closeModal('quickAddCustomerModal');
        } else {
            showToast('error', 'Error', data.message || 'Failed to add customer');
        }
    })
    .catch(err => {
        showToast('error', 'Server Error', 'Failed to communicate with store server.');
    });
}
