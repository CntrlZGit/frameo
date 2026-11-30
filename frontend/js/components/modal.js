
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    createElement,
    appendChildren,
    requireElement,
    focusElement,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import { setActiveModal } from "../core/state.js";

/* ============================================================
   MODAL CONFIGURATION
   ============================================================ */

const MODAL_VARIANTS = Object.freeze({

    default: Object.freeze({
        icon: "info",
        buttonClass: "btn-primary",
    }),

    warning: Object.freeze({
        icon: "alertTriangle",
        buttonClass: "btn-primary",
    }),

    danger: Object.freeze({
        icon: "alertCircle",
        buttonClass: "btn-danger",
    }),

});

/* ============================================================
   COMPONENT STATE
   ============================================================ */

let modalContainer = null;

let activeModal = null;

let nextModalId = 0;

/* ============================================================
   VALIDATION HELPERS
   ============================================================ */

function validateText(value, name) {

    if (
        typeof value !== "string"
        || !value.trim()
    ) {

        throw new TypeError(
            `${name} must be a non-empty string.`
        );
    }

    return value.trim();
}

function validateVariant(variant) {

    if (
        !Object.hasOwn(
            MODAL_VARIANTS,
            variant
        )
    ) {

        throw new TypeError(
            "Invalid modal variant."
        );
    }

    return variant;
}

/* ============================================================
   COMPONENT INITIALIZATION
   ============================================================ */

export function initializeModal() {

    if (modalContainer) {

        return;
    }

    modalContainer =
        requireElement("#modal-container");
}

/* ============================================================
   MODAL BUTTON CREATION
   ============================================================ */

function createModalButton({

    label,

    className,

    icon = null,

    handler,

}) {

    const button = createElement(

        "button",

        {

            className: `btn ${className}`,

            attributes: {

                type: "button",

            },

            children: [

                icon

                    ? createIcon(
                        icon,
                        { size: 18 }
                    )

                    : null,

                createElement(

                    "span",

                    {
                        text: label,
                    }
                ),

            ],

        }
    );

    button.addEventListener(

        "click",

        handler
    );

    return button;
}

/* ============================================================
   MODAL HEADER
   ============================================================ */

