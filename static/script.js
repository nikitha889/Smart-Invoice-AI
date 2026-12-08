
let currentInvoice = null;
let busy = false;

const $ = (id) => document.getElementById(id);

// API communication
async function apiRequest(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            data.message || "Request failed. Please try again."
        );
    }

    return data;
}

// Error message
function showError(message) {
    $("error").textContent = message;
    $("error").hidden = false;
}

// Success message
function showSuccess(message) {
    $("success").textContent = message;
    $("success").hidden = false;
}

// Clear messages
function clearMessages() {
    $("error").hidden = true;
    $("success").hidden = true;
    $("retryButton").hidden = true;
}

// Enable and disable controls
function setBusy(value) {
    busy = value;

    [
        "extractButton",
        "invoiceFile",
        "mode",
        "retryButton",
        "approveButton"
    ].forEach(id => {
        $(id).disabled = value;
    });

    ["vendor", "amount", "invoiceDate"].forEach(id => {
        $(id).disabled =
            value || currentInvoice?.status === "APPROVED";
    });
}

// Upload and extract invoice
async function uploadInvoice() {

    if (busy) return;

    clearMessages();

    const file = $("invoiceFile").files[0];

    if (!file) {
        showError("Please select an invoice file.");
        return;
    }

    if (file.size > 10 * 1024 * 1024) {
        showError("File size must be below 10 MB.");
        return;
    }

    const formData = new FormData();

    formData.append("file", file);
    formData.append("mode", $("mode").value);

    currentInvoice = null;

    setBusy(true);

    $("reviewSection").hidden = true;
    $("loading").hidden = false;
    $("extractButton").textContent = "Processing...";

    try {

        const data = await apiRequest("/upload", {
            method: "POST",
            body: formData
        });

        displayInvoice(data);

        showSuccess(
            "Invoice extracted successfully. Please verify the details."
        );

        await loadInvoices();

        $("reviewSection").scrollIntoView({
            behavior: "smooth"
        });

    } catch (error) {

        showError(error.message);
        $("retryButton").hidden = false;

    } finally {

        setBusy(false);

        $("loading").hidden = true;
        $("extractButton").textContent = "Extract Invoice";
    }
}

// Display confidence score
function setConfidence(inputId, labelId, confidence) {

    $(labelId).textContent = `${confidence}% confidence`;

    $(inputId).classList.toggle(
        "low-confidence",
        Number(confidence) < 80
    );
}

// Display extracted invoice
function displayInvoice(data) {

    currentInvoice = data;

    $("reviewSection").hidden = false;

    $("vendor").value = data.vendor;
    $("amount").value = data.amount;
    $("invoiceDate").value = data.invoice_date;

    setConfidence(
        "vendor",
        "vendorConfidence",
        data.vendor_confidence
    );

    setConfidence(
        "amount",
        "amountConfidence",
        data.amount_confidence
    );

    setConfidence(
        "invoiceDate",
        "dateConfidence",
        data.date_confidence
    );

    $("status").textContent = data.status;

    const approved = data.status === "APPROVED";

    $("status").classList.toggle("approved", approved);

    $("approveButton").hidden = approved;

    ["vendor", "amount", "invoiceDate"].forEach(id => {
        $(id).disabled = approved || busy;
    });
}

// Retry failed extraction
function retryInvoice() {

    $("mode").value = "normal";

    uploadInvoice();
}

// Approve corrected invoice
async function approveInvoice() {

    if (!currentInvoice || busy) return;

    clearMessages();

    const vendor = $("vendor").value.trim();
    const amount = $("amount").value;
    const invoiceDate = $("invoiceDate").value;

    if (
        !vendor ||
        !amount ||
        !Number.isFinite(Number(amount)) ||
        Number(amount) <= 0 ||
        !invoiceDate
    ) {
        showError("Please enter valid invoice details.");
        $("error").scrollIntoView({ behavior: "smooth" });
        return;
    }

    setBusy(true);

    $("approveButton").textContent = "Saving...";

    try {

        const data = await apiRequest(
            `/approve/${currentInvoice.id}`,
            {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    vendor: vendor,
                    amount: amount,
                    invoice_date: invoiceDate
                })
            }
        );

        displayInvoice(data);

        showSuccess("Invoice approved successfully.");

        await loadInvoices();

    } catch (error) {

        showError(error.message);
        $("error").scrollIntoView({ behavior: "smooth" });

    } finally {

        setBusy(false);

        $("approveButton").textContent = "Approve Invoice";
    }
}

// Load invoice history
async function loadInvoices() {

    try {

        const invoices = await apiRequest("/invoices");

        $("totalInvoices").textContent = invoices.length;

        $("pendingInvoices").textContent =
            invoices.filter(
                invoice => invoice.status === "PENDING_REVIEW"
            ).length;

        $("approvedInvoices").textContent =
            invoices.filter(
                invoice => invoice.status === "APPROVED"
            ).length;

        const table = $("invoiceTable");

        table.replaceChildren();

        if (invoices.length === 0) {

            const row = table.insertRow();
            const cell = row.insertCell();

            cell.colSpan = 6;
            cell.className = "empty";
            cell.textContent = "No invoices available.";

            return;
        }

        invoices.forEach(invoice => {

            const row = table.insertRow();

            row.insertCell().textContent = invoice.id;

            row.insertCell().textContent = invoice.vendor;

            row.insertCell().textContent =
                "₹" + Number(invoice.amount).toFixed(2);

            row.insertCell().textContent =
                invoice.invoice_date;

            const statusCell = row.insertCell();

            const status = document.createElement("span");

            status.className = "status";

            if (invoice.status === "APPROVED") {
                status.classList.add("approved");
            }

            status.textContent = invoice.status;

            statusCell.appendChild(status);

            const actionCell = row.insertCell();

            const button = document.createElement("button");

            button.className = "secondary-btn";

            button.textContent =
                invoice.status === "APPROVED"
                    ? "View"
                    : "Review";

            button.onclick = () => {

                if (busy) return;

                clearMessages();

                displayInvoice(invoice);

                $("reviewSection").scrollIntoView({
                    behavior: "smooth"
                });
            };

            actionCell.appendChild(button);
        });

    } catch (error) {

        showError(error.message);
    }
}

// Load records when the page opens
document.addEventListener("DOMContentLoaded", loadInvoices);

