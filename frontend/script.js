/* =========================================================
   SECUREX FRONTEND JAVASCRIPT
   REAL FASTAPI BACKEND CONNECTION
========================================================= */


/* =========================================================
   DOM ELEMENTS
========================================================= */

const splashScreen =
    document.getElementById("splashScreen");

const loginScreen =
    document.getElementById("loginScreen");

const app =
    document.getElementById("app");

const loginForm =
    document.getElementById("loginForm");

const emailInput =
    document.getElementById("email");

const passwordInput =
    document.getElementById("password");

const rememberMe =
    document.getElementById("rememberMe");

const loginMessage =
    document.getElementById("loginMessage");

const togglePassword =
    document.getElementById("togglePassword");

const menuButton =
    document.getElementById("menuButton");

const closeMenu =
    document.getElementById("closeMenu");

const sideMenu =
    document.getElementById("sideMenu");

const menuOverlay =
    document.getElementById("menuOverlay");

const profileButton =
    document.getElementById("profileButton");

const profilePopup =
    document.getElementById("profilePopup");

const profileEmail =
    document.getElementById("profileEmail");

const logoutButton =
    document.getElementById("logoutButton");

const popupLogout =
    document.getElementById("popupLogout");

const toast =
    document.getElementById("toast");

const toastMessage =
    document.getElementById("toastMessage");

const toastIcon =
    document.getElementById("toastIcon");


/* =========================================================
   API CONFIGURATION
========================================================= */

const _isLocalHost =
    window.location.protocol === "file:" ||
    window.location.hostname === "127.0.0.1" ||
    window.location.hostname === "localhost";

const API_BASE_URL =
    _isLocalHost
        ? "http://127.0.0.1:8000"
        : (window.SECUREX_API_BASE_URL || "https://securex-backend.onrender.com");

const CURRENT_USER_KEY =
    "securexCurrentUser";

const ACCESS_TOKEN_KEY =
    "securexAccessToken";

const REMEMBERED_EMAIL_KEY =
    "securexRememberedEmail";

const HISTORY_KEY =
    "securexHistory";

const AWARENESS_NOTIFICATIONS_KEY =
    "securexAwarenessNotifications";

const LOCAL_HISTORY_KEY =
    "securexLocalHistory";


/* =========================================================
   TOKEN HELPERS
========================================================= */

function getAccessToken() {

    return localStorage.getItem(
        ACCESS_TOKEN_KEY
    );

}


function saveAccessToken(token) {

    if (token) {

        localStorage.setItem(
            ACCESS_TOKEN_KEY,
            token
        );

    }

}


function clearAccessToken() {

    localStorage.removeItem(
        ACCESS_TOKEN_KEY
    );

}


/* =========================================================
   UI HELPERS
========================================================= */

function hideElement(element) {

    if (element) {
        element.classList.add("hidden");
    }

}


function showElement(element) {

    if (element) {
        element.classList.remove("hidden");
    }

}


/* =========================================================
   SHOW LOGIN
========================================================= */

function showLoginPage(
    message = "",
    messageType = "success"
) {

    hideElement(app);

    showElement(loginScreen);


    if (profilePopup) {

        profilePopup.classList.add(
            "hidden"
        );

    }


    closeSideMenu();


    if (passwordInput) {

        passwordInput.value = "";

    }


    if (profileEmail) {

        profileEmail.textContent = "";

    }


    if (message) {

        showLoginMessage(
            message,
            messageType
        );

    }

}


/* =========================================================
   SHOW APPLICATION
========================================================= */

function showApp(userEmail) {

    hideElement(loginScreen);

    showElement(app);


    if (profileEmail) {

        profileEmail.textContent =
            userEmail;

    }


    if (loginMessage) {

        loginMessage.textContent = "";

        loginMessage.className =
            "login-message";

    }
    refreshAwarenessHome();
}


/* =========================================================
   CHECK LOGIN STATE
========================================================= */

function checkLoginState() {

    const currentUser =
        localStorage.getItem(
            CURRENT_USER_KEY
        );

    const token =
        getAccessToken();


    if (
        currentUser &&
        currentUser.trim() !== "" &&
        token
    ) {

        showApp(
            currentUser
        );

    } else {

        localStorage.removeItem(
            CURRENT_USER_KEY
        );

        clearAccessToken();

        showLoginPage();

    }

}


/* =========================================================
   SPLASH SCREEN
========================================================= */

window.addEventListener(
    "load",
    () => {

        setTimeout(
            () => {

                if (splashScreen) {

                    splashScreen.classList.add(
                        "hidden"
                    );

                }

                loadRememberedEmail();

                checkLoginState();

            },
            1800
        );

    }
);


/* =========================================================
   REMEMBERED EMAIL
========================================================= */

