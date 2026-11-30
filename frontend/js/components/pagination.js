
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { API_CONFIG } from "../core/config.js";

import { createElement } from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    formatNumber,
    formatPaginationRange,
} from "../utils/formatters.js";

import { getAPIErrorMessage } from "../core/api.js";

import { showError } from "./toast.js";

/* ============================================================
   PAGINATION VALIDATION
   ============================================================ */

function validatePagination(pagination) {

    if (
        !pagination
        || typeof pagination !== "object"
        || !Number.isInteger(pagination.limit)
        || pagination.limit < 1
        || pagination.limit > API_CONFIG.maxPageSize
        || !Number.isInteger(pagination.offset)
        || pagination.offset < 0
        || pagination.offset > API_CONFIG.maxOffset
        || !Number.isInteger(pagination.returned_count)
        || pagination.returned_count < 0
        || pagination.returned_count > pagination.limit
        || typeof pagination.has_more !== "boolean"
    ) {

        throw new TypeError(
            "Invalid pagination metadata."
        );
    }

    return pagination;
}

/* ============================================================
   PAGINATION UTILITIES
   ============================================================ */

export function getCurrentPage(pagination) {

    const { offset, limit } =
        validatePagination(pagination);

    return Math.floor(offset / limit) + 1;
}

export function getNextPageOffset(pagination) {

    const {
        offset,
        limit,
        has_more,
    } = validatePagination(pagination);

    const nextOffset = offset + limit;

    if (
        !has_more
        || nextOffset > API_CONFIG.maxOffset
    ) {

        return null;
    }

    return nextOffset;
}

export function getPreviousPageOffset(pagination) {

    const {
        offset,
        limit,
    } = validatePagination(pagination);

    return offset > 0

        ? Math.max(0, offset - limit)

        : null;
}

/* ============================================================
   PAGINATION BUTTON
   ============================================================ */

function createPaginationButton({

    label,

    icon,

    disabled = false,

    iconAfter = false,

}) {

    const iconElement = createIcon(

        icon,

        {
            size: 18,
        }
    );

    const labelElement = createElement(

        "span",

        {
            text: label,
        }
    );

    return createElement(

        "button",

        {

            className: "pagination-btn",

            attributes: {

                type: "button",

                disabled,

                "aria-label": label,

            },

            children: iconAfter

                ? [labelElement, iconElement]

                : [iconElement, labelElement],

        }
    );
}

/* ============================================================
   PAGINATION INFORMATION
   ============================================================ */

function createPaginationInformation(pagination) {

    const currentPage =
        getCurrentPage(pagination);

    return createElement(

        "div",

        {

            className: "pagination-info",

            children: [

                createElement(

                    "span",

                    {
                        text:
                            formatPaginationRange(pagination),
                    }
                ),

                createElement(

                    "span",

                    {

                        className: "meta-separator",

                        text: " · ",

                        attributes: {
                            "aria-hidden": "true",
                        },

                    }
                ),

                createElement(

                    "span",

                    {

                        text:
                            `Page ${formatNumber(currentPage)}`,

                    }
                ),

            ],

        }
    );
}

/* ============================================================
   PAGINATION COMPONENT
   ============================================================ */

export function createPagination(

    pagination,

    {

        onPageChange,

        signal = null,

    } = {}

) {

    const metadata =
        validatePagination(pagination);

    if (typeof onPageChange !== "function") {

        throw new TypeError(
            "A page change handler is required."
        );
    }

    if (
        signal !== null
        && !(signal instanceof AbortSignal)
    ) {

        throw new TypeError(
            "Invalid pagination cancellation signal."
        );
    }

    signal?.throwIfAborted();

    const previousOffset =
        getPreviousPageOffset(metadata);

    const nextOffset =
        getNextPageOffset(metadata);

    let isChangingPage = false;

    const previousButton =
        createPaginationButton({

            label: "Previous",

            icon: "chevronLeft",

            disabled: previousOffset === null,

        });

    const nextButton =
        createPaginationButton({

            label: "Next",

            icon: "chevronRight",

            disabled: nextOffset === null,

            iconAfter: true,

        });

    const container = createElement(

        "nav",

        {

            className: "pagination",

            attributes: {

                "aria-label": "Movie results pagination",

            },

            children: [

                previousButton,

                createPaginationInformation(metadata),

                nextButton,

            ],

        }
    );

    /* Update controls during page transitions. */

    function updateButtons() {

        const unavailable =
            isChangingPage || Boolean(signal?.aborted);

        previousButton.disabled =

            unavailable
            || previousOffset === null;

        nextButton.disabled =

            unavailable
            || nextOffset === null;

        container.setAttribute(

            "aria-busy",

            String(isChangingPage)
        );
    }

    /* Execute a page change. */

    async function changePage(offset) {

        if (
            offset === null
            || isChangingPage
            || signal?.aborted
            || !container.isConnected
        ) {

            return;
        }

        isChangingPage = true;

        updateButtons();

        try {

            await onPageChange(

                {

                    offset,

                    limit: metadata.limit,

                    page:
                        Math.floor(
                            offset / metadata.limit
                        ) + 1,

                }
            );

        } catch (error) {

            if (
                error?.name !== "AbortError"
                && !signal?.aborted
                && container.isConnected
            ) {

                showError(
                    getAPIErrorMessage(error)
                );
            }

        } finally {

            isChangingPage = false;

            updateButtons();
        }
    }

    /* Register navigation events. */

    previousButton.addEventListener(

        "click",

        () => {

            void changePage(previousOffset);
        }
    );

    nextButton.addEventListener(

        "click",

        () => {

            void changePage(nextOffset);
        }
    );

    if (signal) {

        signal.addEventListener(

            "abort",

            updateButtons,

            {
                once: true,
            }
        );
    }

    return container;
}

/* ============================================================
   PAGINATION AVAILABILITY
   ============================================================ */

export function shouldShowPagination(pagination) {

    const metadata =
        validatePagination(pagination);

    return (

        metadata.offset > 0

        || getNextPageOffset(metadata) !== null

    );
}

/* ============================================================
   PUBLIC PAGINATION COMPONENT
   ============================================================ */

export const pagination = Object.freeze({

    createPagination,

    getCurrentPage,

    getNextPageOffset,

    getPreviousPageOffset,

    shouldShowPagination,

});

export default pagination;
