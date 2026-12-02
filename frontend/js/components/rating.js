/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { MOVIE_CONFIG } from "../core/config.js";

import {
    createElement,
    replaceContent,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import { formatRating } from "../utils/formatters.js";

/* ============================================================
   RATING CONFIGURATION
   ============================================================ */

const MIN_RATING = MOVIE_CONFIG.minimumRating;

const MAX_RATING = MOVIE_CONFIG.maximumRating;

const RATING_STEP = MOVIE_CONFIG.ratingStep;

const STAR_COUNT = 5;

/* ============================================================
   COMPONENT STATE
   ============================================================ */

const ratingRegistry = new WeakMap();

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function validateRating(
    rating,
    interactive = false
) {

    if (rating === null) {

        return null;
    }

    if (
        typeof rating !== "number"
        || !Number.isFinite(rating)
        || rating < MIN_RATING
        || rating > MAX_RATING
    ) {

        throw new TypeError(
            "Rating must be between 0.5 and 5."
        );
    }

    if (
        interactive
        && !Number.isInteger(rating / RATING_STEP)
    ) {

        throw new TypeError(
            "Personal ratings must use half-star increments."
        );
    }

    return rating;
}

/* ============================================================
   STAR ICON CREATION
   ============================================================ */

function createRatingStar(
    index,
    rating,
    size = 24
) {

    const value = rating ?? 0;

    const isFull =
        value >= index;

    const isHalf =

        !isFull

        && value >= index - 0.5;

    return createIcon(

        isHalf ? "starHalf" : "star",

        {

            size,

            filled: isFull,

            className: [

                "rating-star",

                isFull || isHalf

                    ? "is-active"

                    : "",

            ].filter(Boolean).join(" "),

        }
    );
}

/* ============================================================
   STAR GROUP
   ============================================================ */

function createStarGroup(
    rating,
    size
) {

    const stars = Array.from(

        { length: STAR_COUNT },

        (_, index) => createRatingStar(

            index + 1,

            rating,

            size
        )
    );

    return createElement(

        "span",

        {

            className: "rating-stars",

            attributes: {

                "aria-hidden": "true",

            },

            children: stars,

        }
    );
}

/* ============================================================
   READ-ONLY RATING DISPLAY
   ============================================================ */

export function createRatingDisplay(

    rating,

    {

        size = 20,

        showValue = true,

    } = {}

) {

    const validatedRating =
        validateRating(rating);

    const visualRating =

        validatedRating === null

            ? null

            : Math.round(
                validatedRating * 2
            ) / 2;

    const label = formatRating(

        validatedRating,

        {
            includeScale: true,
        }
    );

    return createElement(

        "div",

        {

            attributes: {

                role: "img",

                "aria-label":
                    `Movie rating: ${label}`,

            },

            children: [

                createStarGroup(
                    visualRating,
                    size
                ),

                showValue

                    ? createElement(

                        "span",

                        {

                            className: "rating-value",

                            text: label,

                            attributes: {

                                "aria-hidden": "true",

                            },

                        }
                    )

                    : null,

            ],

        }
    );
}

/* ============================================================
   INTERACTIVE RATING RENDERING
   ============================================================ */

function renderRatingInput(entry) {

    const displayedRating =

        entry.previewRating
        ?? entry.rating;

    for (
        let index = 0;
        index < STAR_COUNT;
        index += 1
    ) {

        const button =
            entry.buttons[index];

        const starIndex =
            index + 1;

        replaceContent(

            button,

            createRatingStar(

                starIndex,

                displayedRating,

                entry.size
            )
        );

        button.classList.toggle(
            "is-selected",
            (displayedRating ?? 0) >= starIndex - 0.5
        );

        button.disabled =
            entry.disabled;
    }

    entry.valueElement.textContent =
        formatRating(

            displayedRating,

            {

                includeScale: true,

                fallback: "Not rated",

            }
        );

    entry.range.value =
        String(entry.rating ?? MIN_RATING);

    entry.range.disabled =
        entry.disabled;

    entry.range.setAttribute(

        "aria-valuetext",

        entry.rating === null

            ? "Not rated"

            : `${entry.rating} out of 5 stars`
    );
}

/* ============================================================
   RATING SELECTION
   ============================================================ */

function selectRating(entry, rating) {

    if (
        entry.disabled
        || entry.signal?.aborted
    ) {

        return;
    }

    const validatedRating =
        validateRating(rating, true);

    entry.previewRating = null;

    entry.rating = validatedRating;

    renderRatingInput(entry);

    if (
        typeof entry.onChange === "function"
    ) {

        entry.onChange(validatedRating);
    }
}

/* ============================================================
   POINTER RATING CALCULATION
   ============================================================ */

function getPointerRating(

    event,

    button,

    starIndex

) {

    // Keyboard-generated clicks select the full star.

    if (event.detail === 0) {

        return starIndex;
    }

    const rectangle =
        button.getBoundingClientRect();

    const relativePosition =

        event.clientX
        - rectangle.left;

    return relativePosition
        < rectangle.width / 2

        ? starIndex - 0.5

        : starIndex;
}

/* ============================================================
   INTERACTIVE STAR BUTTON
   ============================================================ */

function createInteractiveStar(
    entry,
    starIndex
) {

    const button = createElement(

        "button",

        {

            className: "rating-star",

            attributes: {

                type: "button",

                tabindex: -1,

                "aria-label":
                    `Rate ${starIndex} stars`,

                title:
                    `Select ${starIndex - 0.5} or ${starIndex} stars`,

            },

        }
    );

    button.addEventListener(

        "pointermove",

        event => {

            if (
                entry.disabled
                || entry.signal?.aborted
                || event.pointerType === "touch"
            ) {

                return;
            }

            const rectangle =
                button.getBoundingClientRect();

            entry.previewRating =

                event.clientX - rectangle.left
                    < rectangle.width / 2

                    ? starIndex - 0.5

                    : starIndex;

            renderRatingInput(entry);
        }
    );

    button.addEventListener(

        "click",

        event => {

            const rating = getPointerRating(

                event,

                button,

                starIndex
            );

            selectRating(entry, rating);

            entry.range.focus({ preventScroll: true });
        }
    );

    return button;
}

/* ============================================================
   ACCESSIBLE KEYBOARD CONTROL
   ============================================================ */

function createRatingRange(
    entry,
    label
) {

    const range = createElement(

        "input",

        {

            className: "rating-keyboard-control sr-only",

            attributes: {

                type: "range",

                min: MIN_RATING,

                max: MAX_RATING,

                step: RATING_STEP,

                value:
                    entry.rating ?? MIN_RATING,

                disabled: entry.disabled,

                "aria-label": label,

            },

        }
    );

    range.addEventListener(

        "input",

        () => {

            selectRating(

                entry,

                Number(range.value)
            );
        }
    );

    range.addEventListener(

        "keydown",

        event => {

            if (
                event.key === "Enter"
                || event.key === " "
            ) {

                event.preventDefault();

                selectRating(

                    entry,

                    Number(range.value)
                );
            }
        }
    );

    return range;
}

/* ============================================================
   INTERACTIVE RATING COMPONENT
   ============================================================ */

export function createRatingInput({

    value = null,

    size = 28,

    disabled = false,

    label = "Your movie rating",

    onChange = null,

    signal = null,

} = {}) {

    const validatedRating =
        validateRating(value, true);

    if (
        onChange !== null
        && typeof onChange !== "function"
    ) {

        throw new TypeError(
            "Rating change handler must be a function."
        );
    }

    if (
        signal !== null
        && !(signal instanceof AbortSignal)
    ) {

        throw new TypeError(
            "Invalid rating cancellation signal."
        );
    }

    signal?.throwIfAborted();

    const entry = {

        rating: validatedRating,

        previewRating: null,

        size,

        disabled: Boolean(disabled),

        onChange,

        signal,

        buttons: [],

        range: null,

        valueElement: null,

    };

    entry.buttons = Array.from(

        { length: STAR_COUNT },

        (_, index) => createInteractiveStar(

            entry,

            index + 1
        )
    );

    const stars = createElement(

        "div",

        {

            className: "rating-stars",

            children: entry.buttons,

        }
    );

    entry.range =
        createRatingRange(entry, label);

    entry.valueElement = createElement(

        "span",

        {

            className: "rating-value",

            attributes: {

                "aria-live": "polite",

            },

        }
    );

    const container = createElement(

        "div",

        {

            className: "rating-input",

            attributes: {

                role: "group",

                "aria-label": label,

            },

            children: [

                stars,

                entry.valueElement,

                entry.range,

            ],

        }
    );

    stars.addEventListener(

        "pointerleave",

        () => {

            entry.previewRating = null;

            renderRatingInput(entry);
        }
    );

    ratingRegistry.set(container, entry);

    if (signal) {

        signal.addEventListener(

            "abort",

            () => {

                entry.disabled = true;

                entry.previewRating = null;

                renderRatingInput(entry);
            },

            {
                once: true,
            }
        );
    }

    renderRatingInput(entry);

    return container;
}

/* ============================================================
   RATING VALUE MANAGEMENT
   ============================================================ */

export function getRatingValue(container) {

    const entry =
        ratingRegistry.get(container);

    return entry?.rating ?? null;
}

export function setRatingValue(
    container,
    rating
) {

    const entry =
        ratingRegistry.get(container);

    if (!entry) {

        return false;
    }

    entry.rating =
        validateRating(rating, true);

    entry.previewRating = null;

    renderRatingInput(entry);

    return true;
}

export function clearRatingValue(container) {

    return setRatingValue(

        container,

        null
    );
}

export function setRatingDisabled(

    container,

    disabled = true

) {

    const entry =
        ratingRegistry.get(container);

    if (!entry) {

        return false;
    }

    entry.disabled =

        Boolean(disabled)

        || Boolean(entry.signal?.aborted);

    entry.previewRating = null;

    renderRatingInput(entry);

    return true;
}

/* ============================================================
   PUBLIC RATING COMPONENT
   ============================================================ */

export const rating = Object.freeze({

    createRatingDisplay,

    createRatingInput,

    getRatingValue,

    setRatingValue,

    clearRatingValue,

    setRatingDisabled,

});

export default rating;