function loadRememberedEmail() {

    const savedEmail =
        localStorage.getItem(
            REMEMBERED_EMAIL_KEY
        );


    if (
        savedEmail &&
        emailInput
    ) {

        emailInput.value =
            savedEmail;


        if (rememberMe) {

            rememberMe.checked =
                true;

        }

    }

}


/* =========================================================
   PASSWORD SHOW / HIDE
========================================================= */

if (togglePassword) {

    togglePassword.addEventListener(
        "click",
        () => {

            if (!passwordInput) {
                return;
            }


            if (
                passwordInput.type ===
                "password"
            ) {

                passwordInput.type =
                    "text";

                togglePassword.textContent =
                    "◉";

                togglePassword.style.color =
                    "var(--primary)";

            } else {

                passwordInput.type =
                    "password";

                togglePassword.textContent =
                    "◉";

                togglePassword.style.color =
                    "var(--muted)";

            }

        }
    );

}


/* =========================================================
   LOGIN
========================================================= */

if (loginForm) {

    loginForm.addEventListener(
        "submit",
        async (event) => {

            event.preventDefault();


            const email =
                emailInput
                    ? emailInput.value.trim()
                    : "";


            const password =
                passwordInput
                    ? passwordInput.value
                    : "";


            if (!email || !password) {

                showLoginMessage(
                    "Please enter your email and password.",
                    "error"
                );

                return;

            }


            const loginButton =
                loginForm.querySelector(
                    'button[type="submit"]'
                );


            showLoginMessage(
                "Authenticating securely...",
                "success"
            );


            if (loginButton) {

                loginButton.disabled =
                    true;

                loginButton.textContent =
                    "Authenticating...";

            }


            try {

                const response =
                    await fetch(
                        `${API_BASE_URL}/auth/login`,
                        {
                            method: "POST",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            body: JSON.stringify({

                                email:
                                    email,

                                password:
                                    password

                            })

                        }
                    );


                const data =
                    await response.json();


                if (!response.ok) {

                    throw new Error(
                        data.detail ||
                        "Invalid email or password."
                    );

                }


                if (
                    !data.access_token
                ) {

                    throw new Error(
                        "Login succeeded but no access token was returned."
                    );

                }


                saveAccessToken(
                    data.access_token
                );


                if (
                    rememberMe &&
                    rememberMe.checked
                ) {

                    localStorage.setItem(
                        REMEMBERED_EMAIL_KEY,
                        email
                    );

                } else {

                    localStorage.removeItem(
                        REMEMBERED_EMAIL_KEY
                    );

                }


                localStorage.setItem(
                    CURRENT_USER_KEY,
                    email
                );


                if (passwordInput) {

                    passwordInput.value = "";

                }


                showApp(
                    email
                );


                showToast(
                    "Secure login successful.",
                    "✓"
                );

            }

            catch (error) {

                console.error(
                    "SecureX Login Error:",
                    error
                );


                showLoginMessage(
                    error.message ||
                    "Unable to connect to SecureX.",
                    "error"
                );

            }

            finally {

                if (loginButton) {

                    loginButton.disabled =
                        false;

                    loginButton.textContent =
                        "Enter SecureX";

                }

            }

        }
    );

}


/* =========================================================
   LOGOUT
========================================================= */

function logoutUser() {

    console.log(
        "SecureX: Logout initiated."
    );


    localStorage.removeItem(
        CURRENT_USER_KEY
    );

    clearAccessToken();


    sessionStorage.removeItem(
        CURRENT_USER_KEY
    );

    sessionStorage.removeItem(
        "securexUser"
    );


    if (passwordInput) {

        passwordInput.value = "";

    }


    if (profilePopup) {

        profilePopup.classList.add(
            "hidden"
        );

    }


    closeSideMenu();


    if (profileEmail) {

        profileEmail.textContent = "";

    }


    hideElement(app);

    showElement(loginScreen);


    showLoginMessage(
        "You have been securely logged out.",
        "success"
    );


    console.log(
        "SecureX: User successfully logged out."
    );

}


if (logoutButton) {

    logoutButton.addEventListener(
        "click",
        (event) => {

            event.preventDefault();
            event.stopPropagation();

            logoutUser();

        }
    );

}


if (popupLogout) {

    popupLogout.addEventListener(
        "click",
        (event) => {

            event.preventDefault();
            event.stopPropagation();

            logoutUser();

        }
    );

}


/* =========================================================
   PROFILE
========================================================= */

if (profileButton) {

    profileButton.addEventListener(
        "click",
        (event) => {

            event.stopPropagation();


            if (profilePopup) {

                profilePopup.classList.toggle(
                    "hidden"
                );

            }

        }
    );

}


