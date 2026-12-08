
/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import { ROUTES } from "../core/config.js";
import * as state from "../core/state.js";
import * as auth from "../services/authService.js";
import * as user from "../services/userService.js";

import {
    getGenres,
} from "../services/movieService.js";

import {
    buildRoute,
    navigate,
    refreshRoute,
} from "../core/router.js";

import { getAPIErrorMessage } from "../core/api.js";

import {
    createElement,
    replaceContent,
    requireElement,
    setBusy,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    formatInitials,
    formatDate,
    formatNumber,
    formatRating,
} from "../utils/formatters.js";

import {
    createLoadingState,
    setButtonLoading,
} from "../components/loading.js";

import {
    createAPIErrorState,
    createAuthenticationRequiredState,
} from "../components/states.js";

import {
    confirmDanger,
    confirmModal,
    openModal,
} from "../components/modal.js";

import {
    showSuccess,
    showError,
    showWarning,
} from "../components/toast.js";

/* PAGE HELPERS */

const el = createElement;

function isCurrent(context, token) {
    return (
        !context.signal?.aborted
        && state.getSessionToken() === token
        && (
            typeof context.isCurrent !== "function"
            || context.isCurrent()
        )
    );
}

function panel(title, ...children) {
    return el("section", {
        className: "panel",
        children: [
            el("h2", {
                className: "panel-title",
                text: title,
            }),
            ...children,
        ],
    });
}

function button(label, icon, variant = "primary", type = "button") {
    return el("button", {
        className: `btn btn-${variant}`,
        attributes: { type },
        children: [
            createIcon(icon, { size: 18 }),
            label,
        ],
    });
}

function input(id, label, type = "text", attributes = {}) {
    const control = el("input", {
        className: "form-input",
        attributes: {
            id,
            name: id,
            type,
            ...attributes,
        },
    });

    const element = el("div", {
        className: "form-group",
        children: [
            el("label", {
                className: "form-label",
                text: label,
                attributes: { for: id },
            }),
            control,
        ],
    });

    return { element, control };
}

function link(label, route, icon) {
    return el("a", {
        className: "btn btn-secondary",
        attributes: {
            href: buildRoute(route),
        },
        children: [
            createIcon(icon, { size: 18 }),
            label,
        ],
    });
}

async function executeAction(control, context, token, operation) {
    if (control.disabled || !isCurrent(context, token)) {
        return;
    }

    setButtonLoading(control, true);

    try {
        await operation();

    } catch (error) {
        if (
            error?.name !== "AbortError"
            && isCurrent(context, token)
        ) {
            showError(getAPIErrorMessage(error));
        }

    } finally {
        setButtonLoading(control, false);
    }
}

/* PROFILE HEADER */

function createProfileHeader(profile) {
    return el("header", {
        className: "profile-header panel",
        children: [
            el("div", {
                className: "avatar avatar-lg",
                text: formatInitials(profile.display_name),
            }),

            el("div", {
                className: "profile-identity",
                children: [
                    el("h1", {
                        className: "profile-display-name",
                        text: profile.display_name,
                    }),

                    el("p", {
                        className: "profile-username",
                        text: `@${profile.username}`,
                    }),

                    el("p", {
                        className: "form-help",
                        text: `Member since ${formatDate(profile.created_at)}`,
                    }),
                ],
            }),
        ],
    });
}

/* STATISTICS */

function createStatistic(label, value, icon) {
    return el("div", {
        className: "stat-card",
        children: [
            el("div", {
                className: "stat-card-icon",
                children: [
                    createIcon(icon, { size: 24 }),
                ],
            }),

            el("strong", {
                className: "stat-card-value",
                text: value,
            }),

            el("span", {
                className: "stat-card-label",
                text: label,
            }),
        ],
    });
}

function createStatistics() {
    const statistics = user.getLibraryStatistics();

    return el("section", {
        className: "profile-statistics",
        children: [
            createStatistic(
                "Favorites",
                formatNumber(statistics.favorites),
                "heart"
            ),

            createStatistic(
                "Watchlist",
                formatNumber(statistics.watchlist),
                "bookmark"
            ),

            createStatistic(
                "Personal ratings",
                formatNumber(statistics.ratings),
                "star"
            ),

            createStatistic(
                "Average personal rating",
                formatRating(statistics.averageRating),
                "chart"
            ),
        ],
    });
}

