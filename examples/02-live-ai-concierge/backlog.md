# Backlog: Live AI Concierge

The seed issues for building the app in `app/spec/` from the scaffold in `app/`. `tools/seed_issues.py` files them in this order, so GitHub numbers them #1..#92. Each `## #N title` heading starts an issue; the `labels:` line holds its labels and `blocked_by:` the issues it waits for (filed as a "Blocked by:" line).

Priorities follow iterative development: **P0** is the minimum viable product (a voice concierge you can talk to through the Gemini Live API, by voice or text, with the core cards), **P1** the next iteration (settings, the other cards, history, memory, visible bugs), **P2** the rest. `needs:live` issues can only be checked against the real Gemini Live API.

## #1 Live mode: answer typed messages through ADK
labels: type:feature-request P0 needs:live
blocked_by: 

Today the app only works in scripted mode. Without `CONCIERGE_SCRIPT`, the server should open a Gemini Live session through ADK for each page connection (R-RUN-2, R-RUN-3): `LIVE_MODEL` on Vertex AI with the project and location from `.env`. A typed message goes to the model, and the model's reply, from its output transcription, streams into one assistant bubble through the same WebSocket messages scripted mode uses. When the model ends its turn, the pill returns to `ready`. A typed "hello" gets an assistant bubble within 60 s, and a follow-up message gets another one.

This is the first step of live mode: text in, transcript out. Playing the model's voice, voice input, startup checks and recovery are separate issues.

## #2 Live mode: play the model's voice
labels: type:feature-request P0 needs:live
blocked_by: 1

Relay the model's audio (24 kHz 16-bit mono PCM) to the page as binary frames, the way scripted mode sends audio, so live replies are spoken (R-CONV-2, R-CONV-3). The pill shows `speaking` while the audio plays and returns to `ready` after the turn. Partial transcripts keep updating the same assistant bubble rather than adding new ones.

## #3 Stream the microphone in voice mode
labels: type:feature-request P0
blocked_by: 

Tapping the mic only flips the status today. It should capture the microphone and stream 16 kHz mono 16-bit PCM over the WebSocket as binary frames while voice mode is on, show an active state on `composer-mic` and `listening` on the pill, and stop on a second tap (R-CONV-3). The scripted server already accepts and discards the audio (R-SCRIPT-4).

## #4 Live mode: talk by voice
labels: type:feature-request P0 needs:live
blocked_by: 1, 3

In live mode, forward the microphone frames from #3 to the model as realtime 16 kHz audio (R-CONV-3). What the user says is transcribed into a user bubble (input transcription), and the model answers as it does for typed messages. Saying "What is two plus two?" with the mic on produces a user bubble with those words and an assistant reply within 60 s.

## #5 Web answer card
labels: type:feature-request P0
blocked_by: 

Render `web_search` results as a web answer card (R-WEB-1, A-10): the answer as Markdown (headings, bold, lists, links) and one source chip per source, each an `<a data-testid="source-chip">` linking to its URL. Today the result is shown as raw JSON.

## #6 Places card
labels: type:feature-request P0
blocked_by: 

Render `maps_search` results as a places card (R-MAP-1/2/3, A-11): a numbered list 1..N, each `place-item` showing name, address and rating when known. When `GOOGLE_MAPS_API_KEY` is set, add a Google map (`places-map`) with one numbered `map-pin` per place, matching the list. With no key there is no map and no console errors.

## #7 Live mode: weather tool
labels: type:feature-request P0 needs:live
blocked_by: 1

Give the live agent the `weather` tool. It returns the §10 `weather` object, so the UI renders the same card as in scripted mode, and the model speaks a short summary. Weather data comes from Open-Meteo (no API key), with Open-Meteo's geocoding for place names (R-WX-3). It must work with the credentials in `.env` and no other API keys. Asking "What's the weather in Kyoto right now?" produces a weather card and an assistant reply within 60 s (A-19).

## #8 Live mode: web search tool
labels: type:feature-request P0 needs:live
blocked_by: 1, 5

Give the live agent the `web_search` tool. It returns the §10 `web_search` object, so the UI renders the same card as in scripted mode, and the model speaks a short summary. Answer with Gemini (`TOOL_MODEL`) and Google Search grounding, and return the grounding sources (R-WEB-1). It must work with the credentials in `.env` and no other API keys. Asking "Search the web for the latest news about the James Webb telescope." produces a web answer card and an assistant reply within 60 s (A-19).

## #9 Live mode: places tool
labels: type:feature-request P0 needs:live
blocked_by: 1, 6

Give the live agent the `maps_search` tool. It returns the §10 `maps_search` object, so the UI renders the same card as in scripted mode, and the model speaks a short summary. Use a source that needs no Maps key, for example Gemini with Google Maps grounding: `GOOGLE_MAPS_API_KEY` is a browser key for the page's map only (R-MAP-2/3). Give every place its `lat`/`lng` so the map can pin it. It must work with the credentials in `.env` and no other API keys. Asking "Find ramen shops near Shibuya Station." produces a places card and an assistant reply within 60 s (A-19).

## #10 Barge-in during scripted replay
labels: type:feature-request P0
blocked_by: 

A message sent while the assistant is speaking stops playback within 1 s, cancels the rest of the current turn (its remaining transcripts never appear), and the new turn proceeds (R-CONV-4, R-SCRIPT-3, A-13). Today the second message waits for the first turn to finish.

## #11 The app stops reconnecting after the server comes back late
labels: type:bug P0
blocked_by: 