document.addEventListener(
    "click",
    (event) => {

        if (
            profilePopup &&
            profileButton &&
            !profilePopup.contains(
                event.target
            ) &&
            !profileButton.contains(
                event.target
            )
        ) {

            profilePopup.classList.add(
                "hidden"
            );

        }

    }
);


/* =========================================================
   MENU
========================================================= */

if (menuButton) {

    menuButton.addEventListener(
        "click",
        openMenu
    );

}


if (closeMenu) {

    closeMenu.addEventListener(
        "click",
        closeSideMenu
    );

}


if (menuOverlay) {

    menuOverlay.addEventListener(
        "click",
        closeSideMenu
    );

}


function openMenu() {

    if (sideMenu) {

        sideMenu.classList.add(
            "open"
        );

    }


    if (menuOverlay) {

        menuOverlay.classList.add(
            "open"
        );

    }

}


function closeSideMenu() {

    if (sideMenu) {

        sideMenu.classList.remove(
            "open"
        );

    }


    if (menuOverlay) {

        menuOverlay.classList.remove(
            "open"
        );

    }

}


/* =========================================================
   PAGE NAVIGATION
========================================================= */

const menuItems =
    document.querySelectorAll(
        ".menu-item"
    );


const pages =
    document.querySelectorAll(
        ".page"
    );


menuItems.forEach(
    item => {

        item.addEventListener(
            "click",
            () => {

                navigateTo(
                    item.dataset.page
                );

                closeSideMenu();

            }
        );

    }
);


const pageTargetButtons =
    document.querySelectorAll(
        "[data-page-target]"
    );


pageTargetButtons.forEach(
    button => {

        button.addEventListener(
            "click",
            () => {

                navigateTo(
                    button.dataset.pageTarget
                );

            }
        );

    }
);


function navigateTo(pageName) {

    pages.forEach(
        page => {

            page.classList.remove(
                "active-page"
            );

        }
    );


    const target =
        document.getElementById(
            pageName + "Page"
        );


    if (target) {

        target.classList.add(
            "active-page"
        );

    }


    menuItems.forEach(
        item => {

            item.classList.toggle(
                "active",
                item.dataset.page ===
                    pageName
            );

        }
    );


    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });


    /*
     * Load real awareness data whenever
     * the Awareness page is opened.
     */

    if (
        pageName ===
        "awareness"
    ) {

        loadAwarenessPage();

    }

}


/* =========================================================
   INPUT TYPE
========================================================= */

const inputTabs =
    document.querySelectorAll(
        ".input-tab"
    );


const analysisInput =
    document.getElementById(
        "analysisInput"
    );


const textInputArea =
    document.getElementById(
        "textInputArea"
    );


const screenshotInputArea =
    document.getElementById(
        "screenshotInputArea"
    );


const screenshotInput =
    document.getElementById(
        "screenshotInput"
    );


let currentInputType =
    "message";


inputTabs.forEach(
    tab => {

        tab.addEventListener(
            "click",
            () => {

                inputTabs.forEach(
                    item => {

                        item.classList.remove(
                            "active"
                        );

                    }
                );


                tab.classList.add(
                    "active"
                );


                currentInputType =
                    tab.dataset.inputType;


                if (
                    currentInputType ===
                    "screenshot"
                ) {

                    if (textInputArea) {

                        textInputArea.classList.add(
                            "hidden"
                        );

                    }


                    if (screenshotInputArea) {

                        screenshotInputArea.classList.remove(
                            "hidden"
                        );

                    }

                }

                else {

                    if (screenshotInputArea) {

                        screenshotInputArea.classList.add(
                            "hidden"
                        );

                    }


                    if (textInputArea) {

                        textInputArea.classList.remove(
                            "hidden"
                        );

                    }


                    updatePlaceholder();

                }

            }
        );

    }
);


function updatePlaceholder() {

    if (!analysisInput) {
        return;
    }


    const placeholders = {

        message:
            "Paste the suspicious message here...",

        url:
            "Paste the suspicious URL here...",

        email:
            "Paste the suspicious email content here..."

    };


    analysisInput.placeholder =
        placeholders[
            currentInputType
        ] ||
        placeholders.message;

}


/* =========================================================
   FRONTEND PRIVACY PREVIEW
========================================================= */

/*
 * This is only a UI preview.
 *
 * The backend privacy_engine.py remains authoritative.
 */

function maskSensitiveData(text) {

    if (!text) {
        return "";
    }


    let masked =
        text;


    /* OTP */

    masked =
        masked.replace(
            /\b(?:OTP|one[- ]time password|verification code|security code)\s*(?:is|:|-)?\s*\d{4,8}\b/gi,
            "[REDACTED:OTP]"
        );


    /* Email */

    masked =
        masked.replace(
            /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,
            "[REDACTED:EMAIL]"
        );


    /* Indian phone */

    masked =
        masked.replace(
            /(?:\+91[\s-]?)?[6-9]\d{9}\b/g,
            "[REDACTED:PHONE]"
        );


    /* Aadhaar-like */

    masked =
        masked.replace(
            /\b\d{4}[\s-]\d{4}[\s-]\d{4}\b/g,
            "[REDACTED:AADHAAR]"
        );


    /* Card-like */

    masked =
        masked.replace(
            /\b(?:\d{4}[\s-]?){3}\d{4}\b/g,
            "[REDACTED:CARD]"
        );


    return masked;

}