function createModalHeader({

    id,

    title,

    variant,

    dismissible,

    onClose,

}) {

    const configuration =
        MODAL_VARIANTS[variant];

    const closeButton = dismissible

        ? createElement(

            "button",

            {

                className: "icon-btn",

                attributes: {

                    type: "button",

                    "aria-label": "Close dialog",

                    title: "Close dialog",

                },

                children: [

                    createIcon(

                        "close",

                        {
                            size: 20,
                        }
                    ),

                ],

            }
        )

        : null;

    closeButton?.addEventListener(

        "click",

        onClose
    );

    return createElement(

        "header",

        {

            className: "modal-header",

            children: [

                createElement(

                    "h2",

                    {

                        className: "modal-title",

                        attributes: {

                            id: `${id}-title`,

                        },

                        children: [

                            createIcon(

                                configuration.icon,

                                {
                                    size: 24,
                                }
                            ),

                            createElement(

                                "span",

                                {
                                    text: title,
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
   MODAL BODY
   ============================================================ */

function createModalBody({

    id,

    message,

    content,

}) {

    const body = createElement(

        "div",

        {

            className: "modal-body",

        }
    );

    if (message) {

        appendChildren(

            body,

            createElement(

                "p",

                {

                    text: message,

                    attributes: {

                        id: `${id}-description`,

                    },

                }
            )
        );
    }

    // Additional content must be provided as DOM nodes.

    if (content !== null) {

        if (!(content instanceof Node)) {

            throw new TypeError(
                "Modal content must be a DOM node."
            );
        }

        appendChildren(body, content);
    }

    return body;
}

/* ============================================================
   MODAL FOOTER
   ============================================================ */

function createModalFooter({

    variant,

    confirmLabel,

    cancelLabel,

    showCancel,

    onConfirm,

    onCancel,

}) {

    const configuration =
        MODAL_VARIANTS[variant];

    const cancelButton = showCancel

        ? createModalButton({

            label: cancelLabel,

            className: "btn-secondary",

            handler: onCancel,

        })

        : null;

    const confirmButton = createModalButton({

        label: confirmLabel,

        className: configuration.buttonClass,

        handler: onConfirm,

    });

    const footer = createElement(

        "footer",

        {

            className: "modal-footer",

            children: [

                cancelButton,

                confirmButton,

            ],

        }
    );

    return {

        element: footer,

        cancelButton,

        confirmButton,

    };
}

/* ============================================================
   MODAL CLEANUP
   ============================================================ */

function finalizeModal(entry, confirmed) {

    if (entry.settled) {

        return;
    }

    entry.settled = true;

    entry.signal?.removeEventListener(

        "abort",

        entry.abortHandler
    );

    if (entry.dialog.open) {

        entry.dialog.close();
    }

    entry.dialog.remove();

    if (activeModal === entry) {

        activeModal = null;

        setActiveModal(null);
    }

    if (
        entry.previousFocus instanceof HTMLElement
        && entry.previousFocus.isConnected
    ) {

        focusElement(
            entry.previousFocus
        );
    }

    entry.resolve(confirmed);
}

/* ============================================================
   PUBLIC MODAL CLOSING
   ============================================================ */

export function closeModal(confirmed = false) {

    if (!activeModal) {

        return false;
    }

    finalizeModal(

        activeModal,

        confirmed === true
    );

    return true;
}

/* ============================================================
   MODAL EVENT MANAGEMENT
   ============================================================ */

function registerModalEvents(entry) {

    const dialog = entry.dialog;

    // Handle the native Escape key event.

    dialog.addEventListener(

        "cancel",

        event => {

            event.preventDefault();

            if (entry.dismissible) {

                finalizeModal(
                    entry,
                    false
                );
            }
        }
    );

    // Handle unexpected native dialog closure.

    dialog.addEventListener(

        "close",

        () => {

            finalizeModal(
                entry,
                false
            );
        }
    );

    if (entry.signal) {

        entry.signal.addEventListener(

            "abort",

            entry.abortHandler,

            {
                once: true,
            }
        );
    }
}

/* ============================================================
   PUBLIC MODAL CREATION
   ============================================================ */

export function openModal({

    title,

    message = "",

    content = null,

    variant = "default",

    confirmLabel = "Confirm",

    cancelLabel = "Cancel",

    showCancel = true,

    dismissible = true,

    signal = null,

} = {}) {

    const validatedTitle =
        validateText(title, "Modal title");

    const validatedVariant =
        validateVariant(variant);

    const validatedConfirmLabel =
        validateText(
            confirmLabel,
            "Confirmation label"
        );

    const validatedCancelLabel =
        validateText(
            cancelLabel,
            "Cancellation label"
        );

    if (typeof message !== "string") {

        throw new TypeError(
            "Modal message must be a string."
        );
    }

    if (
        typeof showCancel !== "boolean"
        || typeof dismissible !== "boolean"
    ) {

        throw new TypeError(
            "Invalid modal configuration."
        );
    }

    if (
        signal !== null
        && !(signal instanceof AbortSignal)
    ) {

        throw new TypeError(
            "Invalid modal cancellation signal."
        );
    }

    if (signal?.aborted) {

        return Promise.resolve(false);
    }

    initializeModal();

    // Only one modal may be open at a time.

    closeModal(false);

    const id =
        `frameo-modal-${++nextModalId}`;

    const previousFocus =
        document.activeElement;

    const dialog = createElement(

        "dialog",

        {

            className: `modal modal-${validatedVariant}`,

            attributes: {

                id,

                "aria-modal": "true",

                "aria-labelledby": `${id}-title`,

                "aria-describedby": message.trim()

                    ? `${id}-description`

                    : null,

            },

        }
    );

    return new Promise(

        (resolve, reject) => {

            const entry = {

                id,

                dialog,

                previousFocus,

                dismissible,

                signal,

                resolve,

                settled: false,

                abortHandler: null,

            };

            entry.abortHandler = () => {

                finalizeModal(
                    entry,
                    false
                );
            };

            const header = createModalHeader({

                id,

                title: validatedTitle,

                variant: validatedVariant,

                dismissible,

                onClose: () => finalizeModal(
                    entry,
                    false
                ),

            });

            const body = createModalBody({

                id,

                message: message.trim(),

                content,

            });

            const footer = createModalFooter({

                variant: validatedVariant,

                confirmLabel: validatedConfirmLabel,

                cancelLabel: validatedCancelLabel,

                showCancel,

                onConfirm: () => finalizeModal(
                    entry,
                    true
                ),

                onCancel: () => finalizeModal(
                    entry,
                    false
                ),

            });

            appendChildren(

                dialog,

                header,

                body,

                footer.element
            );

            activeModal = entry;

            try {

                modalContainer.appendChild(dialog);

                registerModalEvents(entry);

                if (signal?.aborted) {

                    finalizeModal(
                        entry,
                        false
                    );

                    return;
                }

                dialog.showModal();

                setActiveModal(id);

                // Focus the least destructive action first.

                focusElement(

                    footer.cancelButton
                    || footer.confirmButton
                );

            } catch (error) {

                entry.settled = true;

                signal?.removeEventListener(

                    "abort",

                    entry.abortHandler
                );

                if (dialog.open) {

                    dialog.close();
                }

                dialog.remove();

                activeModal = null;

                setActiveModal(null);

                if (
                    previousFocus instanceof HTMLElement
                    && previousFocus.isConnected
                ) {

                    focusElement(previousFocus);
                }

                reject(error);
            }
        }
    );
}

/* ============================================================
   CONFIRMATION DIALOGS
   ============================================================ */

export function confirmModal({

    title = "Confirm action",

    message = "Are you sure you want to continue?",

    confirmLabel = "Confirm",

    cancelLabel = "Cancel",

    variant = "default",

    signal = null,

} = {}) {

    return openModal({

        title,

        message,

        confirmLabel,

        cancelLabel,

        variant,

        signal,

        showCancel: true,

        dismissible: true,

    });
}

/* ============================================================
   DESTRUCTIVE ACTION CONFIRMATION
   ============================================================ */

export function confirmDanger({

    title = "Confirm deletion",

    message =
        "This action cannot be undone.",

    confirmLabel = "Delete",

    cancelLabel = "Cancel",

    signal = null,

} = {}) {

    return confirmModal({

        title,

        message,

        confirmLabel,

        cancelLabel,

        signal,

        variant: "danger",

    });
}

/* ============================================================
   INFORMATION DIALOGS
   ============================================================ */

export function showInformationModal({

    title = "Information",

    message,

    confirmLabel = "OK",

    signal = null,

} = {}) {

    return openModal({

        title,

        message,

        confirmLabel,

        signal,

        showCancel: false,

        dismissible: true,

        variant: "default",

    });
}

/* ============================================================
   MODAL STATUS
   ============================================================ */

export function isModalOpen() {

    return Boolean(
        activeModal?.dialog.open
    );
}

export function getActiveModalId() {

    return activeModal?.id ?? null;
}

/* ============================================================
   COMPONENT DESTRUCTION
   ============================================================ */

export function destroyModal() {

    closeModal(false);

    modalContainer = null;
}

/* ============================================================
   PUBLIC MODAL COMPONENT
   ============================================================ */

export const modal = Object.freeze({

    initializeModal,

    openModal,

    closeModal,

    confirmModal,

    confirmDanger,

    showInformationModal,

    isModalOpen,

    getActiveModalId,

    destroyModal,

});

export default modal;