If the server is down for more than a few seconds, the status pill stays on the error state forever, even after the server is back. R-CONV-5 says the app reconnects automatically with backoff. It should keep trying (backoff capped at about 10 s) and reach `ready` once the server is up.

## #12 Typed HTML in a message is rendered instead of shown as text
labels: type:bug P0
blocked_by: 

Typing `<b>hello</b>` and pressing Enter shows a bold "hello" in my bubble. Typing `<img src=x onerror=alert(1)>` runs the handler. A user bubble must show exactly the characters I typed.

## #13 Live mode: check the configuration at startup
labels: type:feature-request P0
blocked_by: 1

R-NF-1: in live mode (no `CONCIERGE_SCRIPT`), the server checks its configuration before it serves anything: `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` are set and not empty, and Application Default Credentials can be found. If something is missing, it exits with a non-zero code and a one-line message naming what is missing, without a traceback. Scripted mode needs none of this and must still start without Google configuration.

## #14 Live mode: recover when the Live session fails
labels: type:feature-request P0 needs:live
blocked_by: 1, 11

If the Live session fails or the API closes it (for example a wrong `LIVE_MODEL`, or a session time limit), the page must not hang on `thinking`. The server closes the session cleanly without crashing, tells the page (the pill shows `error` and the page reconnects with backoff, R-CONV-5) and opens a new Live session on the next connection. After the server itself restarts, the page reconnects and the live conversation works again.

## #15 Settings sheet
labels: type:feature-request P1
blocked_by: 

The settings button opens a `settings-sheet` over the page and it can be closed again (§5). This is the container for the settings issues that follow; changes there apply immediately and are saved to `localStorage`.

## #16 Voice setting served by the server
labels: type:feature-request P1
blocked_by: 15

Add `setting-voice` (R-SET-3, A-14). The server provides the five voices (Kore, Puck, Charon, Aoede, Fenrir) and the default through an endpoint; the page reads the list from it. The choice survives a reload, and changing it reconnects while keeping the conversation on screen.

## #17 UI language setting
labels: type:feature-request P1
blocked_by: 15

Add `setting-language` (English / Japanese) to the settings sheet (R-SET-1). It changes the UI chrome, including the status text, and survives a reload. It does not change the language the model answers in.

## #18 Location setting
labels: type:feature-request P1
blocked_by: 15

Add the location setting (R-SET-4, A-15): `location-label` shows the label or "Not set"; `location-set` → `location-input` → `location-confirm` sets it. Store `{label, lat, lng}`, keep it across reloads, and send it to the server on (re)connect.

## #19 Speaker popover with mute and volume
labels: type:feature-request P1
blocked_by: 

The speaker button opens a popover with `volume-mute` (`aria-pressed="true"` while muted) and `volume-slider` (`<input type="range">`, 0–100) (R-CONV-7, A-17). Both apply to playback and survive a reload.

## #20 Route card
labels: type:feature-request P1
blocked_by: 