/* =========================================================
   ANALYSIS
========================================================= */

const analyzeButton =
    document.getElementById(
        "analyzeButton"
    );


const analysisResult =
    document.getElementById(
        "analysisResult"
    );


if (analyzeButton) {

    analyzeButton.addEventListener(
        "click",
        async () => {

            const originalText =
                analysisInput
                    ? analysisInput.value.trim()
                    : "";


            /* ------------------------------------------------
               VALIDATION
            ------------------------------------------------ */

            if (
                currentInputType !==
                    "screenshot" &&
                !originalText
            ) {

                showToast(
                    "Please enter something to analyze.",
                    "!"
                );

                return;

            }


            /* ------------------------------------------------
               SCREENSHOT
            ------------------------------------------------ */

            if (
                currentInputType ===
                "screenshot"
            ) {

                showToast(
                    "Screenshot analysis will be connected next.",
                    "!"
                );

                return;

            }


            /* ------------------------------------------------
               AUTHENTICATION
            ------------------------------------------------ */

            const token =
                getAccessToken();


            if (!token) {

                showLoginPage(
                    "Please login to continue.",
                    "error"
                );

                return;

            }


            /* ------------------------------------------------
               BUTTON STATE
            ------------------------------------------------ */

            analyzeButton.disabled =
                true;


            analyzeButton.innerHTML =
                "🛡 Protecting & Analyzing...";


            try {

                /* --------------------------------------------
                   FRONTEND PRIVACY PREVIEW
                -------------------------------------------- */

                const maskedPreview =
                    maskSensitiveData(
                        originalText
                    );


                const privacyCount =
                    countMaskingActions(
                        originalText,
                        maskedPreview
                    );


                const privacyActions =
                    document.getElementById(
                        "privacyActions"
                    );


                if (privacyActions) {

                    privacyActions.textContent =
                        String(
                            Number(
                                privacyActions.textContent ||
                                0
                            ) +
                            privacyCount
                        );

                }


                /* --------------------------------------------
                   SEND ORIGINAL TO BACKEND
                -------------------------------------------- */

                const response =
                    await fetch(
                        `${API_BASE_URL}/analysis/analyze`,
                        {
                            method: "POST",

                            headers: {

                                "Content-Type":
                                    "application/json",

                                "Authorization":
                                    `Bearer ${token}`

                            },

                            body:
                                JSON.stringify({

                                    content:
                                        originalText,

                                    input_type:
                                        currentInputType

                                })

                        }
                    );


                const data =
                    await response.json();


                /* --------------------------------------------
                   AUTH FAILURE
                -------------------------------------------- */

                if (
                    response.status ===
                    401
                ) {

                    clearAccessToken();

                    localStorage.removeItem(
                        CURRENT_USER_KEY
                    );


                    showLoginPage(
                        "Your session has expired. Please login again.",
                        "error"
                    );


                    return;

                }


                /* --------------------------------------------
                   BACKEND ERROR
                -------------------------------------------- */

                if (!response.ok) {

                    throw new Error(
                        data.detail ||
                        "Analysis failed."
                    );

                }


                /* --------------------------------------------
                   API RESULT
                -------------------------------------------- */

                const result = {

                    score:
                        Number(
                            data.risk_score ||
                            0
                        ),

                    category:
                        data.risk_level ||
                        "LOW",

                    threatType:
                        data.threat_type ||
                        "No Major Threat Detected",

                    confidence:
                        Number(
                            data.confidence ||
                            0
                        ),

                    explanation:
                        Array.isArray(
                            data.reasons
                        )
                            ? data.reasons
                            : (
                                Array.isArray(
                                    data.indicators
                                )
                                    ? data.indicators
                                    : [
                                        "Analysis completed by SecureX."
                                    ]
                            ),

                    actions:
                        data.recommended_action
                            ? [
                                data.recommended_action
                            ]
                            : [
                                "Continue to use normal security precautions."
                            ]

                };


                /* --------------------------------------------
                   DISPLAY
                -------------------------------------------- */

                displayAnalysisResult(
                    result,
                    data.masked_content ||
                    maskedPreview
                );


                /* --------------------------------------------
                   SAVE LOCAL DISPLAY HISTORY
                -------------------------------------------- */

                saveHistory(
                    result,
                    currentInputType
                );


                /* --------------------------------------------
                   DASHBOARD STATS
                -------------------------------------------- */

                const threatsChecked =
                    document.getElementById(
                        "threatsChecked"
                    );


                if (threatsChecked) {

                    threatsChecked.textContent =
                        String(
                            Number(
                                threatsChecked.textContent ||
                                0
                            ) +
                            1
                        );

                }


                if (
                    result.score >=
                    60
                ) {

                    const highRisks =
                        document.getElementById(
                            "highRisks"
                        );


                    if (highRisks) {

                        highRisks.textContent =
                            String(
                                Number(
                                    highRisks.textContent ||
                                    0
                                ) +
                                1
                            );

                    }

                }


                /* --------------------------------------------
                   COMMUNITY AWARENESS
                -------------------------------------------- */

                if (
                    data.awareness_updated
                ) {

                    showToast(
                        "Critical threat detected. Community awareness updated.",
                        "!"
                    );


                    /*
                     * Refresh the home awareness section.
                     */

                    refreshAwarenessHome();


                    /*
                     * Also refresh the full awareness page
                     * if it is currently visible.
                     */

                    const awarenessPage =
                        document.getElementById(
                            "awarenessPage"
                        );


                    if (
                        awarenessPage &&
                        awarenessPage.classList.contains(
                            "active-page"
                        )
                    ) {

                        loadAwarenessPage();

                    }

                }

            }

            catch (error) {

                console.error(
                    "SecureX Analysis Error:",
                    error
                );


                showToast(
                    error.message ||
                    "Unable to connect to SecureX analysis server.",
                    "!"
                );

            }

            finally {

                analyzeButton.disabled =
                    false;


                analyzeButton.innerHTML =
                    "🛡 Analyze Securely";

            }

        }
    );

}


