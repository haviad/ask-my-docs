# UI Context

This file is the design direction (antislop R-37).

Design Read: Reading tool for people who ask questions about their own documents.

## Theme

The look follows sentry.io, because the owner asked for it. The values
come from the Sentry style sheets, fetched on 2026-12-11. Do not copy
Sentry logos, mascots, or the Sentry display font.

- Light mode: pale violet paper with dark product frames.
- Dark mode: the product palette on the whole page.
- Frames: 2px border, 12px radius, solid offset shadow.
- Buttons: solid lower edge. The button moves down when pressed.

The toggle saves the choice in `localStorage`. The first load follows
the system setting.

Screen job: "ask a question, then check the answer against its sources".

Signature: citation chips in the answer match source blocks that look like stack
frames. Hover or focus on a chip marks the header of its source.

## Colors

All colors are tokens in `tokens.css`. The `.frame` class applies the
dark palette in both modes.

| Role                 | Token             |
| -------------------- | ----------------- |
| Primary action       | `--color-accent`  |
| Healthy, citation    | `--color-lime`    |
| Failed, down         | `--color-pink`    |
| Simulator notice     | `--color-yellow`  |
| Frame shadow         | `--color-edge`    |

## Typography

| Role               | Font          | Variable         |
| ------------------ | ------------- | ---------------- |
| Headings and text  | Rubik         | `--font-body`    |
| Machine data       | IBM Plex Mono | `--font-mono`    |

The weights are 400, 600, and 800. The fonts load from `@fontsource`
packages.

## Files

- `tokens.css`: colors, fonts, spacing, radius.
- `base.css`: base rules, frames, buttons, inputs, tags.
- `styles.css`: rules for this screen only.

Ask My Docs, URL Shortener, and Uptime Pinger share `base.css` and
`tokens.css`. Change all three together. Only `--hue` in `tokens.css`
is different. It sets the surface colour of each app:

| App           | `--hue` | Surface |
| ------------- | ------- | ------- |
| Ask My Docs   | 296     | violet  |
| Uptime Pinger | 160     | green   |
| URL Shortener | 250     | navy    |

## Layout

- Dark top bar with the name and the theme toggle.
- Above 60rem: documents on the left (20rem), questions on the right.
- Below 60rem: one column, documents first.
- Each answer is one frame. Cited sources come first.

## States

- No answers: "Ask something. Every answer brings its receipts."
- No files: the Ask button is disabled and gives the reason.
- Streaming: the text grows. A "Stop" button cancels.
- Error: inline message with the server text.

## Icons

None. Text labels and status shapes only.

## Motion

Button press and hover only.
