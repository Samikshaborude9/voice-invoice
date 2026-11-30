# Design notes

Tokens live in `frontend/src/index.css` (shadcn CSS variables); components in `frontend/src/components`.

- **Brand:** deep green `--primary oklch(0.43 0.09 172)` on a faint green-white background; neutral grays for chrome.
- **Status colours:** success = emerald (confirmations, saved), question = amber (needs an answer), error = red, listening = red mic.
- **Type:** Geist Variable; tabular numerals for all money/quantity columns; Devanagari falls back to the system font.
- **Touch targets:** mic 96px (floating 64px on mobile), buttons/inputs ≥ 40–44px.
- **Layout:** two columns on desktop (voice | invoice); stacked on mobile with a floating mic and card-style line items.
- **Feedback:** `aria-live` regions for transcript and replies; the line touched last flashes green and shows "Updated" (respects reduced motion).
- **Safety UI:** the save/delete question shows explicit Yes/No buttons; saved bills are locked.
- **Dark mode:** toggle in the header (`next-themes`, class strategy, follows the system by default). Dark tokens keep the green brand (`--primary oklch(0.62 0.12 168)`).
- **Polish utilities (`index.css`):** `.glass` header, `.gradient-primary` (logo, mic, saved states), `.soft-shadow` cards, `.fade-up` / `.pop` entrance animations, `.wave-bar` listening bars. All animations stop under `prefers-reduced-motion`.