/* PROFILE SETTINGS */

function createAccountSettings(profile, context, token) {
    const displayName = input(
        "profile-display-name",
        "Display name",
        "text",
        {
            value: profile.display_name,
            maxlength: 80,
            required: true,
            autocomplete: "nickname",
        }
    );

    const submit = button(
        "Save profile",
        "save",
        "primary",
        "submit"
    );

    const form = el("form", {
        className: "form",
        children: [
            displayName.element,
            submit,
        ],
    });

    form.addEventListener("submit", event => {
        event.preventDefault();

        void executeAction(submit, context, token, async () => {
            await auth.updateProfile({
                displayName: displayName.control.value,
                signal: context.signal ?? null,
            });

            if (!isCurrent(context, token)) {
                return;
            }

            showSuccess("Your profile has been updated.");

            refreshRoute();
        });
    });

    return panel("Account information", form);
}

/* GENRE PREFERENCES */

function createGenreSelector(genres, selected, label) {
    const values = new Set(selected);
    const controls = new Map();

    const chips = genres.map(genre => {
        const control = button(genre, "tag", "secondary");

        control.className = "chip";

        function update() {
            control.classList.toggle(
                "is-active",
                values.has(genre)
            );

            control.setAttribute(
                "aria-pressed",
                String(values.has(genre))
            );
        }

        control.addEventListener("click", () => {
            if (values.has(genre)) {
                values.delete(genre);
            } else {
                values.add(genre);
            }

            update();
        });

        controls.set(genre, control);

        update();

        return control;
    });

    return {
        values,

        element: el("div", {
            className: "preferences-section",
            children: [
                el("h3", {
                    className: "preferences-title",
                    text: label,
                }),

                el("div", {
                    className: "chip-group",
                    children: chips,
                }),
            ],
        }),

        setDisabled(disabled) {
            for (const control of controls.values()) {
                control.disabled = disabled;
            }
        },
    };
}

/* MOVIE PREFERENCES */

function createPreferences(genres, context, token) {
    const preferences = state.getPreferences() ?? {};

    const preferred = createGenreSelector(
        genres,
        preferences.favorite_genres ?? [],
        "Preferred genres"
    );

    const excluded = createGenreSelector(
        genres,
        preferences.excluded_genres ?? [],
        "Excluded genres"
    );

    const yearFrom = input(
        "preferences-year-from",
        "Release year from",
        "number",
        {
            min: 1800,
            max: 2100,
            value: preferences.year_from ?? "",
        }
    );

    const yearTo = input(
        "preferences-year-to",
        "Release year to",
        "number",
        {
            min: 1800,
            max: 2100,
            value: preferences.year_to ?? "",
        }
    );

    const minRating = input(
        "preferences-rating",
        "Minimum audience rating",
        "number",
        {
            min: 0.5,
            max: 5,
            step: "any",
            value: preferences.min_rating ?? "",
        }
    );

    const save = button(
        "Save preferences",
        "save",
        "primary",
        "submit"
    );

    const reset = button(
        "Reset preferences",
        "refresh",
        "secondary"
    );

    const fields = [
        yearFrom.control,
        yearTo.control,
        minRating.control,
    ];

    let pending = false;

    function setPending(value) {
        pending = value;

        preferred.setDisabled(value);
        excluded.setDisabled(value);

        for (const field of fields) {
            field.disabled = value;
        }

        save.disabled = value;
        reset.disabled = value;
    }

    function optionalNumber(control) {
        return control.value === ""
            ? null
            : Number(control.value);
    }

    const form = el("form", {
        className: "form",
        children: [
            preferred.element,
            excluded.element,

            el("div", {
                className: "form-row",
                children: [
                    yearFrom.element,
                    yearTo.element,
                    minRating.element,
                ],
            }),

            el("div", {
                className: "btn-group",
                children: [save, reset],
            }),
        ],
    });

    form.addEventListener("submit", async event => {
        event.preventDefault();

        if (pending || !isCurrent(context, token)) {
            return;
        }

        setPending(true);

        try {
            const preferences = {
                favoriteGenres: [...preferred.values],
                excludedGenres: [...excluded.values],
                yearFrom: optionalNumber(yearFrom.control),
                yearTo: optionalNumber(yearTo.control),
                minRating: optionalNumber(minRating.control),
            };

            // Report local validation failures before making an API request.
            try {
                user.buildPreferences(preferences);
            } catch (error) {
                if (error instanceof TypeError) {
                    showWarning(error.message);
                    return;
                }
                throw error;
            }

            await user.updatePreferences({
                ...preferences,
                signal: context.signal ?? null,
            });

            if (isCurrent(context, token)) {
                showSuccess("Your preferences have been saved.");
            }

        } catch (error) {
            if (
                error?.name !== "AbortError"
                && isCurrent(context, token)
            ) {
                showError(getAPIErrorMessage(error));
            }

        } finally {
            setPending(false);
        }
    });

    reset.addEventListener("click", async () => {
        if (pending || !isCurrent(context, token)) {
            return;
        }

        setPending(true);

        try {
            const confirmed = await confirmModal({
                title: "Reset preferences",
                message: "Remove all your saved movie preferences?",
                signal: context.signal ?? null,
            });

            if (!confirmed || !isCurrent(context, token)) {
                return;
            }

            await user.resetPreferences({
                signal: context.signal ?? null,
            });

            if (isCurrent(context, token)) {
                showSuccess("Your preferences have been reset.");

                refreshRoute();
            }

        } catch (error) {
            if (
                error?.name !== "AbortError"
                && isCurrent(context, token)
            ) {
                showError(getAPIErrorMessage(error));
            }

        } finally {
            setPending(false);
        }
    });

    return panel(
        "Movie preferences",

        el("p", {
            className: "panel-description",
            text:
                "Customize the genres, release years and ratings "
                + "used by your recommendation engine.",
        }),

        form
    );
}

