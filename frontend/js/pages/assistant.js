import { getMovieDetails } from "../services/movieService.js";

/* ============================================================
   FRAMEO — Intelligent Movie Discovery Platform
   Developed by CntrlZ
   ============================================================ */

import * as state from "../core/state.js";

import {
    askAssistant,
    validateQuery,
    getAIErrorMessage,
    getAIServiceStatus,
    getAIDisclosureNotice,
} from "../services/geminiService.js";

import {
    createElement,
    replaceContent,
    requireElement,
    setBusy,
} from "../utils/dom.js";

import { createIcon } from "../utils/icons.js";

import {
    createMovieGrid,
    activateMovieCollections,
    destroyMovieCollections,
} from "../components/movieCollection.js";

import {
    createTypingIndicator,
    setButtonLoading,
} from "../components/loading.js";

import {
    createAlert,
} from "../components/states.js";

import {
    showError,
    showWarning,
    showInfo,
} from "../components/toast.js";

import {
    confirmModal,
} from "../components/modal.js";

/* ============================================================
   ASSISTANT CONFIGURATION
   ============================================================ */

const MAX_QUERY_LENGTH =
    getAIServiceStatus().maximumQueryLength;

const MAX_RESULT_MOVIES = 8;

const SUGGESTIONS = Object.freeze([
    {
        icon: "film",
        title: "Discover a hidden gem",
        description: "Find something different.",
        query:
            "Recommend some underrated movies worth watching.",
    },

    {
        icon: "sparkles",
        title: "Find a movie for tonight",
        description: "Discover movies that match your mood.",
        query:
            "Recommend an entertaining science fiction movie for tonight.",
    },

    {
        icon: "brain",
        title: "Explore mind-bending stories",
        description: "Discover thought-provoking cinema.",
        query:
            "Recommend movies with complex stories and unexpected twists.",
    },

    {
        icon: "heart",
        title: "Something uplifting",
        description: "Find a feel-good movie.",
        query:
            "Recommend uplifting movies with heartwarming stories.",
    },
]);

/* ============================================================
   PAGE LIFECYCLE
   ============================================================ */

function isPageCurrent(context, page) {
    return (
        !context.signal?.aborted
        && page.isConnected
        && (
            typeof context.isCurrent !== "function"
            || context.isCurrent()
        )
    );
}

function scrollConversation(messages) {
    messages.scrollTop = messages.scrollHeight;
}

/* ============================================================
   ASSISTANT INTRODUCTION
   ============================================================ */

function createAssistantIntro() {
    return createElement("header", {
        className: "assistant-intro",
        children: [
            createElement("div", {
                className: "assistant-logo",
                children: [
                    createIcon("sparkles", {
                        size: 40,
                    }),
                ],
            }),

            createElement("span", {
                className: "page-eyebrow",
                text: "Intelligent movie discovery",
            }),

            createElement("h1", {
                className: "assistant-title",
                text: "FRAMEO AI",
            }),

            createElement("p", {
                className: "assistant-description",
                text:
                    "Your personal cinematic assistant. "
                    + "Discover movies, explore recommendations "
                    + "and find your next favorite film.",
            }),
        ],
    });
}

/* ============================================================
   SUGGESTED PROMPTS
   ============================================================ */

function createSuggestions(onSelect) {
    return createElement("section", {
        className: "assistant-suggestions",
        attributes: {
            "aria-label": "Suggested movie questions",
        },

        children: SUGGESTIONS.map(suggestion => {
            const button = createElement("button", {
                className: "assistant-suggestion",
                attributes: {
                    type: "button",
                },

                children: [
                    createIcon(suggestion.icon, {
                        size: 25,
                    }),

                    createElement("strong", {
                        className: "assistant-suggestion-title",
                        text: suggestion.title,
                    }),

                    createElement("span", {
                        className: "assistant-suggestion-description",
                        text: suggestion.description,
                    }),
                ],
            });

            button.addEventListener("click", () => {
                onSelect(suggestion.query);
            });

            return button;
        }),
    });
}