/* =========================================================
   DISPLAY ANALYSIS RESULT
========================================================= */

function displayAnalysisResult(
    result,
    maskedText
) {

    if (!analysisResult) {
        return;
    }


    analysisResult.innerHTML = `

        <div class="result-content">

            <span class="eyebrow">
                ANALYSIS COMPLETE
            </span>


            <h2>
                Risk Assessment
            </h2>


            <div class="risk-score">

                <div
                    class="score-circle"
                    style="
                        border-color:
                        ${getRiskColor(
                            result.score
                        )};
                    "
                >

                    <strong>
                        ${result.score}%
                    </strong>

                </div>


                <div>

                    <div class="risk-level">

                        ${escapeHTML(
                            result.category
                        )}

                    </div>


                    <p class="risk-description">

                        ${escapeHTML(
                            result.threatType
                        )}

                    </p>


                    <small>

                        Confidence:
                        ${result.confidence}%

                    </small>

                </div>

            </div>


            <div class="result-section">

                <h3>
                    🔎 What SecureX detected
                </h3>


                <ul>

                    ${
                        result.explanation
                            .map(
                                item =>
                                    `<li>${escapeHTML(
                                        item
                                    )}</li>`
                            )
                            .join("")
                    }

                </ul>

            </div>


            <div class="result-section">

                <h3>
                    🛡 What you should do
                </h3>


                <ul>

                    ${
                        result.actions
                            .map(
                                item =>
                                    `<li>${escapeHTML(
                                        item
                                    )}</li>`
                            )
                            .join("")
                    }

                </ul>

            </div>


            <div class="masked-preview">

                <strong>
                    Privacy Gate Result
                </strong>

                <br><br>

                ${escapeHTML(
                    maskedText ||
                    "No sanitized content available."
                )}

            </div>


            ${
                result.score >= 80
                    ? `
                        <div class="result-action">

                            <strong>
                                ⚠ Community Awareness
                            </strong>

                            <p>
                                This result is critical and
                                has been eligible for anonymous
                                community awareness.
                            </p>

                        </div>
                    `
                    : ""
            }

        </div>

    `;


    if (
        result.score >= 80
    ) {

        showToast(
            "Critical threat detected.",
            "!"
        );

    }

    else if (
        result.score >= 60
    ) {

        showToast(
            "High-risk threat detected.",
            "!"
        );

    }

    else if (
        result.score >= 30
    ) {

        showToast(
            "Medium-risk content detected.",
            "!"
        );

    }

    else {

        showToast(
            "Analysis completed.",
            "✓"
        );

    }

}


/* =========================================================
   RISK COLOR
========================================================= */

function getRiskColor(score) {

    if (score >= 80) {

        return "#ff5c7a";

    }


    if (score >= 60) {

        return "#ff7a8f";

    }


    if (score >= 30) {

        return "#ffd166";

    }


    return "#35f2a0";

}


/* =========================================================
   LOCAL HISTORY
========================================================= */

