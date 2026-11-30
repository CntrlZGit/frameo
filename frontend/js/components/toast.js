
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { UI_CONFIG } from "../core/config.js";

import {
    createElement,
    requireElement,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

/* ============================================================
   TOAST CONFIGURATION
   ============================================================ */

const MAX_VISIBLE_TOASTS = 4;

const MAX_MESSAGE_LENGTH = 500;

const TOAST_TYPES = Object.freeze({

    success: Object.freeze({
        icon: "checkCircle",
        title: "Success",
        duration: UI_CONFIG.toastDuration,
    }),

    error: Object.freeze({
        icon: "alertCircle",
        title: "Something went wrong",
        duration: UI_CONFIG.errorToastDuration,
    }),

    warning: Object.freeze({
        icon: "alertTriangle",
        title: "Warning",
        duration: UI_CONFIG.errorToastDuration,
    }),

    info: Object.freeze({
        icon: "info",
        title: "Information",
        duration: UI_CONFIG.toastDuration,
    }),

});

/* ============================================================
   COMPONENT STATE
   ============================================================ */

let toastContainer = null;

let nextToastId = 0;

const activeToasts = new Map();

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function normalizeMessage(message) {

    if (
        typeof message !== "string"
        || !message.trim()
    ) {
        throw new TypeError(
            "Toast message must be a non-empty string."
        );
    }

    const characters = [...message.trim()];

    if (characters.length > MAX_MESSAGE_LENGTH) {

        return characters
            .slice(0, MAX_MESSAGE_LENGTH - 1)
            .join("")
            + "…";
    }

    return characters.join("");
}

function validateToastType(type) {

    if (!Object.hasOwn(TOAST_TYPES, type)) {

        throw new TypeError(
            "Invalid toast notification type."
        );
    }

    return type;
}

function validateDuration(duration) {

    if (
        !Number.isFinite(duration)
        || duration < 0
        || duration > 60000
    ) {
        throw new TypeError(
            "Invalid toast notification duration."
        );
    }

    return duration;
}

/* ============================================================
   COMPONENT INITIALIZATION
   ============================================================ */

export function initializeToast() {

    if (toastContainer) {

        return;
    }

    toastContainer =
        requireElement("#toast-container");

    toastContainer.setAttribute(
        "aria-live",
        "polite"
    );

    toastContainer.setAttribute(
        "aria-atomic",
        "false"
    );

    toastContainer.setAttribute(
        "aria-relevant",
        "additions"
    );
}

/* ============================================================
   TIMER MANAGEMENT
   ============================================================ */

function stopToastTimer(entry) {

    if (entry.timer !== null) {

        window.clearTimeout(entry.timer);

        entry.timer = null;
    }
}

function pauseToastTimer(entry) {

    if (entry.timer === null) {

        return;
    }

    const elapsed =
        performance.now() - entry.startedAt;

    entry.remainingTime = Math.max(

        0,

        entry.remainingTime - elapsed
    );

    stopToastTimer(entry);
}

function startToastTimer(entry) {

    stopToastTimer(entry);

    if (
        entry.duration === 0
        || entry.isHovered
        || entry.hasFocus
    ) {

        return;
    }

    if (entry.remainingTime <= 0) {

        dismissToast(entry.id);

        return;
    }

    entry.startedAt = performance.now();

    entry.timer = window.setTimeout(

        () => dismissToast(entry.id),

        entry.remainingTime
    );
}

/* ============================================================
   TOAST DISMISSAL
   ============================================================ */

export function dismissToast(id) {

    const entry = activeToasts.get(id);

    if (!entry) {

        return false;
    }

    stopToastTimer(entry);

    entry.element.remove();

    activeToasts.delete(id);

    return true;
}

export function dismissAllToasts() {

    for (const id of activeToasts.keys()) {

        dismissToast(id);
    }
}

/* ============================================================
   TOAST CAPACITY MANAGEMENT
   ============================================================ */

function ensureToastCapacity() {

    while (
        activeToasts.size >= MAX_VISIBLE_TOASTS
    ) {

        const oldestId =
            activeToasts.keys().next().value;

        dismissToast(oldestId);
    }
}

/* ============================================================
   DUPLICATE NOTIFICATION PROTECTION
   ============================================================ */

function findDuplicateToast(

    type,

    title,

    message

) {

    for (const entry of activeToasts.values()) {

        if (
            entry.type === type
            && entry.title === title
            && entry.message === message
        ) {

            return entry;
        }
    }

    return null;
}

/* ============================================================
   TOAST ELEMENT CREATION
   ============================================================ */

function createToastElement({

    id,

    type,

    title,

    message,

}) {

    const configuration =
        TOAST_TYPES[type];

    const closeButton = createElement(

        "button",

        {

            className: "toast-close",

            attributes: {

                type: "button",

                "aria-label": "Dismiss notification",

                title: "Dismiss notification",

            },

            children: [

                createIcon(

                    "close",

                    {
                        size: 18,
                    }
                ),

            ],

        }
    );

    closeButton.addEventListener(

        "click",

        () => dismissToast(id)
    );

    return createElement(

        "div",

        {

            className: `toast toast-${type}`,

            attributes: {

                "data-toast-id": id,

            },

            children: [

                createElement(

                    "div",

                    {

                        className: "toast-icon",

                        children: [

                            createIcon(

                                configuration.icon,

                                {
                                    size: 22,
                                }
                            ),

                        ],

                    }
                ),

                createElement(

                    "div",

                    {

                        className: "toast-content",

                        children: [

                            createElement(

                                "strong",

                                {

                                    className: "toast-title",

                                    text: title,

                                }
                            ),

                            createElement(

                                "p",

                                {

                                    className: "toast-message",

                                    text: message,

                                }
                            ),

                        ],

                    }
                ),

                closeButton,

            ],

        }
    );
}

/* ============================================================
   TOAST INTERACTION EVENTS
   ============================================================ */

function registerToastEvents(entry) {

    const element = entry.element;

    element.addEventListener(

        "mouseenter",

        () => {

            entry.isHovered = true;

            pauseToastTimer(entry);
        }
    );

    element.addEventListener(

        "mouseleave",

        () => {

            entry.isHovered = false;

            startToastTimer(entry);
        }
    );

    element.addEventListener(

        "focusin",

        () => {

            entry.hasFocus = true;

            pauseToastTimer(entry);
        }
    );

    element.addEventListener(

        "focusout",

        event => {

            if (
                event.relatedTarget instanceof Node
                && element.contains(event.relatedTarget)
            ) {

                return;
            }

            entry.hasFocus = false;

            startToastTimer(entry);
        }
    );

    element.addEventListener(

        "keydown",

        event => {

            if (event.key === "Escape") {

                event.preventDefault();

                event.stopPropagation();

                dismissToast(entry.id);
            }
        }
    );
}

/* ============================================================
   PUBLIC TOAST CREATION
   ============================================================ */

export function showToast(

    message,

    {

        type = "info",

        title = undefined,

        duration = undefined,

    } = {}

) {

    const validatedType =
        validateToastType(type);

    const configuration =
        TOAST_TYPES[validatedType];

    const normalizedMessage =
        normalizeMessage(message);

    const normalizedTitle =

        title === undefined

            ? configuration.title

            : normalizeMessage(title);

    const validatedDuration =
        validateDuration(

            duration ?? configuration.duration
        );

    initializeToast();

    const duplicate = findDuplicateToast(

        validatedType,

        normalizedTitle,

        normalizedMessage
    );

    if (duplicate) {

        duplicate.duration =
            validatedDuration;

        duplicate.remainingTime =
            validatedDuration;

        startToastTimer(duplicate);

        return duplicate.id;
    }

    ensureToastCapacity();

    const id = ++nextToastId;

    const element = createToastElement({

        id,

        type: validatedType,

        title: normalizedTitle,

        message: normalizedMessage,

    });

    const entry = {

        id,

        element,

        type: validatedType,

        title: normalizedTitle,

        message: normalizedMessage,

        duration: validatedDuration,

        remainingTime: validatedDuration,

        startedAt: 0,

        timer: null,

        isHovered: false,

        hasFocus: false,

    };

    activeToasts.set(id, entry);

    registerToastEvents(entry);

    toastContainer.appendChild(element);

    startToastTimer(entry);

    return id;
}

/* ============================================================
   NOTIFICATION SHORTCUTS
   ============================================================ */

export function showSuccess(message, options = {}) {

    return showToast(message, {

        ...options,

        type: "success",

    });
}

export function showError(message, options = {}) {

    return showToast(message, {

        ...options,

        type: "error",

    });
}

export function showWarning(message, options = {}) {

    return showToast(message, {

        ...options,

        type: "warning",

    });
}

export function showInfo(message, options = {}) {

    return showToast(message, {

        ...options,

        type: "info",

    });
}

/* ============================================================
   NOTIFICATION STATISTICS
   ============================================================ */

export function getActiveToastCount() {

    return activeToasts.size;
}

/* ============================================================
   COMPONENT CLEANUP
   ============================================================ */

export function destroyToast() {

    dismissAllToasts();

    toastContainer = null;
}

/* ============================================================
   PUBLIC TOAST COMPONENT
   ============================================================ */

export const toast = Object.freeze({

    initializeToast,

    showToast,

    success: showSuccess,

    error: showError,

    warning: showWarning,

    info: showInfo,

    dismissToast,

    dismissAllToasts,

    getActiveToastCount,

    destroyToast,

});

export default toast;