/* ============================================================
   CHAT MESSAGES
   ============================================================ */

function createChatMessage(message) {
    const isUser = message.role === "user";

    return createElement("article", {
        className:
            `chat-message chat-message-${message.role}`,

        attributes: {
            "aria-label":
                isUser ? "Your message" : "FRAMEO AI response",
        },

        children: [
            createElement("div", {
                className: "chat-avatar",
                attributes: {
                    "aria-hidden": "true",
                },

                children: [
                    createIcon(
                        isUser ? "user" : "sparkles",
                        {
                            size: 20,
                        }
                    ),
                ],
            }),

            createElement("div", {
                className: "chat-bubble",

                // Render AI responses as plain text.
                text: message.content,
            }),
        ],
    });
}

/* ============================================================
   WELCOME MESSAGE
   ============================================================ */

function createWelcomeMessage() {
    return createChatMessage({
        role: "assistant",

        content:
            "Hi! I'm FRAMEO AI, your cinematic discovery assistant. "
            + "Tell me what kind of movie you feel like watching, "
            + "or ask me for recommendations based on your interests.",
    });
}

/* ============================================================
   AI RESPONSE NORMALIZATION
   ============================================================ */

function extractResponseText(response) {
    const candidates = [
        response.answer,
        response.response,
        response.message,
        response.content,
        response.reply,
        response.response_text,
    ];

    for (const candidate of candidates) {
        if (
            typeof candidate === "string"
            && candidate.trim()
        ) {
            return candidate.trim();
        }
    }

    throw new Error(
        "The AI service returned no readable response."
    );
}

function extractResponseMovieIds(response) {
    return [
        ...new Set(
            (response.recommended_movie_ids ?? []).filter(
                id => Number.isSafeInteger(id) && id > 0
            )
        )
    ].slice(0, MAX_RESULT_MOVIES);
}

async function fetchResultMovies(movieIds, signal = null) {
    if (!movieIds.length) {
        return [];
    }

    const results = await Promise.allSettled(
        movieIds.map(movieId =>
            getMovieDetails(movieId, { signal })
        )
    );

    signal?.throwIfAborted();

    return results
        .filter(result => result.status === "fulfilled")
        .map(result => result.value);
}

/* ============================================================
   AI MOVIE RESULTS
   ============================================================ */

function renderMovieResults(layout, movies, context) {
    destroyMovieCollections(layout.movieResults);

    replaceContent(layout.movieResults);

    if (!movies.length) {
        layout.movieResults.hidden = true;
        return;
    }

    const collection = createMovieGrid(movies, {
        title: "Movies suggested by FRAMEO AI",

        showFavorite: true,

        showRecommendation: false,

        loadArtwork: true,

        signal: context.signal ?? null,
    });

    layout.movieResults.hidden = false;

    replaceContent(
        layout.movieResults,
        collection
    );

    activateMovieCollections(
        layout.movieResults
    );
}

// Restore from catalog IDs, never from a second Gemini request.
async function restoreMovieResults(layout, context) {
    const { resultMovieIds, resultMovies, resultVersion } =
        state.getAssistantState();
    const expectedToken = state.getSessionToken();
    renderMovieResults(layout, resultMovies, context);
    const cachedIds = new Set(resultMovies.map(movie => movie.movie_id));
    const missingIds = resultMovieIds.filter(id => !cachedIds.has(id));
    if (!missingIds.length) return;

    try {
        const fetched = await fetchResultMovies(missingIds, context.signal ?? null);
        if (!isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken) return;
        if (state.setAssistantResultMovies(resultVersion, [...resultMovies, ...fetched])) {
            renderMovieResults(layout, state.getAssistantState().resultMovies, context);
        }
    } catch (error) {
        if (error?.name !== "AbortError") {
            console.warn("[FRAMEO] Unable to restore assistant movie details.");
        }
    }
}

/* ============================================================
   CONVERSATION HISTORY
   ============================================================ */

