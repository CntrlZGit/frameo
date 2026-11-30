
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import {
    ROUTES,
    AUTH_CONFIG,
    IMAGE_CONFIG,
} from "../core/config.js";

import {
    register,
    validateUsername,
    validatePassword,
    validateDisplayName,
} from "../services/authService.js";

import {
    buildRoute,
    navigate,
} from "../core/router.js";

import {
    getAPIErrorMessage,
} from "../core/api.js";

import {
    createElement,
    createImage,
    replaceContent,
    requireElement,
    setBusy,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    setButtonLoading,
} from "../components/loading.js";

import {
    showSuccess,
} from "../components/toast.js";

const el = createElement;

/* FORM FIELD CREATION */

function createField(id, label, type, attributes = {}, help = "") {
    const control = el("input", {
        className: "form-input",
        attributes: {
            id,
            name: id,
            type,
            required: true,
            ...attributes,
        },
    });

    return {
        control,

        element: el("div", {
            className: "form-group",
            children: [
                el("label", {
                    className: "form-label",
                    text: label,
                    attributes: {
                        for: id,
                    },
                }),

                control,

                help
                    ? el("p", {
                        className: "form-help",
                        text: help,
                    })
                    : null,
            ],
        }),
    };
}

/* PASSWORD VISIBILITY */

function addPasswordToggle(field) {
    const button = el("button", {
        className: "password-toggle icon-btn",
        attributes: {
            type: "button",
            "aria-label": "Show password",
            "aria-pressed": "false",
        },
        children: [
            createIcon("eye", { size: 20 }),
        ],
    });

    const wrapper = el("div", {
        className: "password-field",
    });

    field.control.replaceWith(wrapper);

    wrapper.append(field.control, button);

    button.addEventListener("click", () => {
        const visible = field.control.type === "password";

        field.control.type = visible
            ? "text"
            : "password";

        button.setAttribute(
            "aria-label",
            visible ? "Hide password" : "Show password"
        );

        button.setAttribute(
            "aria-pressed",
            String(visible)
        );

        replaceContent(
            button,
            createIcon(
                visible ? "eyeOff" : "eye",
                { size: 20 }
            )
        );
    });
}

/* REGISTER VISUAL */

function createAuthVisual() {
    return el("div", {
        className: "auth-visual",
        children: [
            createImage({
                src: IMAGE_CONFIG.backdropPlaceholderPath,
                className: "auth-visual-image",
                alt: "",
                lazy: false,
            }),

            el("h2", {
                className: "auth-visual-title",
                text: "A world of cinema awaits.",
            }),

            el("p", {
                className: "auth-visual-description",
                text:
                    "Build your movie collection, discover hidden gems "
                    + "and receive recommendations made for you.",
            }),
        ],
    });
}

/* REGISTER FORM */

