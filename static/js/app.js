
document.addEventListener("DOMContentLoaded", function () {

    /* =========================================
       FLEXIMEALS+ | COMPLETE JAVASCRIPT
    ========================================= */


    /* ---------- API URL ---------- */

    const API = "";


    /* ---------- HTML ELEMENTS ---------- */

    const activatePlan = document.getElementById("activatePlan");

    const walletCredits = document.getElementById("walletCredits");
    const walletProgress = document.getElementById("walletProgress");
    const walletStatus = document.getElementById("walletStatus");
    const walletPlan = document.getElementById("walletPlan");
    const walletPreference = document.getElementById("walletPreference");

    const planMessage = document.getElementById("planMessage");
    const walletMessage = document.getElementById("walletMessage");
    const mealMessage = document.getElementById("mealMessage");
    const bookingMessage = document.getElementById("bookingMessage");

    const mealButtons = document.querySelectorAll(".meal-select-btn");

    const selectedMealName = document.getElementById("selectedMealName");
    const selectedMealType = document.getElementById("selectedMealType");

    const pickupTime = document.getElementById("pickupTime");
    const confirmBooking = document.getElementById("confirmBooking");

    const bookingConfirmation = document.getElementById("bookingConfirmation");

    const confirmationId = document.getElementById("confirmationId");
    const confirmationMeal = document.getElementById("confirmationMeal");
    const confirmationTime = document.getElementById("confirmationTime");

    const newBooking = document.getElementById("newBooking");
    const skipBooking = document.getElementById("skipBooking");
    const swapBooking = document.getElementById("swapBooking");

    const swapBox = document.getElementById("swapBox");
    const swapMeal = document.getElementById("swapMeal");
    const confirmSwap = document.getElementById("confirmSwap");

    const menuToggle = document.getElementById("menuToggle");
    const navLinks = document.querySelector(".nav-links");


    /* ---------- APPLICATION STATE ---------- */

    let selectedMeal = null;
    let selectedMealTypeValue = null;
    let currentBooking = null;
    let currentSubscription = null;


    /* ---------- HELPER: SHOW MESSAGE ---------- */

    function showMessage(element, message, type) {

        if (!element) {
            return;
        }

        element.textContent = message;
        element.className = "message-box " + type;

    }


    /* ---------- HELPER: CLEAR MESSAGE ---------- */

    function clearMessage(element) {

        if (!element) {
            return;
        }

        element.textContent = "";
        element.className = "message-box";

    }


    /* ---------- HELPER: API REQUEST ---------- */

    async function apiRequest(endpoint, method = "GET", data = null) {

        const options = {
            method: method,
            headers: {
                "Content-Type": "application/json"
            }
        };

        if (data !== null) {
            options.body = JSON.stringify(data);
        }

        const response = await fetch(API + endpoint, options);

        let result;

        try {
            result = await response.json();
        } catch (error) {
            throw new Error("Invalid server response.");
        }

        if (!response.ok || result.success === false) {
            throw new Error(result.message || "Something went wrong.");
        }

        return result;

    }


    /* ---------- HELPER: BUTTON LOADING ---------- */

    function setButtonLoading(button, loading, originalText) {

        if (!button) {
            return;
        }

        button.disabled = loading;

        if (loading) {
            button.dataset.originalText = button.innerHTML;
            button.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Please wait...';
        } else {
            button.innerHTML = button.dataset.originalText || originalText;
        }

    }


    /* ---------- UPDATE WALLET ---------- */

    function updateWallet(subscription) {

        currentSubscription = subscription;

        if (!subscription) {

            walletPlan.textContent = "No active plan";
            walletCredits.innerHTML = '0 <small>/ 5</small>';
            walletPreference.textContent = "Not selected";

            walletStatus.textContent = "Not activated";
            walletStatus.classList.remove("active");

            walletProgress.style.width = "0%";

            return;
        }

        const total = subscription.total_credits;
        const remaining = subscription.remaining_credits;

        const used = total - remaining;

        const progress = total > 0
            ? (used / total) * 100
            : 0;

        walletPlan.textContent = subscription.plan_name;

        walletCredits.innerHTML =
            remaining + ' <small>/ ' + total + '</small>';

        walletPreference.textContent = subscription.preference;

        walletStatus.textContent = subscription.status;
        walletStatus.classList.add("active");

        walletProgress.style.width = progress + "%";

    }


    /* ---------- UPDATE MEAL BUTTONS ---------- */

    function updateMealButtons() {

        mealButtons.forEach(function (button) {

            const mealCard = button.closest(".meal-card");

            const mealName = button.dataset.meal;
            const mealType = button.dataset.type;

            const isSelected =
                selectedMeal === mealName &&
                selectedMealTypeValue === mealType;

            if (mealCard) {
                mealCard.classList.toggle("selected", isSelected);
            }

            button.classList.toggle("selected-btn", isSelected);

            button.textContent = isSelected
                ? "Selected"
                : "Select Meal";

            const preference = currentSubscription
                ? currentSubscription.preference
                : null;

            let allowed = true;

            if (preference === "Veg" && mealType !== "Veg") {
                allowed = false;
            }

            if (preference === "Non-Veg" && mealType !== "Non-Veg") {
                allowed = false;
            }

            if (!currentSubscription || !allowed || currentBooking) {
                button.disabled = true;
            } else {
                button.disabled = false;
            }

        });

    }


    /* ---------- UPDATE BOOKING UI ---------- */

    function updateBookingUI(booking) {

        currentBooking = booking;

        if (!booking) {

            bookingConfirmation.classList.remove("show");

            confirmBooking.disabled = false;

            skipBooking.disabled = false;
            swapBooking.disabled = false;

            if (selectedMeal) {
                selectedMealName.textContent = selectedMeal;
                selectedMealType.textContent =
                    selectedMealTypeValue + " meal selected";
            }

            updateMealButtons();

            return;
        }

        selectedMeal = booking.meal_name;
        selectedMealTypeValue = booking.meal_type;

        selectedMealName.textContent = booking.meal_name;
        selectedMealType.textContent =
            booking.meal_type + " meal selected";

        confirmationId.textContent = booking.booking_id;
        confirmationMeal.textContent = booking.meal_name;
        confirmationTime.textContent = booking.pickup_time;

        pickupTime.value = booking.pickup_time;

        bookingConfirmation.classList.add("show");

        confirmBooking.disabled = true;

        skipBooking.disabled = false;
        swapBooking.disabled = false;

        updateMealButtons();

    }


    /* ---------- LOAD DASHBOARD ---------- */

    async function loadDashboard() {

        try {

            const result = await apiRequest("/api/dashboard");

            updateWallet(result.subscription);

            updateBookingUI(result.booking);

            clearMessage(walletMessage);

            if (result.subscription) {
                activatePlan.disabled = true;
                activatePlan.textContent = "Plan Activated";
            } else {
                activatePlan.disabled = false;
                activatePlan.innerHTML =
                    'Activate Demo Plan <i class="fa-solid fa-arrow-right"></i>';
            }

            updateMealButtons();

        } catch (error) {

            showMessage(
                walletMessage,
                error.message,
                "error"
            );

        }

    }


    /* ---------- ACTIVATE PLAN ---------- */

    activatePlan.addEventListener("click", async function () {

        clearMessage(planMessage);

        const preferenceInput =
            document.querySelector('input[name="preference"]:checked');

        const preference = preferenceInput
            ? preferenceInput.value
            : "Both";

        setButtonLoading(
            activatePlan,
            true,
            "Activate Demo Plan"
        );

        try {

            const result = await apiRequest(
                "/api/activate-plan",
                "POST",
                {
                    preference: preference
                }
            );

            updateWallet(result.subscription);

            showMessage(
                planMessage,
                result.message,
                "success"
            );

            activatePlan.disabled = true;
            activatePlan.textContent = "Plan Activated";

            clearMessage(walletMessage);

            updateMealButtons();

        } catch (error) {

            showMessage(
                planMessage,
                error.message,
                "error"
            );

            activatePlan.disabled = false;

        } finally {

            if (currentSubscription) {
                activatePlan.disabled = true;
                activatePlan.textContent = "Plan Activated";
            } else {
                activatePlan.disabled = false;
                activatePlan.innerHTML =
                    'Activate Demo Plan <i class="fa-solid fa-arrow-right"></i>';
            }

        }

    });


    /* ---------- SELECT MEAL ---------- */

    mealButtons.forEach(function (button) {

        button.addEventListener("click", function () {

            clearMessage(mealMessage);
            clearMessage(bookingMessage);

            if (!currentSubscription) {

                showMessage(
                    mealMessage,
                    "Please activate your meal plan first.",
                    "error"
                );

                return;
            }

            if (currentBooking) {

                showMessage(
                    mealMessage,
                    "You already have an active booking. Skip or swap it first.",
                    "error"
                );

                return;
            }

            selectedMeal = button.dataset.meal;
            selectedMealTypeValue = button.dataset.type;

            selectedMealName.textContent = selectedMeal;

            selectedMealType.textContent =
                selectedMealTypeValue + " meal selected";

            updateMealButtons();

            showMessage(
                mealMessage,
                selectedMeal + " selected successfully!",
                "success"
            );

            document.getElementById("queueless").scrollIntoView({
                behavior: "smooth"
            });

        });

    });


    /* ---------- CONFIRM BOOKING ---------- */

    confirmBooking.addEventListener("click", async function () {

        clearMessage(bookingMessage);

        if (!currentSubscription) {

            showMessage(
                bookingMessage,
                "Please activate your meal plan first.",
                "error"
            );

            return;
        }

        if (!selectedMeal || !selectedMealTypeValue) {

            showMessage(
                bookingMessage,
                "Please select a meal first.",
                "error"
            );

            return;
        }

        if (!pickupTime.value) {

            showMessage(
                bookingMessage,
                "Please select a pickup time slot.",
                "error"
            );

            return;
        }

        if (currentBooking) {

            showMessage(
                bookingMessage,
                "You already have an active booking.",
                "error"
            );

            return;
        }

        setButtonLoading(
            confirmBooking,
            true,
            "Confirm Pickup"
        );

        try {

            const result = await apiRequest(
                "/api/book",
                "POST",
                {
                    meal_name: selectedMeal,
                    meal_type: selectedMealTypeValue,
                    pickup_time: pickupTime.value
                }
            );

            updateBookingUI(result.booking);

            showMessage(
                bookingMessage,
                result.message,
                "success"
            );

            clearMessage(mealMessage);

            await loadDashboard();

        } catch (error) {

            showMessage(
                bookingMessage,
                error.message,
                "error"
            );

        } finally {

            if (currentBooking) {
                confirmBooking.disabled = true;
                confirmBooking.innerHTML =
                    'Pickup Confirmed <i class="fa-solid fa-check"></i>';
            } else {
                confirmBooking.disabled = false;
                confirmBooking.innerHTML =
                    'Confirm Pickup <i class="fa-solid fa-arrow-right"></i>';
            }

        }

    });


    /* ---------- NEW BOOKING ---------- */

    newBooking.addEventListener("click", function () {

        if (currentBooking) {

            showMessage(
                bookingMessage,
                "Skip your current booking before creating another booking.",
                "error"
            );

            return;
        }

        bookingConfirmation.classList.remove("show");

        selectedMeal = null;
        selectedMealTypeValue = null;

        selectedMealName.textContent = "No meal selected";
        selectedMealType.textContent =
            "Choose a meal from the menu above.";

        pickupTime.value = "";

        confirmBooking.disabled = false;
        confirmBooking.innerHTML =
            'Confirm Pickup <i class="fa-solid fa-arrow-right"></i>';

        clearMessage(bookingMessage);

        updateMealButtons();

        document.getElementById("meals").scrollIntoView({
            behavior: "smooth"
        });

    });


    /* ---------- SKIP BOOKING ---------- */

    skipBooking.addEventListener("click", async function () {

        clearMessage(bookingMessage);

        if (!currentBooking) {

            showMessage(
                bookingMessage,
                "There is no active booking to skip.",
                "error"
            );

            return;
        }

        const confirmed = window.confirm(
            "Are you sure you want to skip this booking?"
        );

        if (!confirmed) {
            return;
        }

        setButtonLoading(
            skipBooking,
            true,
            "Skip booking"
        );

        try {

            const result = await apiRequest(
                "/api/skip",
                "POST",
                {
                    booking_id: currentBooking.booking_id
                }
            );

            currentBooking = null;

            bookingConfirmation.classList.remove("show");

            selectedMeal = null;
            selectedMealTypeValue = null;

            selectedMealName.textContent = "No meal selected";
            selectedMealType.textContent =
                "Choose a meal from the menu above.";

            pickupTime.value = "";

            showMessage(
                bookingMessage,
                result.message,
                "success"
            );

            await loadDashboard();

        } catch (error) {

            showMessage(
                bookingMessage,
                error.message,
                "error"
            );

        } finally {

            skipBooking.disabled = false;
            skipBooking.innerHTML =
                '<i class="fa-solid fa-forward"></i> Skip booking';

        }

    });


    /* ---------- OPEN SWAP BOX ---------- */

    swapBooking.addEventListener("click", function () {

        clearMessage(bookingMessage);

        if (!currentBooking) {

            showMessage(
                bookingMessage,
                "Please create a booking before swapping a meal.",
                "error"
            );

            return;
        }

        swapBox.classList.toggle("show");

    });


    /* ---------- FILTER SWAP OPTIONS ---------- */

    function filterSwapOptions() {

        const preference = currentSubscription
            ? currentSubscription.preference
            : "Both";

        Array.from(swapMeal.options).forEach(function (option, index) {

            if (index === 0) {
                option.hidden = false;
                return;
            }

            const parts = option.value.split("|");
            const type = parts[1];

            if (preference === "Veg") {
                option.hidden = type !== "Veg";
            } else if (preference === "Non-Veg") {
                option.hidden = type !== "Non-Veg";
            } else {
                option.hidden = false;
            }

        });

        swapMeal.value = "";

    }


    /* ---------- CONFIRM SWAP ---------- */

    confirmSwap.addEventListener("click", async function () {

        clearMessage(bookingMessage);

        if (!currentBooking) {

            showMessage(
                bookingMessage,
                "No active booking found.",
                "error"
            );

            return;
        }

        if (!swapMeal.value) {

            showMessage(
                bookingMessage,
                "Please select a replacement meal.",
                "error"
            );

            return;
        }

        const parts = swapMeal.value.split("|");

        const newMealName = parts[0];
        const newMealType = parts[1];

        setButtonLoading(
            confirmSwap,
            true,
            "Confirm Swap"
        );

        try {

            const result = await apiRequest(
                "/api/swap",
                "POST",
                {
                    booking_id: currentBooking.booking_id,
                    meal_name: newMealName,
                    meal_type: newMealType
                }
            );

            updateBookingUI(result.booking);

            swapBox.classList.remove("show");

            showMessage(
                bookingMessage,
                result.message,
                "success"
            );

            await loadDashboard();

        } catch (error) {

            showMessage(
                bookingMessage,
                error.message,
                "error"
            );

        } finally {

            confirmSwap.disabled = false;
            confirmSwap.innerHTML = "Confirm Swap";

        }

    });


    /* ---------- MOBILE NAVIGATION ---------- */

    if (menuToggle && navLinks) {

        menuToggle.addEventListener("click", function () {

            navLinks.classList.toggle("open");

            const icon = menuToggle.querySelector("i");

            if (navLinks.classList.contains("open")) {
                icon.className = "fa-solid fa-xmark";
            } else {
                icon.className = "fa-solid fa-bars";
            }

        });


        navLinks.querySelectorAll("a").forEach(function (link) {

            link.addEventListener("click", function () {

                navLinks.classList.remove("open");

                const icon = menuToggle.querySelector("i");

                icon.className = "fa-solid fa-bars";

            });

        });

    }


    /* ---------- INITIAL LOAD ---------- */

    async function initializeApp() {

        bookingConfirmation.classList.remove("show");

        swapBox.classList.remove("show");

        await loadDashboard();

        filterSwapOptions();

    }


    initializeApp();


});