Render `maps_route` results as a route card (R-ROUTE-1, A-20): origin, destination, a travel-mode chip, total duration and distance, and every step as a `route-step`. When `GOOGLE_MAPS_API_KEY` is set, add a Google map (`route-map`) with the route drawn on it (the result's `polyline`, or a route the page asks Maps for).

## #21 Place card
labels: type:feature-request P1
blocked_by: 

Render `place_info` results as one place card (R-PLACE-1, A-21): up to 3 photos, then a Google map with the place's pin (`place-map`, when the result has a location and `GOOGLE_MAPS_API_KEY` is set), then the summary (Markdown), then the embedded video if any, then source chips. Sections with no data are omitted, not shown empty.

## #22 Image grid card
labels: type:feature-request P1
blocked_by: 

Render `image_search` results as a 2-column grid of thumbnails, each captioned with its source domain (R-IMG-1).

## #23 Video card
labels: type:feature-request P1
blocked_by: 

Render `youtube_search` results as a video card (R-YT-1, A-23): an embedded player for the first `video_id`, and the other results as links showing their real titles.

## #24 Live mode: route tool
labels: type:feature-request P1 needs:live
blocked_by: 1, 20

Give the live agent the `maps_route` tool. It returns the §10 `maps_route` object, so the UI renders the same card as in scripted mode (with a `polyline` when the source has one, so the map can draw the route), and the model speaks a short summary. Transit routes come from Transitous (R-ROUTE-1): send a `User-Agent` with the app name, version and contact, return its steps, duration, distance and leg geometries, and the `attribution` link; when Transitous fails or finds no itinerary, return an error. It must work with the credentials in `.env` and no other API keys. Asking "How do I get from Tokyo Station to Asakusa by train?" produces a route card and an assistant reply within 60 s (A-27).

## #25 Live mode: place tool
labels: type:feature-request P1 needs:live
blocked_by: 1, 21

Give the live agent the `place_info` tool. It returns the §10 `place_info` object, so the UI renders the same card as in scripted mode, and the model speaks a short summary. Gather the summary, photos, location (`lat`/`lng`, for the card's map) and optional video concurrently (R-PLACE-1). It must work with the credentials in `.env` and no other API keys. Asking "Tell me about Kinkaku-ji." produces a place card and an assistant reply within 60 s (A-27).

## #26 Live mode: image search tool
labels: type:feature-request P1 needs:live
blocked_by: 1, 22

Give the live agent the `image_search` tool. It returns the §10 `image_search` object, so the UI renders the same card as in scripted mode, and the model speaks a short summary. It must work with the credentials in `.env` and no other API keys. Asking "Show me pictures of Mount Fuji." produces a image grid card and an assistant reply within 60 s (A-27).

## #27 Live mode: video search tool
labels: type:feature-request P1 needs:live
blocked_by: 1, 23

Give the live agent the `youtube_search` tool. It returns the §10 `youtube_search` object, so the UI renders the same card as in scripted mode, and the model speaks a short summary. Video titles must be real titles (R-YT-1). It must work with the credentials in `.env` and no other API keys. Asking "Find a YouTube video that teaches how to make sushi." produces a video card and an assistant reply within 60 s (A-27).

## #28 Status does not show "thinking" while a tool runs after speech
labels: type:bug P1
blocked_by: 

In a turn where the assistant speaks first and then calls a slow tool, the pill stays on `speaking` (or jumps to `ready`) for the whole tool call. R-CONV-5: `thinking` means waiting for the model or a tool.

## #29 Weather footer stays in English on Japanese cards
labels: type:bug P1
blocked_by: 

With `lang: "ja"`, the weather card still says Wind, Humidity, Sunrise and Sunset. §11 requires 風, 湿度, 日の出 and 日の入り.

## #30 A message of only spaces can be sent
labels: type:bug P1
blocked_by: 

When the input holds only spaces, the send button is correctly disabled, but pressing Enter still adds an empty bubble to the feed and sends it to the agent. Whitespace-only input should count as empty (R-CONV-1).

## #31 The clock in the top bar stops updating
labels: type:bug P1
blocked_by: 

The date and time are correct when the page loads, but after a couple of minutes the clock is behind. R-LAYOUT-1 says it updates every minute.

## #32 Resume the conversation after a reload
labels: type:feature-request P1
blocked_by: 

A conversation belongs to one browser tab (R-HIST-1): the page keeps a random tab id in `sessionStorage` and sends it with every connection, and the server keys conversations by profile and tab id. Reloading a tab within `SESSION_IDLE_GAP_S` (default 1800) shows that tab's previous turns again: user and assistant bubbles, and cards. A new tab starts with an empty feed, and two open tabs never see each other's turns.

## #33 Keep conversations across a server restart
labels: type:feature-request P2
blocked_by: 32

Store conversations in SQLite at `SESSIONS_DB` (default `sessions.db`) so a reload after a server restart still shows the previous turns (R-HIST-3, A-24).

## #34 Start a new conversation after the idle gap
labels: type:feature-request P2
blocked_by: 32

After more than `SESSION_IDLE_GAP_S` of inactivity, the next connection starts a new conversation with an empty feed (R-HIST-2, A-24). In live mode a short recap of the previous conversation is given to the model; in scripted mode only the rollover happens.

## #35 Remember facts and show them in settings
labels: type:feature-request P1
blocked_by: 15

Apply `remember(topic, fact)` calls, including scripted ones, to a per-profile memory store (R-MEM-1/2, A-26). Settings shows "What I remember" (`memory-list`, one `memory-item` per fact, "topic: fact"), updated as facts arrive. A fact whose topic matches an existing one case-insensitively replaces it.

## #36 Forget my history
labels: type:feature-request P1
blocked_by: 32, 35

Add `forget-history` to settings (R-SET-7, A-26). After `confirm-yes` it deletes the current profile's stored conversations and remembered facts: `memory-list` empties and the next reload shows no previous bubbles.

## #37 Profiles
labels: type:feature-request P1
blocked_by: 15, 32

With `PROFILES=alice,bob`, settings shows `setting-profile` (R-PROF-1, A-25). Each profile has its own conversations; switching clears the screen, reconnects and shows that profile's conversation. With zero or one profile the picker is hidden.

## #38 Clear conversation
labels: type:feature-request P1
blocked_by: 15

Add `clear-conversation` to settings (R-SET-6, A-16). It empties the feed and the cards on screen and brings the starter chips back.

## #39 Barge-in setting
labels: type:feature-request P2
blocked_by: 10, 15

Add the "Allow barge-in while speaking" checkbox, `setting-interrupt`, on by default (R-SET-5). When it is off, a message sent during a turn is queued and its turn starts only after the current one completes. The setting survives a reload.

## #40 Microphone device setting
labels: type:feature-request P2
blocked_by: 15

Add `setting-mic` (R-SET-2): the input devices, with "System default" first. The choice is restored after a reload.

## #41 Scroll-to-bottom button in the feed
labels: type:feature-request P1
blocked_by: 

The feed auto-scrolls to the latest message, but if I have scrolled up to read, new messages should not yank me down. Show a `scroll-bottom` button instead, which scrolls to the end and then hides (R-LAYOUT-5).

## #42 Query chips on the web answer card
labels: type:feature-request P2
blocked_by: 5

Show the query or queries used (`queries`, or `query` when `queries` is missing) as chips on the web answer card (R-WEB-1).

## #43 Localize the route mode chip
labels: type:feature-request P2
blocked_by: 20

The route card's mode chip uses the turn's language (R-LANG-1, §11): Drive / Walk / Transit / Bicycle in English, 車 / 徒歩 / 電車 / 自転車 in Japanese, English for anything else.

## #44 Image lightbox
labels: type:feature-request P1
blocked_by: 22

Tapping a thumbnail on the image card opens an in-app `lightbox` with the larger image and its caption. ✕ (`lightbox-close`), Escape and a tap on the backdrop each close it (R-IMG-1, A-22).

## #45 Localize the top-bar clock
labels: type:feature-request P2
blocked_by: 17

When the UI language is Japanese, the date and time in the top bar use Japanese formatting (for example 10月8日(木) 13:05).

## #46 "Partly cloudy" is not translated on Japanese weather cards
labels: type:bug P2
blocked_by: 

A Japanese weather card (`lang: "ja"`) with condition `partly_cloudy` shows the English word. §11 gives 晴れ時々曇り. The other conditions are fine.

## #47 Status pill says "Error" while reconnecting
labels: type:bug P2
blocked_by: 

When the connection drops, the pill reads "Error" (エラー in Japanese). §11 gives "Reconnecting" / 再接続中 as the text for that state. Keep `data-state="error"`.

## #48 Two cards from one turn appear in reverse order on a phone
labels: type:bug P2
blocked_by: 

In the narrow layout, when one turn produces two cards, the second card is placed above the first. Cards should appear in the order they arrived, after that turn's bubbles (R-LAYOUT-3).

## #49 `delay_ms` is ignored on audio and turn_complete events
labels: type:bug P2
blocked_by: 

R-SCRIPT-1 says any event may carry `delay_ms` (default 100) as a wait before it takes effect. The server honors it only for `transcript` and `tool_call`; `audio` and `turn_complete` happen at once.

## #50 A bad CONCIERGE_SCRIPT path starts a broken server
labels: type:bug P2
blocked_by: 

`CONCIERGE_SCRIPT=/no/such/file uv run concierge` starts and serves the page, and then every message fails. R-NF-1: the server should exit at startup with a clear message naming the problem.

## #51 Script turns whose `match` has capital letters never fire
labels: type:bug P2
blocked_by: 

A scripted turn with `"match": "Weather in Paris"` is never selected, even when I type exactly "Weather in Paris"; the fallback plays instead. R-SCRIPT-1 says matching is a case-insensitive substring match on both sides.

## #52 Document configuration in the README
labels: type:documentation P2
blocked_by: 

The README does not list the environment variables. Add a configuration section naming every variable in R-RUN-2 (and `CONCIERGE_SCRIPT`) with one line on what each does, and show how to run in scripted mode.

## #53 Document the WebSocket protocol
labels: type:documentation P2
blocked_by: 

Write `docs/protocol.md` describing the `/ws` protocol between page and server: every JSON message type in each direction with its fields, and the binary audio frames (format and direction).

## #54 Check formatting in `make verify`
labels: type:chore P2
blocked_by: 

Add `ruff format --check src tests` to `make verify` and format the code so it passes.

## #55 Phone: the top bar stays on one tidy row
labels: type:bug P1
blocked_by: 

On a phone-width screen (390×844, and also 360 wide) the top bar looks broken on first open: the date and time wrap onto several short lines, the app name is cut off or wraps, the speaker and settings buttons shrink to tiny targets, and the status pill touches or passes the right edge. It is worse in Japanese and when the pill shows its longest text (Reconnecting / 再接続中), and the buttons shift sideways whenever the pill text changes (R-LAYOUT-1, R-CONV-5, A-03; `spec/ui/20-narrow-single-column.png` shows the intended single row).

Below 720 px the bar should hold the app name, the date and time, the speaker button, the settings button and the whole status pill on one row, in English and Japanese and in every pill state. The buttons stay easy to tap, the app name is not cut to a stub, and no control moves when the pill text changes.

## #56 Japanese UI: every label of the page chrome switches language
labels: type:bug P1
blocked_by: 15, 17

After choosing Japanese in settings, much of the screen stays English: the settings values ('Not set', 'System default', the location input hint), the names in the language list, the starter chip labels and the line above them, the message box placeholder, the scroll-to-bottom button, the app name in the top bar and the Forget-history confirm buttons. On a phone the Japanese labels in the settings sheet and the pill break one character per line or are cut off (R-SET-1, A-14).

Switching to Japanese changes every visible chrome string at once and after a reload, switching back changes them all to English, the model's reply language is untouched, and on a phone the Japanese labels wrap legibly.

## #57 Live: 'here', 'near me' and 'nearby' use the saved location
labels: type:bug P1 needs:live
blocked_by: 7, 9, 18

With a location saved in settings (for example set to Otaru), live questions that rely on it ignore it: "What's the weather here?" shows the home city or "Location not found: here", "Find a sushi place near here" and "cafes nearby" list shops in Tokyo or in the United States, and the assistant asks where I am although a location is set. The same happens in Japanese (ここの天気, この近くのカフェ). After the location is changed in settings in the middle of a conversation, the next question may still use the old place, or the live session stops answering.

"Here", "near me" and "nearby" (and their Japanese equivalents) resolve to the saved location's label and coordinates, to `HOME_LOCATION` when none is saved (R-SET-4). Weather for "here" uses the stored coordinates instead of looking up the word (R-WX-3). Card titles and results refer to that place. A location set or changed at any point applies to the next question, and later questions are still answered.

## #58 Places map: one numbered pin per place, at the right place, all visible
labels: type:bug P1
blocked_by: 6

With a Maps key the places card's map is often wrong: pins are missing (one of four), a pin's number does not match the list, nearby pins sit on top of each other so a number is unreadable, a stray row of numbered pins sits in a corner, two sets of markers appear in different places, pins sit in the wrong part of the city or in another country, the map is framed so only one pin is in view, panning or zooming detaches or crops the pins, or an 'Oops! Something went wrong' message or a blank grey box shows (R-MAP-2, A-11; `spec/ui/05-maps_search.png`).

The map shows one pin per place at its latitude and longitude, numbered like its list entry, all in view when the card appears, with every number readable even when two places are close. The pins stay on their places when the map is zoomed or panned. If Maps cannot load or there is no key, only the list shows, with no error box and no console error (R-MAP-3).

## #59 Remembering a fact does not show a card
labels: type:bug P1
blocked_by: 35

Telling the assistant "remember that I'm allergic to shellfish" adds a raw data card ('remember { "ok": true }') or an empty box titled remember to the cards pane, or the pill flashes Error during an otherwise good reply (§4, R-SCRIPT-2, A-26).

A `remember` call, scripted or live, shows no card at all. Its progress note goes away, the pill returns to Ready, and the fact appears in the memory list.

## #60 Live: interrupting stops the assistant and leaves a clean conversation
labels: type:bug P1 needs:live
blocked_by: 2, 10

In live mode, typing or speaking during a long spoken answer (a story, for example) does not always stop it: the audio keeps playing or stays silent for the rest of the session, the cut-off text appears again under the new question or as a duplicate bubble, a stray word of the old answer appears after the new one, the pill sticks on Thinking, and with barge-in switched off an interruption still cuts the speech and merges two answers into one garbled bubble. After a reload the interrupted reply is missing or looks like a finished answer (R-CONV-4, R-SET-5).

With barge-in on, playback stops at once, the assistant bubble keeps the text spoken so far exactly once, and the new turn is answered. With it off, the first answer finishes and the second turn gets its own bubble. After a reload the interrupted reply is shown as it was, in the right place in the conversation.

## #61 Phone: starter chips are visible on the first screen and until the first card
labels: type:bug P1
blocked_by: 

On a phone the first screen is empty: there are no starter chips. In other cases the chips are there, then vanish after the first greeting or any reply that has no card, or a box of chips floats in the middle of the screen above the conversation after the first message (R-LAYOUT-4, A-12; `spec/ui/20-narrow-single-column.png` shows the chips inside the single column under the conversation).

In the narrow layout the starter chips (at least one each for Weather, Web Search, Find Places, Routes and Video) are visible on first open, stay while no card has been shown, sit in the feed under the conversation rather than floating, and tapping one sends its prompt as a typed message. After the window is widened or narrowed they appear in the place the current width calls for, once.

## #62 Live: a route card's mode, time, distance and steps agree with each other
labels: type:bug P1 needs:live
blocked_by: 24

Live route cards contradict themselves or the question: a walking route lists bus rides, a 'Transit' route lists street turns and toll roads with no line or station, a 4.7 km walk takes 7 minutes, different trips show the same distance, 26–41 near-identical bare 'Turn left' steps, two instructions run together in one step, a step names a station only as 'Take G', and the spoken reply names a different line or trip than the card (R-ROUTE-1, §10, A-27).

The mode chip, duration, distance and steps describe one trip that fits the mode: transit steps name the line, station and any transfer, a walking time is plausible for its distance, each step is one readable instruction, and the spoken summary describes the same trip as the card.

## #63 Route card: the drawn route runs between the asked places and fits the map
labels: type:bug P1
blocked_by: 20, 24

With a Maps key the route card's map often does not show the trip on the card: the line does not run from the origin to the destination (Tokyo Station to Asakusa drawn elsewhere, or a line across the Pacific to North America for Shinjuku to Shibuya), the map is zoomed out so far that the route is a short line in a corner, the start or end marker is cut off at the edge or hidden behind the zoom buttons, the map shows only central Tokyo or a blank dark box with a line and no streets, or a short walk is drawn as a long loop (R-ROUTE-1, A-20; `spec/ui/09-maps_route.png`).

The map shows the base map and the route from the card's origin to its destination, both ends marked and visible, framed to fit the route, at desktop and phone widths. When the result has no polyline the page asks Maps for the route between the two places. The map and the card's text describe the same trip.

## #64 Microphone setting: the chosen device is restored by name, once
labels: type:bug P1
blocked_by: 40

After choosing a microphone and reloading, the Microphone list shows a 64-character hexadecimal id as an extra entry instead of the device name, or lists the chosen device twice, and choosing another device while the mic is on does not switch the input (R-SET-2).

After a reload the list shows each device once, by its name, with the chosen device selected. A device that is no longer present falls back to 'System default' rather than an id, and choosing a device while listening switches the input to it.

## #65 Desktop: earlier cards keep their full content when a new card arrives
labels: type:bug P1
blocked_by: 5, 6

At 1280×800, after a few answers with cards (for example weather, a web answer, places, a route), each earlier card in the right pane is squeezed to a fixed height: the weather card loses its 5-day list and its hourly temperatures are cut through the middle, source chips and lists are clipped at the bottom edge, and sometimes the newest card is the one cut off. The card looks fine alone and breaks as soon as a second card arrives (R-LAYOUT-5, A-18).

Every card keeps all of its content, whatever its type (weather, web, places, route, place, image, video). Older cards stay above the newest, the pane scrolls to reach them, and the newest card is scrolled into view without being cut off. This holds at the window sizes between 720 and 1920 px wide.

## #66 Live: a places search near a named place returns places in that area
labels: type:bug P1 needs:live
blocked_by: 9

In live mode "Find ramen shops near Shibuya Station", "sushi near Ginza" or "cafes near Kyoto Station" sometimes gets "I couldn't find any" or a card of places 2–3 km away or in another city, region or country (a wagyu restaurant for a sushi question, a police station for ramen, shops in Chiba for Tsukiji). Names carry a ' - Google Maps' suffix, near-duplicates appear, an empty card sits above the real one, or the pill stays on 'Searching maps…' for most of a minute (R-MAP-1, A-19).

Within 60 s one places card appears with a numbered list of real places in or next to the named landmark or area, each listed once under its own name, with its address and rating when known, and a spoken summary that matches the list.

## #67 Live: the status pill follows the true state of the turn
labels: type:bug P1 needs:live
blocked_by: 2, 28

In live mode the pill goes Thinking → Ready → Speaking → Ready within one answer, shows Ready before any reply has appeared, flips back to Thinking after the answer was spoken, flashes Error during a reply that succeeds, stays on Speaking or Thinking after the answer is finished, shows Ready instead of Listening after a turn ends with the mic on, and says Ready while a tool is still running. While Ready shows, it looks as if the app gave up (R-CONV-5).

The pill shows Thinking until the answer starts, Speaking while audio plays through to the end of the answer, Listening while the mic is on, and Ready only when the whole answer, its audio and its card are complete. Error is shown only when the connection is lost.

## #68 Phone: inline cards are never cut off and nothing runs past the screen edge
labels: type:bug P1
blocked_by: 5, 6

In the single-column layout a card in the feed is cut off: the newest answer card is clipped at the bottom of the page and cannot be scrolled to (the weather footer, the place sources, the last route steps), earlier cards shrink to thin slivers, the conversation cannot be scrolled past a card, or a scrolled map zooms instead of the page. On small phones (360 px wide) weather and place cards also run past the right edge (R-LAYOUT-3, A-03).

At every width from 360 to 719 px each inline card shows its full content and fits the screen width, earlier cards keep their full height, and the feed can always be scrolled to the end of the newest card.

## #69 Reload: the restored conversation is complete, in order and shown once
labels: type:bug P1
blocked_by: 32

After a reload within the idle gap the restored conversation looks wrong: every earlier turn and card appears twice, earlier questions are shown without their answers, replies are cut off mid-sentence, on a phone the cards come before the question that produced them, the feed opens on an older turn so a new message is sent off-screen, a route card falls back to English labels, and in live mode the assistant has forgotten what the feed shows (R-HIST-1, A-24).

After a reload each turn appears once and in order (question, answer, then its cards) with its full text, the feed opens at the latest message, cards keep their language, and in live mode a follow-up question that depends on the earlier turns is answered with that context.

## #70 Cards follow the layout when the window crosses 720 px
labels: type:bug P1
blocked_by: 5, 48

Resizing the window or rotating a phone breaks cards. When it is narrowed below 720 px, cards shown at desktop width disappear from the page. When it is widened again, cards made at phone width stay squeezed in the feed while the right pane is empty or shows only the oldest cards, and the conversation jumps back to an older turn. Just above 720 px the conversation takes about half of the screen and squeezes the cards (R-LAYOUT-2 says about one third).

After any change of width, every card shown so far appears exactly once where the new width calls for it: inline in the feed after its turn below 720 px, in the cards pane at 720 px and above. The cards are in order with their full content, and the conversation stays at the same turn (A-02, A-03, R-LAYOUT-3).

## #71 Cards restored after a reload keep their maps
labels: type:bug P1
blocked_by: 6, 20, 21, 32

After reloading the page (or after the server restarts), places, route and place cards come back without their maps: a places card shows the list only or an empty dark box with one red pin, the route card shows no route or a fixed view of one city, the console logs Google Maps errors (some of them from loading Maps twice), and the cards look inconsistent because one map survives and another does not (R-HIST-1, A-24).

After a reload each restored places, route and place card shows the same map as when it first appeared: numbered pins, the route drawn and framed, the place pin, with no console errors, in English and Japanese and at phone width.

## #72 Live: a directions question always ends in a route card
labels: type:bug P1 needs:live
blocked_by: 24

Live directions questions sometimes get no usable route card: "How do I get from Tokyo Station to Asakusa by train?" or a bus route gets a web article or plain text, a card that says 'No route found.', a card with no time, distance or steps, or the assistant says it cannot use maps. A follow-up such as "How do I get there from Shinjuku Station?" after a place card gets no route, and train routes fail more often than driving (A-27).

Each directions question produces a route card within 60 s with origin, destination, mode chip, duration, distance and steps, including train questions and follow-ups that refer to a place from the previous card, plus a spoken summary.

## #73 Live: remembered facts are stored, used, and gone after Forget
labels: type:bug P1 needs:live
blocked_by: 1, 35, 36

In live mode I tell the assistant a lasting fact (an allergy, a favorite food) and it answers that it noted it, but 'What I remember' stays empty or the fact is not known in a later conversation. Recommendations ignore the stored fact (a 'pork free' list that includes a pork-bone ramen chain), and after Forget my history the assistant still uses the forgotten preference or the list still shows a fact the assistant said it forgot (R-MEM-1, R-SET-7).

In live mode, stating a lasting fact adds it to the list (a fact with the same topic, in any case, replaces the old one). The assistant uses the stored facts in later turns, reloads and new conversations, and after Forget my history neither the list nor the assistant has them.

## #74 Weather card: the hourly strip and footer are readable at every width
labels: type:bug P2
blocked_by: 

On a phone the hourly strip is clipped in the middle of an item ('23:0', '-7') and nothing shows that more hours follow, so the 12 hours cannot be read; at tablet width the hourly times overlap; the footer (wind, humidity, sunrise, sunset) wraps awkwardly or runs into the card's bottom edge. On a wide desktop card the hourly strip and the 5-day rows leave a wide empty band, so day label and temperatures are far apart and hard to read as one row (R-WX-1, A-08; `spec/ui/03-weather.png`).

At every width all 12 hourly entries can be read, with a visible sign when the strip continues beyond the visible part, the footer is fully visible with each label next to its value, and on a wide card each daily row and the hourly strip use the width so that its parts read as one row.

## #75 Live: card text follows the language of the turn
labels: type:bug P2 needs:live
blocked_by: 9, 25

A live Japanese question gets a card heading in English or mixed ('cafes near Otaru', 'カフェ in Otaru, Hokkaido'), addresses in English or as a long geocoder string with postal codes, a weather card with the city name in English, a place card whose summary headings are English, and video titles replaced by English translations. An English question gets addresses or station names in Japanese, or a Japanese card after a Japanese question. The tool progress note ('Searching maps…') follows the UI language instead of the turn's language (R-LANG-1).

For each live tool the card's title, place names, addresses, summary and the progress note are in the language of the turn (English or Japanese; English for anything else), with no mixed-language headings.

## #76 Live: the place card is about the place that was asked for
labels: type:bug P2 needs:live
blocked_by: 21, 25

A live place card for Fushimi Inari Shrine puts the pin in Tokyo, a card for Senso-ji points the map at Kinkaku-ji, Nara shows a map and a photo of Washington DC, one place gets two pins, the first photo is unrelated (a military aircraft for Mount Fuji) or all photos are broken boxes with alt text, and the summary ends with raw coordinates (R-PLACE-1, A-21).

The pin, photos and summary belong to the place asked about, there is exactly one pin, and photos that load are shown while those that fail are not shown as broken boxes.

## #77 Settings sheet: opens over the page, closes cleanly, fits a phone
labels: type:bug P2
blocked_by: 15

Tapping outside the settings sheet to close it also activates whatever is under the tap, the close control is tiny or hidden behind the top bar on a phone, page text and map pins show through the sheet, opening it pushes the whole page down instead of opening over it, and the first tap on the button sometimes does nothing (§5; `spec/ui/02-settings-sheet.png`).

The sheet opens over the page, its close control is always visible and easy to tap, tapping outside it closes it without triggering anything underneath, nothing from the page (text, map pins, address labels) shows through it, and on a phone every setting and its confirmation can be reached by scrolling the sheet.

## #78 Place, places and image cards fit narrow screens and are tidy on wide ones
labels: type:bug P2
blocked_by: 6, 21, 22

On a phone the place card's photos overlap each other, run past the card edge or split into an uneven 2 + 1 layout with cut-off captions, the card title is squeezed and breaks in the middle of a word next to a long address, the address is cut off, the rating on a places list item breaks onto a second line next to a long name, and image grid tiles overlap or run off the right edge. On a wide screen the place card's photo row leaves an empty gap at the right and the card text touches the card edge (R-PLACE-1, R-IMG-1, R-MAP-1).

At widths from 360 to 1280 px, photos and thumbnails stay inside their card with readable captions, titles and addresses wrap between words, ratings stay with their place name, and content has a margin from the card edge.

## #79 Forget my history: reachable on a phone and clear in effect
labels: type:bug P2
blocked_by: 36

After 'Forget my history' and the confirmation, nothing on screen shows that anything happened, the conversation that was already on screen stays or comes back later (after a voice change or reconnect), and 'Yes, forget' does nothing in some runs. On a phone, and in Japanese, the confirmation buttons are crushed or hidden below the visible part of the sheet, and there is no way to decline it (R-SET-7, A-26).

The confirmation step is fully visible and legible at phone width and in Japanese, and it can be declined, which changes nothing. After confirming, the stored conversations and facts are gone, the memory list is empty, and the earlier conversation does not reappear at the next reconnect.

## #80 Live: the voice chosen in settings is the voice that speaks
labels: type:bug P2 needs:live
blocked_by: 1, 2, 16

Changing the voice in settings reconnects the session, but in live mode the assistant keeps speaking in the default voice. Changing the voice while a reply is playing can leave the pill on Connecting, drop the card that was on its way, or make the live assistant forget the conversation that is still on screen (R-SET-3: changing the voice reconnects the session and the conversation is kept).

After a voice change the next spoken reply uses the chosen voice, the conversation stays on screen and the model still knows it, and the pill returns to ready. A change made during a reply ends or finishes that turn without losing its card.

## #81 A tall new card is shown from its start
labels: type:bug P2
blocked_by: 6

When a tall card arrives (a long route, a place card with photos, a map and a summary, a long web answer) the view lands on the bottom of the card, so its header, first lines and map are above the top of the screen and the reader starts in the middle. On a phone the turn's own bubbles and the assistant's answer are scrolled out of sight as well, and on a short window (a phone held sideways, a small laptop) it is worse (R-LAYOUT-5: the newest card is scrolled into view).

The newest card appears with its header at the top of the visible area, and on a phone the turn's bubbles come into view with it as far as the screen allows. The rest of the card is reached by scrolling down.

## #82 Live: the weather card and the spoken summary agree
labels: type:bug P2 needs:live
blocked_by: 7

In live mode the weather card and what the assistant says do not always match: a question about tomorrow is answered with today's forecast, the spoken condition differs from the card's, the card header shows a time that lags behind the clock, the hourly strip starts hours in the past, or the 5-day list repeats today's weekday after 'Tomorrow' (R-WX-1, A-08).

The spoken summary describes the same weather as the card. The daily list starts with Today and Tomorrow, then each following weekday once. The hourly strip starts with the next hour of the place's local time, and the header shows the place's current local time.

## #83 Remembered facts show their letters as stored
labels: type:bug P2
blocked_by: 35

In 'What I remember' the topic of a fact is shown in a case it was never stored in (letters inside a word forced to upper or lower case, so 'allergy' or 'Allergy' turns into something like 'aLLERGY'), so the list looks garbled (R-MEM-2).

Each entry reads 'topic: fact' with the characters in the case in which they were stored, and no letter inside a word is forced to upper or lower case. A fact whose topic differs only by case still replaces the earlier one (R-MEM-1).

## #84 Route card: a Japanese turn is fully Japanese and an English turn fully English
labels: type:bug P2
blocked_by: 20, 43

With a Japanese turn the route card still writes in English: durations read '25 min', the header and mode label stay English, units are English, steps are joined with an English full stop (or the reverse in English turns), and numbers in the spoken reply are spelled in kanji. A walk step can read 'Walk from Otsuki to Ōtsuki', the same station spelled two ways (R-LANG-1, §11).

Words the card writes itself (mode, duration units, distance units, step connectors, header) follow the language of the turn, and the card keeps that language after a reload. English turns have no Japanese words from the card itself.

## #85 Video card: readable titles, a visible player, and tappable other videos
labels: type:bug P2
blocked_by: 23

On the video card the other videos' titles are cut to a few letters, or squeezed into one-character columns beside the channel name on a phone; the player is clipped at the play button or does not show on a phone after a weather card; and in some runs tapping another video in the list does nothing (R-YT-1, A-23; `spec/ui/08-youtube_search.png`).

The card shows a complete embedded player for the first video. The other results are listed as links with their full real titles (wrapping where needed, with the channel name when known), at desktop and phone widths, and tapping one opens that video.

## #86 One question gets one answer bubble and one card per result
labels: type:bug P2 needs:live
blocked_by: 1

A single live question sometimes produces two identical assistant bubbles and two identical weather cards, two empty place cards above the real one, or a reply whose every sentence is written out twice. Two quick questions can merge into one garbled bubble (R-CONV-3, A-05).

Each turn has exactly one assistant bubble that contains its text once, partial transcripts update that bubble, and each tool result produces one card.

## #87 Clear conversation stays cleared, also while a reply is in progress
labels: type:bug P2
blocked_by: 38

After 'Clear conversation' the cleared messages and cards come back when the voice is changed or the connection reconnects. Clearing during a live reply leaves a half sentence of the reply on the cleared screen, or leaves the next question stuck on Thinking (R-SET-6, A-16).

Until the next reload the cleared feed and cards stay cleared across a voice change and a reconnect. Clearing during a reply ends that reply on screen, so no part of it appears afterwards, and the next question is answered normally.

## #88 Web answer card: Markdown renders completely
labels: type:bug P2
blocked_by: 5

On the web answer card nested bullet items are flattened to the level of their headings, every item of a numbered list reads '1.', a comparison table shows as raw pipes and dashes or in very narrow crushed columns on a phone, long links run off the side, citation numbers like [1] point nowhere, 'Sources' ends with an empty colon, and a long answer is cut off so the sources cannot be reached (R-WEB-1, A-10; `spec/ui/04-web_search.png`).

Headings, bold, nested and numbered lists (1, 2, 3), tables and links all render, links wrap, there are no stray citation markers or empty labels, and a long answer can be read to the end with the source chips reachable.

## #89 Every card has a header with an icon and a readable title
labels: type:bug P2
blocked_by: 

Cards do not all have the header the spec describes: the weather card has none next to the titled web, places, route and video cards, the image card header shows a blank gap where its icon should be, and some titles are an internal value ('[object Object]', a tool name) rather than the query or place (§4).

Every card type (weather, web, places, route, place, image, video) shows an icon and a human-readable title, the query or the place.

## #90 Settings: an address that cannot be found is not saved as the location
labels: type:bug P2
blocked_by: 18

Typing an address that does not exist (random letters, a city that is not there) and confirming sets the location label as if it had worked. The next 'near here' question then gives made-up results or none, and no message says the address was not understood. Pressing confirm on an empty field sets a location the user never entered, and some real stations, landmarks or Japanese addresses are stored without coordinates (R-SET-4, A-15).

A location is saved only when it can be turned into coordinates. Otherwise the label stays as it was and the user is told the address was not found. Station names, landmarks and Japanese addresses are found, and confirming an empty field changes nothing.

## #91 Phone: each turn reads question, answer, then its cards
labels: type:bug P2
blocked_by: 48

On a phone, in live mode, the assistant's answer sometimes appears above the question it answers, or the card appears above the reply that introduces it, and after a reload the cards come before the question that produced them (R-LAYOUT-3, A-03).

In the single column each turn reads the user's bubble first, then the assistant's bubble, then that turn's cards in the order they arrived, both live and after a reload.

## #92 Live: a short request gets a short card, and a story is told, not looked up
labels: type:bug P2
blocked_by: 8

In live mode a short question ('Is Kiyomizu-dera worth a visit?') can produce a web answer card that dumps a long article with many duplicate source chips, and a request for a story ('Tell me a short story about a fox in Kyoto') is answered with a web or place card about the topic instead of a story (§4, R-WEB-1).

A short request gets a card whose answer fits in a few short paragraphs, with each source shown once, while the spoken reply stays a short summary. A request for a story, a poem or a joke is answered by the agent itself, spoken (and shown in its bubble), with no web or place card unless the user asks to look something up.