function renderConversation(layout) {
    const { messages } = state.getAssistantState();

    const elements = messages.length

        ? messages.map(createChatMessage)

        : [createWelcomeMessage()];

    replaceContent(
        layout.messages,
        elements
    );

    layout.suggestions.hidden =
        messages.length > 0;

    scrollConversation(layout.messages);
}

/* ============================================================
   CHAT HEADER
   ============================================================ */

function createChatHeader() {
    const clearButton = createElement("button", {
        className: "btn btn-ghost btn-sm",

        attributes: {
            type: "button",
            title: "Clear conversation",
            "aria-label": "Clear conversation",
        },

        children: [
            createIcon("trash", {
                size: 18,
            }),

            createElement("span", {
                text: "Clear chat",
            }),
        ],
    });

    const element = createElement("header", {
        className: "assistant-chat-header",

        children: [
            createElement("div", {
                className: "assistant-chat-identity",

                children: [
                    createIcon("robot", {
                        size: 25,
                    }),

                    createElement("div", {
                        children: [
                            createElement("strong", {
                                className: "assistant-chat-name",
                                text: "FRAMEO AI",
                            }),

                            createElement("p", {
                                className: "form-help",
                                text: "Powered by Google Gemini",
                            }),
                        ],
                    }),
                ],
            }),

            clearButton,
        ],
    });

    return {
        element,
        clearButton,
    };
}

/* ============================================================
   MESSAGE COMPOSER
   ============================================================ */

function createComposer() {
    const input = createElement("textarea", {
        className: "assistant-input",

        attributes: {
            id: "assistant-query",
            name: "query",

            placeholder: "Ask me about movies...",

            maxlength: MAX_QUERY_LENGTH,

            required: true,

            "aria-label": "Your movie question",

            autocomplete: "off",
        },
    });

    input.rows = 2;

    const sendButton = createElement("button", {
        className: "btn btn-primary assistant-send",

        attributes: {
            type: "submit",
            "aria-label": "Send message",
        },

        children: [
            createIcon("send", {
                size: 20,
            }),

            createElement("span", {
                text: "Send",
            }),
        ],
    });

    const counter = createElement("span", {
        className: "form-help",
        text: `0 / ${MAX_QUERY_LENGTH}`,
    });

    const preferencesCheckbox = createElement("input", {
        attributes: {
            id: "assistant-use-preferences",
            type: "checkbox",
            checked: false,
        },
    });

    const preferenceControl = createElement("label", {
        className: "checkbox-label",

        children: [
            preferencesCheckbox,

            createElement("span", {
                text: "Use my saved movie preferences",
            }),
        ],
    });

    preferenceControl.hidden =
        !state.isAuthenticated();

    const form = createElement("form", {
        className: "assistant-composer",

        children: [
            preferenceControl,

            createElement("div", {
                className: "assistant-input-row",

                children: [
                    input,
                    sendButton,
                ],
            }),

            counter,

            createElement("p", {
                className: "assistant-disclosure",
                text: getAIDisclosureNotice(),
            }),
        ],
    });

    function updateCounter() {
        counter.textContent =
            `${input.value.length} / ${MAX_QUERY_LENGTH}`;

        input.setCustomValidity("");
    }

    input.addEventListener(
        "input",
        updateCounter
    );

    input.addEventListener("keydown", event => {
        if (
            event.key === "Enter"
            && !event.shiftKey
            && !event.isComposing
            && !sendButton.disabled
        ) {
            event.preventDefault();

            form.requestSubmit();
        }
    });

    return {
        element: form,
        input,
        sendButton,
        counter,
        preferencesCheckbox,
        preferenceControl,
        updateCounter,
    };
}

/* ============================================================
   PAGE STRUCTURE
   ============================================================ */