function createRegisterForm(context) {
    const displayName = createField(
        "register-display-name",
        "Display name",
        "text",
        {
            maxlength: AUTH_CONFIG.displayNameMaxLength,
            autocomplete: "nickname",
        }
    );

    const username = createField(
        "register-username",
        "Username",
        "text",
        {
            minlength: AUTH_CONFIG.usernameMinLength,
            maxlength: AUTH_CONFIG.usernameMaxLength,
            autocomplete: "username",
            autocapitalize: "none",
            spellcheck: "false",
        },
        "Use 3–32 letters, numbers or underscores."
    );

    const password = createField(
        "register-password",
        "Password",
        "password",
        {
            minlength: AUTH_CONFIG.passwordMinLength,
            maxlength: AUTH_CONFIG.passwordMaxLength,
            autocomplete: "new-password",
        },
        "Use a password with at least 12 characters."
    );

    const confirmation = createField(
        "register-confirm-password",
        "Confirm password",
        "password",
        {
            minlength: AUTH_CONFIG.passwordMinLength,
            maxlength: AUTH_CONFIG.passwordMaxLength,
            autocomplete: "new-password",
        }
    );

    addPasswordToggle(password);

    addPasswordToggle(confirmation);

    const errorMessage = el("p", {
        className: "form-error",
        attributes: {
            role: "alert",
            hidden: true,
        },
    });

    const submit = el("button", {
        className: "btn btn-primary btn-block",
        attributes: {
            type: "submit",
        },
        children: [
            createIcon("user", { size: 20 }),
            "Create account",
        ],
    });

    const form = el("form", {
        className: "form",
        children: [
            displayName.element,
            username.element,
            password.element,
            confirmation.element,
            errorMessage,
            submit,
        ],
    });

    const controls = [
        displayName.control,
        username.control,
        password.control,
        confirmation.control,
    ];

    let pending = false;

    function clearPasswords() {
        password.control.value = "";
        confirmation.control.value = "";
    }

    function showFormError(message) {
        errorMessage.textContent = message;
        errorMessage.hidden = false;
    }

    form.addEventListener("submit", async event => {
        event.preventDefault();

        if (pending || context.signal?.aborted) {
            return;
        }

        errorMessage.hidden = true;

        let account;

        try {
            account = {
                displayName: validateDisplayName(
                    displayName.control.value
                ),

                username: validateUsername(
                    username.control.value
                ),

                password: validatePassword(
                    password.control.value
                ),

                signal: context.signal ?? null,
            };

            if (
                account.password
                !== confirmation.control.value
            ) {
                showFormError("The passwords do not match.");

                account.password = "";
                return;
            }

        } catch (error) {
            showFormError(error.message);
            return;
        }

        pending = true;

        controls.forEach(control => {
            control.disabled = true;
        });

        setButtonLoading(submit, true, {
            label: "Creating account...",
        });

        try {
            const profile = await register(account);

            if (context.signal?.aborted) {
                return;
            }

            clearPasswords();

            showSuccess(
                "Your account has been created. Please sign in."
            );

            navigate(ROUTES.LOGIN, {
                query: {
                    username: profile.username,
                },
                replace: true,
            });

        } catch (error) {
            if (
                error?.name === "AbortError"
                || context.signal?.aborted
            ) {
                return;
            }

            showFormError(
                getAPIErrorMessage(error)
            );

            clearPasswords();

        } finally {
            account.password = "";

            pending = false;

            controls.forEach(control => {
                control.disabled = false;
            });

            setButtonLoading(submit, false);
        }
    });

    context.signal?.addEventListener(
        "abort",
        clearPasswords,
        { once: true }
    );

    return form;
}

/* PUBLIC REGISTER PAGE */

export async function renderRegisterPage(context = {}) {
    context.signal?.throwIfAborted();

    const main = requireElement("#main-content");

    const page = el("div", {
        className: "page-container auth-page page-enter",
        children: [
            el("section", {
                className: "auth-container",
                children: [
                    createAuthVisual(),

                    el("div", {
                        className: "auth-content",
                        children: [
                            el("header", {
                                className: "auth-heading",
                                children: [
                                    createIcon("film", {
                                        size: 40,
                                    }),

                                    el("h1", {
                                        className: "auth-title",
                                        text: "Create your account",
                                    }),

                                    el("p", {
                                        className: "auth-description",
                                        text:
                                            "Start your personalized cinematic journey.",
                                    }),
                                ],
                            }),

                            createRegisterForm(context),

                            el("p", {
                                className: "auth-footer",
                                children: [
                                    "Already have an account? ",

                                    el("a", {
                                        className: "text-link",
                                        text: "Sign in",
                                        attributes: {
                                            href: buildRoute(
                                                ROUTES.LOGIN
                                            ),
                                        },
                                    }),
                                ],
                            }),

                            el("a", {
                                className: "text-link",
                                text: "Continue as a guest",
                                attributes: {
                                    href: buildRoute(ROUTES.HOME),
                                },
                            }),
                        ],
                    }),
                ],
            }),
        ],
    });

    replaceContent(main, page);

    setBusy(main, false);

    return page;
}

export const registerPage = Object.freeze({
    render: renderRegisterPage,
});

export default registerPage;