function saveHistory(
    result,
    type
) {

    const history =
        JSON.parse(
            localStorage.getItem(
                HISTORY_KEY
            ) || "[]"
        );


    history.unshift({

        id:
            Date.now(),

        type:
            type,

        score:
            result.score,

        category:
            result.category,

        threatType:
            result.threatType,

        time:
            new Date().toLocaleString()

    });


    const limitedHistory =
        history.slice(
            0,
            30
        );


    localStorage.setItem(
        HISTORY_KEY,
        JSON.stringify(
            limitedHistory
        )
    );


    renderHistory();

}


/* =========================================================
   RENDER HISTORY
========================================================= */

function renderHistory() {

    const historyList =
        document.getElementById(
            "historyList"
        );


    if (!historyList) {
        return;
    }


    const history =
        JSON.parse(
            localStorage.getItem(
                HISTORY_KEY
            ) || "[]"
        );


    if (!history.length) {

        historyList.innerHTML = `

            <div class="empty-history">

                <div>▣</div>

                <h3>
                    No analysis yet
                </h3>

                <p>
                    Your completed analyses will appear here.
                </p>

            </div>

        `;

        return;

    }


    historyList.innerHTML =
        history
            .map(
                entry => {

                    const risk =
                        entry.score >= 80
                            ? "critical"
                            : entry.score >= 60
                                ? "high"
                                : entry.score >= 30
                                    ? "medium"
                                    : "safe";


                    return `

                        <div class="history-entry">

                            <span
                                class="
                                    history-risk
                                    ${risk}
                                "
                            ></span>


                            <div>

                                <strong>

                                    ${escapeHTML(
                                        entry.threatType
                                    )}

                                </strong>


                                <small>

                                    ${escapeHTML(
                                        entry.type
                                    )}

                                    •

                                    ${escapeHTML(
                                        entry.time
                                    )}

                                </small>

                            </div>


                            <span class="history-score">

                                ${entry.score}%

                            </span>

                        </div>

                    `;

                }
            )
            .join("");

}


renderHistory();


/* =========================================================
   CLEAR LOCAL HISTORY
========================================================= */

const clearHistoryButton =
    document.getElementById(
        "clearHistory"
    );


if (clearHistoryButton) {

    clearHistoryButton.addEventListener(
        "click",
        () => {

            localStorage.removeItem(
                HISTORY_KEY
            );


            renderHistory();


            showToast(
                "Local analysis history cleared.",
                "✓"
            );

        }
    );

}


/* =========================================================
   HOME AWARENESS
========================================================= */
function formatAwarenessChannels(item) {

    const channels = [
        ["Message", item.message_count],
        ["Email", item.email_count],
        ["URL", item.url_count],
        ["Screenshot", item.screenshot_count],
        ["Other", item.other_count]
    ];

    const activeChannels =
        channels.filter(
            ([, count]) =>
                Number(count || 0) > 0
        );


    if (!activeChannels.length) {

        return "No channel data";

    }


    return activeChannels
        .map(
            ([label, count]) =>
                `${label}: ${Number(count || 0)}`
        )
        .join(" • ");

}