function createAssistantLayout() {
    const composer = createComposer();

    const chatHeader = createChatHeader();

    const suggestions = createSuggestions(query => {
        if (composer.input.disabled) {
            return;
        }

        composer.input.value = query;

        composer.updateCounter();

        composer.input.focus();
    });

    const messages = createElement("div", {
        className: "assistant-chat-messages",

        attributes: {
            role: "log",
            "aria-label": "Conversation with FRAMEO AI",
            "aria-live": "polite",
            "aria-relevant": "additions",
        },
    });

    const typing = createElement("div");

    const notice = createElement("div");

    const movieResults = createElement("div", {
        className: "assistant-movie-results",

        attributes: {
            hidden: true,
        },
    });

    const chat = createElement("section", {
        className: "assistant-chat",

        children: [
            chatHeader.element,

            messages,

            typing,

            notice,

            composer.element,
        ],
    });

    const page = createElement("div", {
        className: "page-container assistant-page page-enter",

        children: [
            createAssistantIntro(),

            suggestions,

            chat,

            movieResults,
        ],
    });

    return {
        page,
        suggestions,
        messages,
        typing,
        notice,
        movieResults,
        composer,
        clearButton: chatHeader.clearButton,
        pending: false,
    };
}

/* ============================================================
   REQUEST STATE MANAGEMENT
   ============================================================ */

function setRequestPending(layout, pending) {
    layout.pending = pending;

    layout.composer.input.disabled = pending;

    layout.clearButton.disabled = pending;

    layout.composer.preferencesCheckbox.disabled =
        pending;

    for (const button of layout.suggestions.querySelectorAll(
        "button"
    )) {
        button.disabled = pending;
    }

    setButtonLoading(
        layout.composer.sendButton,
        pending,
        {
            label: "Thinking...",
        }
    );

    setBusy(layout.messages, pending);

    replaceContent(
        layout.typing,

        pending
            ? createTypingIndicator()
            : null
    );
}

/* ============================================================
   AI REQUEST VALIDATION
   ============================================================ */

function canSendMessage() {
    const status = getAIServiceStatus();

    if (status.isBusy) {
        showWarning(
            "An AI request is already in progress."
        );

        return false;
    }

    if (!status.canRequest) {
        showWarning(
            `Please try again in ${status.retryAfter} seconds.`
        );

        return false;
    }

    return true;
}

/* ============================================================
   SEND MESSAGE
   ============================================================ */

async function sendMessage(layout, context) {
    if (
        layout.pending
        || !isPageCurrent(context, layout.page)
        || !canSendMessage()
    ) {
        return;
    }

    let query;

    try {
        query = validateQuery(
            layout.composer.input.value
        );

    } catch (error) {
        layout.composer.input.setCustomValidity(
            error.message
        );

        layout.composer.input.reportValidity();

        return;
    }

    const expectedToken =
        state.getSessionToken();

    const history =
        state.getAssistantState().messages;

    const usePreferences =
        state.isAuthenticated()
        && layout.composer.preferencesCheckbox.checked;

    const preferences = usePreferences

        ? state.getPreferences()

        : undefined;

    state.addAssistantMessage({
        role: "user",
        content: query,
    });

    renderConversation(layout);

    layout.composer.input.value = "";

    layout.composer.updateCounter();

    replaceContent(layout.notice);

    state.setAssistantLoading(true);

    setRequestPending(layout, true);

    try {
        const response = await askAssistant(
            query,

            {
                history,

                preferences,

                spoilerFree: true,

                signal: context.signal ?? null,
            }
        );

        if (
            !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return;
        }

        const answer =
            extractResponseText(response);

        state.addAssistantMessage({
            role: "assistant",
            content: answer,
            resultMovieIds: extractResponseMovieIds(response),
        });

        layout.messages.appendChild(
            createChatMessage({
                role: "assistant",
                content: answer,
            })
        );

        // Display the answer immediately; catalog details load afterward.
        replaceContent(layout.typing);
        setBusy(layout.messages, false);
        scrollConversation(layout.messages);
        await restoreMovieResults(layout, context);

    } catch (error) {
        if (
            error?.name === "AbortError"
            || !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return;
        }

        replaceContent(
            layout.notice,

            createAlert({
                variant: "error",

                title: "AI response unavailable",

                message: getAIErrorMessage(error),
            })
        );

        // Preserve the user's question for manual retry.

        layout.composer.input.value = query;

        layout.composer.updateCounter();

    } finally {
        if (
            isPageCurrent(context, layout.page)
            && state.getSessionToken() === expectedToken
        ) {
            state.setAssistantLoading(false);

            setRequestPending(layout, false);

            layout.composer.input.focus();

            scrollConversation(layout.messages);
        }
    }
}