/* CHANGE PASSWORD */

function createPasswordSettings(context, token) {
    const current = input(
        "current-password",
        "Current password",
        "password",
        {
            required: true,
            autocomplete: "current-password",
            maxlength: 128,
        }
    );

    const next = input(
        "new-password",
        "New password",
        "password",
        {
            required: true,
            minlength: 12,
            maxlength: 128,
            autocomplete: "new-password",
        }
    );

    const confirmation = input(
        "confirm-new-password",
        "Confirm new password",
        "password",
        {
            required: true,
            minlength: 12,
            maxlength: 128,
            autocomplete: "new-password",
        }
    );

    const submit = button(
        "Change password",
        "lock",
        "primary",
        "submit"
    );

    const form = el("form", {
        className: "form",
        children: [
            current.element,
            next.element,
            confirmation.element,
            submit,
        ],
    });

    form.addEventListener("submit", event => {
        event.preventDefault();

        if (next.control.value !== confirmation.control.value) {
            showWarning("The new passwords do not match.");
            return;
        }

        void executeAction(submit, context, token, async () => {
            const confirmed = await confirmModal({
                title: "Change password",
                message:
                    "Changing your password will revoke all active sessions.",
                signal: context.signal ?? null,
            });

            if (!confirmed || !isCurrent(context, token)) {
                return;
            }

            await auth.changePassword({
                currentPassword: current.control.value,
                newPassword: next.control.value,
                signal: context.signal ?? null,
            });

            form.reset();

            showSuccess("Password changed. Please sign in again.");

            navigate(ROUTES.LOGIN, { replace: true });
        });
    });

    return panel("Change password", form);
}

/* SESSION MANAGEMENT */

function createSessionSettings(context, token) {
    const logout = button(
        "Sign out",
        "logout",
        "secondary"
    );

    const logoutAll = button(
        "Sign out everywhere",
        "shield",
        "secondary"
    );

    logout.addEventListener("click", () => {
        void executeAction(logout, context, token, async () => {
            const result = await auth.logout();

            if (!result.serverConfirmed) {
                showWarning(
                    "Signed out locally. Remote session revocation could not be confirmed."
                );
            } else {
                showSuccess("You have been signed out.");
            }

            navigate(ROUTES.LOGIN, { replace: true });
        });
    });

    logoutAll.addEventListener("click", () => {
        void executeAction(logoutAll, context, token, async () => {
            const confirmed = await confirmModal({
                title: "Sign out everywhere",
                message:
                    "All active FRAMEO sessions will be revoked.",
                signal: context.signal ?? null,
            });

            if (!confirmed || !isCurrent(context, token)) {
                return;
            }

            await auth.logoutAll({
                signal: context.signal ?? null,
            });

            showSuccess("All sessions have been revoked.");

            navigate(ROUTES.LOGIN, { replace: true });
        });
    });

    return panel(
        "Session management",

        el("p", {
            className: "panel-description",
            text: "Manage your active authentication sessions.",
        }),

        el("div", {
            className: "btn-group",
            children: [logout, logoutAll],
        })
    );
}

