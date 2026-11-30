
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
    login,
} from "../services/authService.js";

import {
    buildRoute,
    redirectAfterLogin,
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

/* FORM FIELDS */

function createField(id, label, type, attributes = {}) {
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
                    attributes: { for: id },
                }),
                control,
            ],
        }),
    };
}

/* PASSWORD VISIBILITY */

function addPasswordToggle(field) {
    const toggle = el("button", {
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

    wrapper.append(field.control, toggle);

    toggle.addEventListener("click", () => {
        const visible = field.control.type === "password";

        field.control.type = visible
            ? "text"
            : "password";

        toggle.setAttribute(
            "aria-label",
            visible ? "Hide password" : "Show password"
        );

        toggle.setAttribute(
            "aria-pressed",
            String(visible)
        );

        replaceContent(
            toggle,
            createIcon(
                visible ? "eyeOff" : "eye",
                { size: 20 }
            )
        );
    });
}

/* AUTHENTICATION VISUAL */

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
                text: "Your next favorite movie.",
            }),

            el("p", {
                className: "auth-visual-description",
                text:
                    "Discover cinema through intelligent "
                    + "recommendations and personal movie collections.",
            }),
        ],
    });
}

/* LOGIN FORM */

function createLoginForm(context) {
    const username = createField(
        "login-username",
        "Username",
        "text",
        {
            autocomplete: "username",
            minlength: AUTH_CONFIG.usernameMinLength,
            maxlength: AUTH_CONFIG.usernameMaxLength,
            autocapitalize: "none",
            spellcheck: "false",
            value:
                typeof context.query?.username === "string"
                    ? context.query.username
                    : "",
        }
    );

    const password = createField(
        "login-password",
        "Password",
        "password",
        {
            autocomplete: "current-password",
            maxlength: AUTH_CONFIG.passwordMaxLength,
        }
    );

    addPasswordToggle(password);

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
            createIcon("login", { size: 20 }),
            "Sign in",
        ],
    });

    const form = el("form", {
        className: "form",
        children: [
            username.element,
            password.element,
            errorMessage,
            submit,
        ],
    });

    let pending = false;

    form.addEventListener("submit", async event => {
        event.preventDefault();

        if (pending || context.signal?.aborted) {
            return;
        }

        errorMessage.hidden = true;

        const credentials = {
            username: username.control.value,
            password: password.control.value,
            signal: context.signal ?? null,
        };

        pending = true;

        username.control.disabled = true;
        password.control.disabled = true;

        setButtonLoading(submit, true, {
            label: "Signing in...",
        });

        try {
            await login(credentials);

            if (context.signal?.aborted) {
                return;
            }

            password.control.value = "";

            showSuccess("Welcome back to FRAMEO.");

            redirectAfterLogin(
                typeof context.query?.redirect === "string"
                    ? context.query.redirect
                    : null
            );

        } catch (error) {
            if (
                error?.name === "AbortError"
                || context.signal?.aborted
            ) {
                return;
            }

            errorMessage.textContent =
                getAPIErrorMessage(error);

            errorMessage.hidden = false;

            password.control.value = "";

        } finally {
            credentials.password = "";

            pending = false;

            username.control.disabled = false;
            password.control.disabled = false;

            setButtonLoading(submit, false);
        }
    });

    context.signal?.addEventListener(
        "abort",
        () => {
            password.control.value = "";
        },
        { once: true }
    );

    return form;
}

/* PUBLIC LOGIN PAGE */

export async function renderLoginPage(context = {}) {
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
                                        text: "Welcome back",
                                    }),

                                    el("p", {
                                        className: "auth-description",
                                        text:
                                            "Sign in to your FRAMEO account.",
                                    }),
                                ],
                            }),

                            createLoginForm(context),

                            el("p", {
                                className: "auth-footer",
                                children: [
                                    "Don't have an account? ",

                                    el("a", {
                                        className: "text-link",
                                        text: "Create account",
                                        attributes: {
                                            href: buildRoute(
                                                ROUTES.REGISTER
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

export const loginPage = Object.freeze({
    render: renderLoginPage,
});

export default loginPage;