/* ============================================================
   CLEAR CONVERSATION
   ============================================================ */

async function clearConversation(layout, context) {
    if (
        layout.pending
        || !isPageCurrent(context, layout.page)
    ) {
        return;
    }

    const expectedToken =
        state.getSessionToken();

    try {
        const confirmed = await confirmModal({
            title: "Clear conversation",

            message:
                "Do you want to clear your current AI conversation?",

            confirmLabel: "Clear chat",

            signal: context.signal ?? null,
        });

        if (
            !confirmed
            || !isPageCurrent(context, layout.page)
            || state.getSessionToken() !== expectedToken
        ) {
            return;
        }

        state.clearAssistantHistory();

        destroyMovieCollections(layout.movieResults);

        replaceContent(layout.movieResults);

        replaceContent(layout.notice);

        layout.movieResults.hidden = true;

        layout.composer.input.value = "";

        layout.composer.updateCounter();

        renderConversation(layout);

        showInfo("Conversation cleared.");

    } catch (error) {
        if (
            error?.name !== "AbortError"
            && isPageCurrent(context, layout.page)
        ) {
            showError(
                "The conversation could not be cleared."
            );
        }
    }
}

/* ============================================================
   PAGE EVENT MANAGEMENT
   ============================================================ */

function registerPageEvents(layout, context) {
    layout.composer.element.addEventListener(
        "submit",

        event => {
            event.preventDefault();

            void sendMessage(layout, context);
        }
    );

    layout.clearButton.addEventListener(
        "click",

        () => {
            void clearConversation(layout, context);
        }
    );

    let previousToken = state.getSessionToken();
    const unsubscribe = state.subscribe(
        (snapshot, section) => {
            if (
                section !== "auth"
                || !isPageCurrent(context, layout.page)
            ) {
                return;
            }

            const currentToken = state.getSessionToken();
            if (currentToken === previousToken) return;
            previousToken = currentToken;

            layout.composer.preferenceControl.hidden =
                !state.isAuthenticated();

            layout.composer.preferencesCheckbox.checked =
                false;

            destroyMovieCollections(
                layout.movieResults
            );

            replaceContent(layout.movieResults);

            replaceContent(layout.notice);

            layout.movieResults.hidden = true;

            state.setAssistantLoading(false);

            setRequestPending(layout, false);

            renderConversation(layout);

            void restoreMovieResults(layout, context);
        }
    );

    context.signal?.addEventListener(
        "abort",

        () => {
            unsubscribe();

            if (layout.pending) {
                state.setAssistantLoading(false);
            }

            destroyMovieCollections(
                layout.movieResults
            );
        },

        {
            once: true,
        }
    );
}

/* ============================================================
   PUBLIC ASSISTANT PAGE HANDLER
   ============================================================ */

export async function renderAssistantPage(context = {}) {
    context.signal?.throwIfAborted();

    const main = requireElement("#main-content");

    destroyMovieCollections(main);

    const layout = createAssistantLayout();

    replaceContent(
        main,
        layout.page
    );

    state.setAssistantLoading(false);

    renderConversation(layout);

    registerPageEvents(layout, context);

    void restoreMovieResults(layout, context);

    setBusy(main, false);

    return layout.page;
}

/* ============================================================
   PUBLIC ASSISTANT PAGE MODULE
   ============================================================ */

export const assistantPage = Object.freeze({
    render: renderAssistantPage,
});

export default assistantPage;