/* ACCOUNT DELETION */

function createDangerZone(context, token) {
    const remove = button(
        "Delete account",
        "trash",
        "danger"
    );

    remove.addEventListener("click", () => {
        void executeAction(remove, context, token, async () => {
            const confirmed = await confirmDanger({
                title: "Delete account",
                message:
                    "Your account, preferences, ratings, favorites "
                    + "and watchlist will be permanently deleted.",
                confirmLabel: "Continue",
                signal: context.signal ?? null,
            });

            if (!confirmed || !isCurrent(context, token)) {
                return;
            }

            const password = input(
                "delete-account-password",
                "Confirm your password",
                "password",
                {
                    required: true,
                    autocomplete: "current-password",
                    maxlength: 128,
                }
            );

            const accepted = await openModal({
                title: "Confirm account deletion",
                message:
                    "Enter your password to permanently delete your account.",
                content: password.element,
                variant: "danger",
                confirmLabel: "Delete account",
                signal: context.signal ?? null,
            });

            if (!accepted || !isCurrent(context, token)) {
                password.control.value = "";
                return;
            }

            const value = password.control.value;

            password.control.value = "";

            await auth.deleteAccount({
                password: value,
                signal: context.signal ?? null,
            });

            showSuccess("Your account has been deleted.");

            navigate(ROUTES.HOME, { replace: true });
        });
    });

    return el("section", {
        className: "panel danger-zone",
        children: [
            el("h2", {
                className: "panel-title",
                text: "Danger zone",
            }),

            el("p", {
                className: "panel-description",
                text: "Account deletion cannot be undone.",
            }),

            remove,
        ],
    });
}

/* PUBLIC PROFILE PAGE */

export async function renderProfilePage(context = {}) {
    context.signal?.throwIfAborted();

    const main = requireElement("#main-content");

    if (!state.isAuthenticated()) {
        replaceContent(
            main,
            createAuthenticationRequiredState()
        );

        setBusy(main, false);
        return null;
    }

    const token = state.getSessionToken();

    setBusy(main, true);

    replaceContent(
        main,
        createLoadingState({
            title: "Loading your profile",
        })
    );

    try {
        const options = {
            signal: context.signal ?? null,
        };

        // Load the user library before other authenticated requests.
        await user.ensureLibraryLoaded(options);

        const [profile, genreResponse] = await Promise.all([
            auth.getProfile(options),
            getGenres(options),
        ]);

        if (!isCurrent(context, token)) {
            return null;
        }

        const genres = genreResponse.items.map(
            genre => genre.name
        );

        state.setCatalogGenres(genreResponse.items);

        const page = el("div", {
            className: "page-container page-enter",
            children: [
                createProfileHeader(profile),

                createStatistics(),

                panel(
                    "Your library",

                    el("div", {
                        className: "btn-group",
                        children: [
                            link(
                                "Favorites",
                                ROUTES.FAVORITES,
                                "heart"
                            ),

                            link(
                                "Watchlist",
                                ROUTES.WATCHLIST,
                                "bookmark"
                            ),

                            link(
                                "For You",
                                ROUTES.FOR_YOU,
                                "sparkles"
                            ),
                        ],
                    })
                ),

                el("div", {
                    className: "profile-settings",
                    children: [
                        createAccountSettings(
                            profile,
                            context,
                            token
                        ),

                        createPreferences(
                            genres,
                            context,
                            token
                        ),

                        createPasswordSettings(
                            context,
                            token
                        ),

                        createSessionSettings(
                            context,
                            token
                        ),

                        createDangerZone(
                            context,
                            token
                        ),
                    ],
                }),
            ],
        });

        replaceContent(main, page);

        return page;

    } catch (error) {
        if (
            error?.name !== "AbortError"
            && isCurrent(context, token)
        ) {
            replaceContent(
                main,
                createAPIErrorState(error, {
                    onRetry: refreshRoute,
                })
            );
        }

        return null;

    } finally {
        if (isCurrent(context, token)) {
            setBusy(main, false);
        }
    }
}

export const profilePage = Object.freeze({
    render: renderProfilePage,
});

export default profilePage;
