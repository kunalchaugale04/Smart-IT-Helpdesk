/* Client-side form helpers and interactive controls for Smart IT Helpdesk */

document.addEventListener("DOMContentLoaded", function () {
    // 1. Toggle password visibility on login and registration forms
    document.querySelectorAll("[data-toggle-password]").forEach(function (button) {
        button.addEventListener("click", function () {
            const targetId = button.getAttribute("data-toggle-password");
            const input = document.getElementById(targetId);
            const icon = button.querySelector("i");
            if (!input) {
                return;
            }
            if (input.type === "password") {
                input.type = "text";
                if (icon) {
                    icon.className = "bi bi-eye-slash";
                }
                button.setAttribute("aria-label", "Hide password");
            } else {
                input.type = "password";
                if (icon) {
                    icon.className = "bi bi-eye";
                }
                button.setAttribute("aria-label", "Show password");
            }
        });
    });

    // 2. Confirm password matching check on registration form
    const registerForm = document.getElementById("registerForm");
    if (registerForm) {
        const passwordField = document.getElementById("password");
        const confirmField = document.getElementById("confirm_password");

        function validatePasswordMatch() {
            if (!passwordField || !confirmField) {
                return;
            }
            if (confirmField.value && passwordField.value !== confirmField.value) {
                confirmField.setCustomValidity("Passwords do not match.");
            } else {
                confirmField.setCustomValidity("");
            }
        }

        if (passwordField && confirmField) {
            passwordField.addEventListener("input", validatePasswordMatch);
            confirmField.addEventListener("input", validatePasswordMatch);
        }
    }

    // 3. Bootstrap validation styling on forms with .needs-validation
    document.querySelectorAll("form.needs-validation").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add("was-validated");
        });
    });

    // 4. Live character counter for textareas with data-char-count
    document.querySelectorAll("textarea[data-char-count]").forEach(function (textarea) {
        const counterId = textarea.getAttribute("data-char-count");
        const counterEl = document.getElementById(counterId);
        if (!counterEl) {
            return;
        }
        function updateCounter() {
            const maxLen = textarea.getAttribute("maxlength") || "5000";
            counterEl.textContent = textarea.value.length + " / " + maxLen + " characters";
        }
        updateCounter();
        textarea.addEventListener("input", updateCounter);
    });

    // 5. Client-side table search filter where data-table-filter is configured
    document.querySelectorAll("[data-table-filter]").forEach(function (searchInput) {
        const tableSelector = searchInput.getAttribute("data-table-filter");
        const table = document.querySelector(tableSelector);
        if (!table) {
            return;
        }
        const rows = Array.from(table.querySelectorAll("tbody tr[data-searchable]"));
        const emptyNotice = document.getElementById("clientFilterEmpty");

        searchInput.addEventListener("input", function () {
            const term = searchInput.value.trim().toLowerCase();
            let visibleCount = 0;

            rows.forEach(function (row) {
                const text = row.textContent.toLowerCase();
                const isVisible = term === "" || text.indexOf(term) !== -1;
                row.style.display = isVisible ? "" : "none";
                if (isVisible) {
                    visibleCount += 1;
                }
            });

            if (emptyNotice) {
                emptyNotice.classList.toggle("d-none", visibleCount > 0 || rows.length === 0);
            }
        });
    });

    // 6. Populate quick-update modal in Admin Manage Complaints page
    const quickUpdateModal = document.getElementById("quickUpdateModal");
    if (quickUpdateModal) {
        quickUpdateModal.addEventListener("show.bs.modal", function (event) {
            const triggerBtn = event.relatedTarget;
            if (!triggerBtn) {
                return;
            }
            const updateUrl = triggerBtn.getAttribute("data-update-url");
            const complaintId = triggerBtn.getAttribute("data-complaint-id");
            const complaintTitle = triggerBtn.getAttribute("data-complaint-title");
            const currentStatus = triggerBtn.getAttribute("data-complaint-status");
            const currentResponse = triggerBtn.getAttribute("data-complaint-response") || "";

            const form = document.getElementById("quickUpdateForm");
            const modalTitle = document.getElementById("quickUpdateModalLabel");
            const complaintTitleEl = document.getElementById("modalComplaintTitle");
            const statusSelect = document.getElementById("modalStatus");
            const responseInput = document.getElementById("modalAdminResponse");

            if (form && updateUrl) {
                form.action = updateUrl;
            }
            if (modalTitle) {
                modalTitle.textContent = "Update Complaint #" + complaintId;
            }
            if (complaintTitleEl) {
                complaintTitleEl.textContent = complaintTitle;
            }
            if (statusSelect && currentStatus) {
                statusSelect.value = currentStatus;
            }
            if (responseInput) {
                responseInput.value = currentResponse;
            }
        });
    }
});
