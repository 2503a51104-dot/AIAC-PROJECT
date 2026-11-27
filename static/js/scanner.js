/**
 * Mobile QR & Barcode Scanner Engine
 * Uses html5-qrcode for 1D/2D scanning with rear/front camera support,
 * audio beep synthesis, vibration, automatic POS cart addition & manual fallback.
 */

let html5QrCode = null;
let isScannerRunning = false;
let currentFacingMode = "environment"; // Prefer rear camera on mobile phones

function openScannerModal() {
    openModal('scannerModal');
    startCameraScanner();
}

function closeScannerModal() {
    stopCameraScanner();
    closeModal('scannerModal');
}

function startCameraScanner() {
    const readerElement = document.getElementById("reader");
    const statusMsg = document.getElementById("scannerStatusMsg");

    if (!readerElement) return;

    if (typeof Html5Qrcode === "undefined") {
        if (statusMsg) {
            statusMsg.innerHTML = `<span style="color:var(--rose);">Scanner library loading... Please check internet or refresh.</span>`;
        }
        return;
    }

    if (isScannerRunning && html5QrCode) {
        return;
    }

    html5QrCode = new Html5Qrcode("reader");

    const config = {
        fps: 15,
        qrbox: { width: 250, height: 180 },
        aspectRatio: 1.0,
        experimentalFeatures: {
            useBarCodeDetectorIfSupported: true
        }
    };

    if (statusMsg) {
        statusMsg.innerHTML = `<span>Starting camera (${currentFacingMode === 'environment' ? 'Rear' : 'Front'})...</span>`;
    }

    html5QrCode.start(
        { facingMode: currentFacingMode },
        config,
        onScanSuccess,
        onScanFailure
    ).then(() => {
        isScannerRunning = true;
        if (statusMsg) {
            statusMsg.innerHTML = `<span style="color:var(--emerald);">● Camera active. Point at product barcode or QR code.</span>`;
        }
    }).catch(err => {
        console.warn("Camera init error:", err);
        isScannerRunning = false;
        if (statusMsg) {
            statusMsg.innerHTML = `
                <div style="color:var(--rose); font-size:12px; margin-top:8px;">
                    ⚠️ Camera permission denied or not available.<br/>
                    (Camera requires HTTPS or localhost). Please use the manual barcode fallback below.
                </div>
            `;
        }
    });
}

function stopCameraScanner() {
    if (html5QrCode && isScannerRunning) {
        html5QrCode.stop().then(() => {
            html5QrCode.clear();
            isScannerRunning = false;
        }).catch(err => {
            console.error("Failed to stop scanner:", err);
            isScannerRunning = false;
        });
    }
}

function switchCamera() {
    stopCameraScanner();
    currentFacingMode = currentFacingMode === "environment" ? "user" : "environment";
    setTimeout(() => {
        startCameraScanner();
    }, 400);
}

// Successful Scan Callback
function onScanSuccess(decodedText, decodedResult) {
    if (!decodedText) return;

    // Audio & vibration feedback
    AudioFeedback.beepSuccess();
    if (navigator.vibrate) {
        navigator.vibrate(120);
    }

    const cleanCode = decodedText.trim();
    const statusMsg = document.getElementById("scannerStatusMsg");
    if (statusMsg) {
        statusMsg.innerHTML = `<span style="color:var(--primary); font-weight:700;">Scanned: ${escapeHtml(cleanCode)}</span>`;
    }

    // Stop scanner temporarily to prevent duplicate firing
    stopCameraScanner();

    // Query backend API for product with this barcode
    fetch(`/api/products/barcode/${encodeURIComponent(cleanCode)}`)
        .then(res => res.json())
        .then(data => {
            if (data.success && data.product) {
                // If on POS billing page, auto-add to cart
                if (typeof addToCart === 'function') {
                    addToCart(data.product);
                    showToast('success', 'Product Scanned & Added', `${data.product.product_name} added to cart!`);
                } else {
                    showToast('success', 'Product Found', `${data.product.product_name} - ₹${data.product.selling_price}`);
                }
                closeScannerModal();
            } else {
                AudioFeedback.beepError();
                showToast('warning', 'Barcode Not In Catalog', `No product found matching code: ${cleanCode}`);
                // Restart scanner for next scan
                setTimeout(() => {
                    startCameraScanner();
                }, 1500);
            }
        })
        .catch(err => {
            AudioFeedback.beepError();
            showToast('error', 'Lookup Failed', 'Could not verify barcode with server.');
            setTimeout(() => {
                startCameraScanner();
            }, 1500);
        });
}

function onScanFailure(error) {
    // Continuous frame scanning, no need to spam logs
}

/* Fallback Manual Barcode Submit in Scanner Modal */
function handleManualBarcodeSubmit() {
    const input = document.getElementById('manualBarcodeInput');
    if (!input || !input.value.trim()) return;

    const code = input.value.trim();
    onScanSuccess(code, null);
    input.value = '';
}