async function refreshAwarenessHome() {

    const homeList =
        document.getElementById(
            "homeAwarenessList"
        );


    const awarenessCount =
        document.getElementById(
            "awarenessCount"
        );


    const awarenessUpdates =
        document.getElementById(
            "awarenessUpdates"
        );


    const token =
        getAccessToken();


    if (!token) {

        console.log(
            "SecureX: No login token found."
        );

        return;

    }


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/analysis/awareness`,
                {
                    method: "GET",

                    headers: {
                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"
                    }

                }
            );


        const data =
            await response.json();


        if (
            response.status ===
            401
        ) {

            clearAccessToken();


            localStorage.removeItem(
                CURRENT_USER_KEY
            );


            showLoginPage(
                "Your session has expired. Please login again.",
                "error"
            );


            return;

        }


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Unable to load community awareness."
            );

        }


        const awareness =
            Array.isArray(
                data.awareness
            )
                ? data.awareness
                : [];


        /*
         * Keep the awareness count.
         *
         * This updates the small number/badge,
         * but DOES NOT display the actual
         * awareness records on the Home page.
         */

        if (awarenessCount) {

            awarenessCount.textContent =
                String(
                    awareness.length
                );

        }


        if (awarenessUpdates) {

            awarenessUpdates.textContent =
                String(
                    awareness.length
                );

        }


        if (!homeList) {

            return;

        }


        /*
         * HOME PAGE:
         *
         * Do NOT show individual awareness
         * threats here.
         *
         * Detailed awareness information is
         * available only on the full Awareness page.
         */

        homeList.innerHTML = `

            <div class="no-awareness">

                <div class="no-awareness-icon">
                    🛡️
                </div>

                <h3>
                    Stay Informed
                </h3>

                <p>
                    Stay informed about emerging
                    cyber threats and learn how to
                    protect yourself.
                </p>

                <span>
                    ${
                        awareness.length > 0
                            ? `${awareness.length} awareness update${awareness.length === 1 ? "" : "s"} available.`
                            : "No critical awareness updates yet"
                    }
                </span>

            </div>

        `;

    }

    catch (error) {

        console.error(
            "SecureX Awareness Error:",
            error
        );


        if (homeList) {

            homeList.innerHTML = `

                <div class="no-awareness">

                    <div class="no-awareness-icon">
                        🛡️
                    </div>

                    <h3>
                        Cyber Security Awareness
                    </h3>

                    <p>
                        Stay informed about emerging
                        cyber threats and view awareness
                        updates.
                    </p>

                </div>

            `;

        }

    }

}


/* =========================================================
   LOAD FULL AWARENESS PAGE
============================================================*/
async function loadAwarenessPage() 
{


    const container =
        document.getElementById(
            "awarenessPageList"
        );


    if (!container) {

        return;

    }


    const token =
        getAccessToken();


    if (!token) {

        container.innerHTML = `

            <div class="awareness-empty">

                <div>
                    🔐
                </div>

                <h3>
                    Please Login First
                </h3>

                <p>
                    Login to view community awareness updates.
                </p>

            </div>

        `;

        return;

    }


    container.innerHTML = `

        <div class="awareness-loading">

            Loading awareness updates...

        </div>

    `;


    try {

        /*
         * FastAPI:
         *
         * Router prefix = /analysis
         * Route = /awareness
         *
         * Final endpoint:
         *
         * GET /analysis/awareness
         */

        const response =
            await fetch(
                `${API_BASE_URL}/analysis/awareness`,
                {
                    method: "GET",

                    headers: {

                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"

                    }

                }
            );


        const data =
            await response.json();


        /* ------------------------------------------------
           AUTH FAILURE
        ------------------------------------------------ */

        if (
            response.status ===
            401
        ) {

            clearAccessToken();


            localStorage.removeItem(
                CURRENT_USER_KEY
            );


            showLoginPage(
                "Your session has expired. Please login again.",
                "error"
            );


            return;

        }


        /* ------------------------------------------------
           API ERROR
        ------------------------------------------------ */

        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Unable to load community awareness."
            );

        }


        /* ------------------------------------------------
           AWARENESS DATA
        ------------------------------------------------ */

        const awareness =
            Array.isArray(
                data.awareness
            )
                ? data.awareness
                : [];


        const awarenessCount =
            document.getElementById(
                "awarenessCount"
            );


        const awarenessUpdates =
            document.getElementById(
                "awarenessUpdates"
            );


        if (awarenessCount) {

            awarenessCount.textContent =
                String(
                    awareness.length
                );

        }


        if (awarenessUpdates) {

            awarenessUpdates.textContent =
                String(
                    awareness.length
                );

        }


        /* ------------------------------------------------
           EMPTY STATE
        ------------------------------------------------ */

        if (
            awareness.length ===
            0
        ) {

            container.innerHTML = `

                <div class="awareness-empty">

                    <div>
                        🛡️
                    </div>

                    <h3>
                        No Awareness Updates Yet
                    </h3>

                    <p>
                        Critical community threats will
                        appear here after SecureX detects
                        them anonymously.
                    </p>

                </div>

            `;

            return;

        }


        /* ------------------------------------------------
           CREATE AWARENESS CARDS
        ------------------------------------------------ */

        container.innerHTML = "";


        awareness.forEach(
            record => {

                const card =
                    document.createElement(
                        "article"
                    );


                card.className =
                    "awareness-card";


                const threatType =
                    record.threat_type ||
                    "Cyber Threat";


                const title =
                    record.title ||
                    "Security Alert";


                const description =
                    record.description ||
                    "A critical cyber-threat pattern was detected.";


                const recommendedAction =
                    record.recommended_action ||
                    "Verify suspicious requests through a trusted channel.";


                const detectionCount =
                    Number(
                        record.detection_count ||
                        0
                    );


                /*
                 * Channel-wise awareness count.
                 *
                 * Example:
                 *
                 * Message: 2 • Email: 3 • URL: 1
                 */

                const channelSummary =
                    formatAwarenessChannels(
                        record
                    );


                card.innerHTML = `

                    <div
                        class="awareness-card-header"
                    >

                        <span
                            class="awareness-threat"
                        >

                            ${escapeHTML(
                                threatType
                            )}

                        </span>


                        <span
                            class="awareness-count"
                        >

                            ${detectionCount}

                            ${
                                detectionCount ===
                                1
                                    ? "detection"
                                    : "detections"
                            }

                        </span>

                    </div>


                    <h3>

                        ${escapeHTML(
                            title
                        )}

                    </h3>


                    <p>

                        ${escapeHTML(
                            description
                        )}

                    </p>


                    <div
                        class="awareness-channels"
                    >

                        <strong>
                            Detection Channels
                        </strong>


                        <p>
                            ${escapeHTML(
                                channelSummary
                            )}
                        </p>

                    </div>


                    <div
                        class="awareness-action"
                    >

                        <strong>

                            Recommended Action

                        </strong>


                        <p>

                            ${escapeHTML(
                                recommendedAction
                            )}

                        </p>

                    </div>

                `;


                container.appendChild(
                    card
                );

            }
        );

    }

    catch (error) {

        console.error(
            "SecureX Awareness Loading Error:",
            error
        );


        container.innerHTML = `

            <div class="awareness-error">

                <div>
                    ⚠️
                </div>

                <h3>
                    Unable to Load Awareness Updates
                </h3>

                <p>
                    Please check that the SecureX backend
                    is running and try again.
                </p>

            </div>

        `;

    }
}
/* =========================================================
   SCREENSHOT
========================================================= */

if (screenshotInput) {

    screenshotInput.addEventListener(
        "change",
        () => {

            if (
                screenshotInput.files &&
                screenshotInput.files.length
            ) {

                showToast(
                    "Screenshot selected. Screenshot analysis will be connected next.",
                    "✓"
                );

            }

        }
    );

}


/* =========================================================
   LOGIN MESSAGE
========================================================= */

function showLoginMessage(
    message,
    type = "success"
) {

    if (!loginMessage) {

        return;

    }


    loginMessage.textContent =
        message;


    loginMessage.className =
        "login-message " +
        type;

}


/* =========================================================
   TOAST
========================================================= */

function showToast(
    message,
    icon = "✓"
) {

    if (
        !toast ||
        !toastMessage ||
        !toastIcon
    ) {

        return;

    }


    toastMessage.textContent =
        message;


    toastIcon.textContent =
        icon;


    toast.classList.add(
        "show"
    );


    clearTimeout(
        window.securexToastTimer
    );


    window.securexToastTimer =
        setTimeout(
            () => {

                toast.classList.remove(
                    "show"
                );

            },
            3500
        );

}


/* =========================================================
   COUNT PRIVACY ACTIONS
========================================================= */

function countMaskingActions(
    original,
    masked
) {

    if (
        original ===
        masked
    ) {

        return 0;

    }


    const matches =
        masked.match(
            /\[REDACTED:[^\]]+\]/g
        );


    return matches
        ? matches.length
        : 1;

}


/* =========================================================
   ESCAPE HTML
========================================================= */

function escapeHTML(value) {

    if (
        value ===
        null ||
        value ===
        undefined
    ) {

        return "";

    }


    return String(value)

        .replace(
            /&/g,
            "&amp;"
        )

        .replace(
            /</g,
            "&lt;"
        )

        .replace(
            />/g,
            "&gt;"
        )

        .replace(
            /"/g,
            "&quot;"
        )

        .replace(
            /'/g,
            "&#039;"
        );

}


/* =========================================================
   SETTINGS
========================================================= */

const awarenessNotifications =
    document.getElementById(
        "awarenessNotifications"
    );


if (awarenessNotifications) {

    const savedNotifications =
        localStorage.getItem(
            AWARENESS_NOTIFICATIONS_KEY
        );


    if (
        savedNotifications !==
        null
    ) {

        awarenessNotifications.checked =
            savedNotifications ===
            "true";

    }


    awarenessNotifications.addEventListener(
        "change",
        () => {

            localStorage.setItem(
                AWARENESS_NOTIFICATIONS_KEY,

                String(
                    awarenessNotifications.checked
                )

            );

        }
    );

}


const localHistorySetting =
    document.getElementById(
        "localHistory"
    );


if (localHistorySetting) {

    const savedHistory =
        localStorage.getItem(
            LOCAL_HISTORY_KEY
        );


    if (
        savedHistory !==
        null
    ) {

        localHistorySetting.checked =
            savedHistory ===
            "true";

    }


    localHistorySetting.addEventListener(
        "change",
        () => {

            localStorage.setItem(
                LOCAL_HISTORY_KEY,

                String(
                    localHistorySetting.checked
                )

            );

        }
    );

}


/* =========================================================
   FINAL SESSION CHECK
========================================================= */

window.addEventListener(
    "pageshow",
    () => {

        setTimeout(
            () => {

                const currentUser =
                    localStorage.getItem(
                        CURRENT_USER_KEY
                    );


                const token =
                    getAccessToken();


                if (
                    !currentUser ||
                    !token
                ) {

                    localStorage.removeItem(
                        CURRENT_USER_KEY
                    );


                    clearAccessToken();


                    hideElement(app);


                    showElement(
                        loginScreen
                    );

                }

            },
            1900
        );

    }
);