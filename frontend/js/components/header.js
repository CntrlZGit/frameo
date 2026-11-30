
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    ROUTES,
    SEARCH_CONFIG,
} from "../core/config.js";

import {
    isAuthenticated,
    getCurrentUser,
    setSearchQuery,
    subscribe,
} from "../core/state.js";

import {
    buildRoute,
    navigateToSearch,
    getCurrentRoute,
} from "../core/router.js";

import {
    createElement,
    replaceContent,
    requireElement,
    setDisabled,
    focusElement,
    on,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import { formatInitials } from "../utils/formatters.js";

/* ============================================================
   COMPONENT STATE
   ============================================================ */

let headerContainer = null;

let searchForm = null;

let searchInput = null;

let accountContainer = null;

let unsubscribeState = null;

let eventCleanups = [];

let initialized = false;

/* ============================================================
   GUEST ACCOUNT CONTROLS
   ============================================================ */

function createGuestAccountControls() {

    const signInLink = createElement(

        "a",

        {

            className: "btn btn-ghost btn-sm",

            attributes: {

                href: buildRoute(ROUTES.LOGIN),

                "aria-label": "Sign in",

            },

            children: [

                createIcon(

                    "login",

                    {
                        size: 18,
                    }
                ),

                createElement(

                    "span",

                    {
                        text: "Sign in",
                    }
                ),

            ],

        }
    );

    const registerLink = createElement(

        "a",

        {

            className:
                "btn btn-primary btn-sm header-desktop-only",

            attributes: {

                href: buildRoute(ROUTES.REGISTER),

            },

            text: "Create account",

        }
    );

    return [

        signInLink,

        registerLink,

    ];
}

/* ============================================================
   AUTHENTICATED ACCOUNT CONTROLS
   ============================================================ */

function createUserAvatar(user) {

    return createElement(

        "span",

        {

            className: "avatar header-avatar",

            attributes: {

                "aria-hidden": "true",

            },

            text: formatInitials(

                user.display_name
                || user.username

            ),

        }
    );
}

function createAuthenticatedAccountControls(user) {

    const profileLink = createElement(

        "a",

        {

            className: "btn btn-ghost",

            attributes: {

                href: buildRoute(ROUTES.PROFILE),

                title: "Open your profile",

                "aria-label": "Open your profile",

            },

            children: [

                createUserAvatar(user),

                createElement(

                    "span",

                    {

                        className: "header-desktop-only",

                        text:
                            user.display_name
                            || user.username,

                    }
                ),

                createIcon(

                    "chevronDown",

                    {

                        size: 16,

                        className:
                            "header-desktop-only",

                    }
                ),

            ],

        }
    );

    return [profileLink];
}

/* ============================================================
   ACCOUNT RENDERING
   ============================================================ */

export function renderHeaderAccount() {

    if (!accountContainer) {

        return;
    }

    const user = getCurrentUser();

    const controls =

        isAuthenticated() && user

            ? createAuthenticatedAccountControls(user)

            : createGuestAccountControls();

    replaceContent(

        accountContainer,

        controls
    );
}

/* ============================================================
   GLOBAL SEARCH VALIDATION
   ============================================================ */

function normalizeSearchQuery(value) {

    if (typeof value !== "string") {

        return "";
    }

    return value.trim();
}

function validateSearchQuery(query) {

    const length =
        [...query].length;

    if (
        length < SEARCH_CONFIG.minimumQueryLength
    ) {

        return false;
    }

    return (
        length <= SEARCH_CONFIG.maximumQueryLength
    );
}

/* ============================================================
   GLOBAL SEARCH SUBMISSION
   ============================================================ */

function handleSearchSubmit(event) {

    event.preventDefault();

    if (!searchInput) {

        return;
    }

    const query = normalizeSearchQuery(
        searchInput.value
    );

    searchInput.setCustomValidity("");

    if (!validateSearchQuery(query)) {

        const message = !query

            ? "Please enter a movie title."

            : `Search queries cannot exceed ${SEARCH_CONFIG.maximumQueryLength} characters.`;

        searchInput.setCustomValidity(
            message
        );

        searchInput.reportValidity();

        focusElement(searchInput);

        return;
    }

    searchInput.value = query;

    setSearchQuery(query);

    navigateToSearch(query);

    searchInput.blur();
}

/* ============================================================
   SEARCH INPUT EVENTS
   ============================================================ */

function handleSearchInput() {

    if (!searchInput) {

        return;
    }

    searchInput.setCustomValidity("");
}

/* ============================================================
   SEARCH INPUT SYNCHRONIZATION
   ============================================================ */

export function setHeaderSearchValue(value) {

    if (!searchInput) {

        return;
    }

    const normalized =
        normalizeSearchQuery(value);

    searchInput.value = [...normalized]

        .slice(
            0,
            SEARCH_CONFIG.maximumQueryLength
        )

        .join("");

    searchInput.setCustomValidity("");
}

export function clearHeaderSearch() {

    setHeaderSearchValue("");

    setSearchQuery("");
}

export function synchronizeHeaderSearch(

    route = getCurrentRoute()

) {

    if (!searchInput || !route) {

        return;
    }

    if (route.route === ROUTES.EXPLORE) {

        const query =
            route.query?.query;

        setHeaderSearchValue(

            typeof query === "string"

                ? query

                : ""
        );

        return;
    }

    setHeaderSearchValue("");
}

/* ============================================================
   KEYBOARD SHORTCUTS
   ============================================================ */

function isEditableTarget(target) {

    if (!(target instanceof Element)) {

        return false;
    }

    return Boolean(

        target.closest(

            "input, textarea, select, "
            + "[contenteditable]:not([contenteditable='false'])"

        )

        || target.isContentEditable
    );
}

function handleKeyboardShortcut(event) {

    if (
        event.defaultPrevented
        || event.isComposing
        || event.repeat
        || !searchInput
        || searchInput.disabled
    ) {

        return;
    }

    // Do not interrupt an active modal dialog.

    if (document.querySelector("dialog[open]")) {

        return;
    }

    const isSearchShortcut =

        event.key === "/"

        && !event.ctrlKey

        && !event.metaKey

        && !event.altKey

        && !event.shiftKey;

    if (
        isSearchShortcut
        && !isEditableTarget(event.target)
    ) {

        event.preventDefault();

        focusElement(searchInput);

        searchInput.select();
    }
}

/* ============================================================
   SEARCH AVAILABILITY
   ============================================================ */

export function setHeaderSearchEnabled(

    enabled = true

) {

    if (!searchInput) {

        return;
    }

    setDisabled(

        searchInput,

        !enabled
    );

    searchInput.setAttribute(

        "aria-disabled",

        String(!enabled)
    );
}

/* ============================================================
   GLOBAL STATE SUBSCRIPTION
   ============================================================ */

function handleStateChange(snapshot, section) {

    if (section === "auth") {

        renderHeaderAccount();

        return;
    }

    if (section === "navigation") {

        synchronizeHeaderSearch({

            route:
                snapshot.navigation.currentRoute,

            query:
                snapshot.navigation.query,

        });
    }
}

/* ============================================================
   EVENT REGISTRATION
   ============================================================ */

function registerHeaderEvents() {

    eventCleanups.push(

        on(

            searchForm,

            "submit",

            handleSearchSubmit
        ),

        on(

            searchInput,

            "input",

            handleSearchInput
        ),

        on(

            document,

            "keydown",

            handleKeyboardShortcut
        )

    );
}

/* ============================================================
   COMPONENT INITIALIZATION
   ============================================================ */

export function initializeHeader() {

    if (initialized) {

        return;
    }

    headerContainer =
        requireElement("#app-header");

    searchForm =
        requireElement("#global-search-form");

    searchInput =
        requireElement("#global-search-input");

    accountContainer =
        requireElement("#header-account");

    searchInput.setAttribute(

        "maxlength",

        String(
            SEARCH_CONFIG.maximumQueryLength
        )
    );

    searchInput.setAttribute(

        "aria-keyshortcuts",

        "/"
    );

    searchInput.setAttribute(

        "title",

        "Search movies (/)"

    );

    registerHeaderEvents();

    renderHeaderAccount();

    synchronizeHeaderSearch();

    setHeaderSearchEnabled(true);

    unsubscribeState =
        subscribe(handleStateChange);

    initialized = true;
}

/* ============================================================
   COMPONENT CLEANUP
   ============================================================ */

export function destroyHeader() {

    for (const cleanup of eventCleanups) {

        cleanup();
    }

    eventCleanups = [];

    if (
        typeof unsubscribeState === "function"
    ) {

        unsubscribeState();
    }

    unsubscribeState = null;

    if (accountContainer) {

        accountContainer.replaceChildren();
    }

    setHeaderSearchEnabled(false);

    headerContainer = null;

    searchForm = null;

    searchInput = null;

    accountContainer = null;

    initialized = false;
}

/* ============================================================
   PUBLIC HEADER COMPONENT
   ============================================================ */

export const header = Object.freeze({

    initializeHeader,

    renderHeaderAccount,

    setHeaderSearchValue,

    clearHeaderSearch,

    synchronizeHeaderSearch,

    setHeaderSearchEnabled,

    destroyHeader,

});

export default header;
