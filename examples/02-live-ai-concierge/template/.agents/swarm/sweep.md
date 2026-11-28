# UX sweep configuration

## How to test

- The app is deployed from `main` (see the "Deploy" section of the example README), or run it yourself: `make scripted` (scripted mode, no credentials, port 8000) and `make run` (live mode against the Gemini Live API, needs `.env`). Use the deployed URL when there is one; never use ports other people are using.
- Drive it with Playwright (in the dev dependencies); keep throwaway scripts under /tmp, not in the repository.
- Test at a desktop (1280x800) and a phone (390x844) viewport, with the UI language in English and in Japanese, and in live mode where the journey says live.
- Compare what you see with `spec/REQUIREMENTS.md`, `spec/ACCEPTANCE.md` and the screenshots in `spec/ui/`.
- Judge maps and images from screenshots (pixels), not from whether the element exists: a map element that is present but blank is a failure.
- Clear and Forget erase the history on that server: run them only in a profile of your own (`?profile=<name>` when the app supports profiles) or at the end of a check.
- In every pass, besides the journey, also run these steps, which are easy to miss: interrupt a long answer (it stops, the status leaves "Thinking", the turn is still there after a reload); reload with places, route and place cards present and check each restored card's map by screenshot; change the UI language and the voice with the speaker on (nothing starts speaking).

## Journeys

- Home and layout, desktop, English and Japanese: A-01, A-02, A-12, A-18; ui/00, ui/01
- Phone layout (390x844): A-03, cards inline in the feed; ui/20
- Composer and conversation: A-04 to A-07, barge-in A-13, status pill and progress note in both languages
- Weather card, English and Japanese: A-08, A-09; ui/03, ui/10
- Web answer and places (numbered list, map pins): A-10, A-11; ui/04, ui/05
- Route, place, images, video: A-20 to A-23; ui/06 to ui/09
- Settings: language, voice, barge-in, microphone, location set and restored after a reload, speaker popover: A-14, A-15, A-17, R-SET-2; ui/02
- Clear, history (one conversation per tab), profiles, memory: A-16, A-24 to A-26
- Live mode in English: A-19, A-27
- Live mode in Japanese on a phone, "here"/"nearby" after setting a location: R-SET-4, R-LANG-1
- History after a reload: places, route and place cards restored with their maps; an interrupted turn still shown: R-HIST-1, A-11, A-20
