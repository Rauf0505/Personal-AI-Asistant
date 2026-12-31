---
name: "Kanso AI"
description: "A warm, restrained, utility-first design system for an approval-first Personal AI Assistant."
---

## Overview

Kanso AI is a personal executive assistant, productivity workspace, and approval-first command center. The interface prioritizes utility, clarity, and calm focus over decoration. Its visual language combines warm off-white and deep charcoal surfaces with crisp hairline borders, generous whitespace, and a restrained warm amber accent reserved for primary actions, active states, and approval attention.

- **Target Audience:** Private executive or knowledge worker managing daily tasks, calendar, reminders, integrations (WhatsApp, Gmail, Google Calendar, Voice), and AI agent approvals.
- **Design Style:** Minimalist, high-craft productivity software — structured grids, tabular numerals, understated micro-interactions, and zero decorative clutter.
- **Explicit Constraints:** Avoid blue and green as dominant brand or interface colors. Avoid neon colors, excessive gradients, glassmorphism (`backdrop-blur`), oversized illustrations, and stereotypical glowing AI visuals.

## Colors

The palette pairs warm neutral surfaces with a restrained warm amber accent (`#9B4500` in light mode, `#D97736` / `#FFB68E` in dark mode). Semantic status colors (`success`, `warning`, `error`) are strictly reserved for status badges, alerts, and execution logs.

- **Light Theme:** Warm off-white background (`#FEF9F2`), clean white cards (`#FFFFFF`), deep charcoal primary text (`#353229`), neutral gray secondary text (`#635F54`), and subtle warm gray borders (`#E4DFD5`).
- **Dark Theme:** Deep charcoal background (`#141311`), slightly lighter charcoal surfaces (`#1C1A17`), soft white primary text (`#EBE5D7`), muted gray secondary text (`#B0AB9E`), and subtle dark gray borders (`#2E2B26`).

```yaml
colors:
  accent: "#9B4500"
  on-accent: "#FFFFFF"
  accent-container: "#FFEDE5"
  on-accent-container: "#532200"
  light:
    primary: "#9B4500"
    on-primary: "#FFFFFF"
    primary-container: "#FFEDE5"
    on-primary-container: "#532200"
    secondary: "#665D59"
    on-secondary: "#FFFFFF"
    secondary-container: "#ECE0DB"
    on-secondary-container: "#362F2C"
    tertiary: "#735B38"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#F9D8AC"
    on-tertiary-container: "#402D0E"
    background: "#FEF9F2"
    on-background: "#1D1B18"
    surface: "#FFFFFF"
    surface-dim: "#E8E2D4"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F8F3EB"
    surface-container: "#F3EDE3"
    surface-container-high: "#EEE8DC"
    surface-container-highest: "#E8E2D4"
    on-surface: "#1D1B18"
    surface-variant: "#F3EDE3"
    on-surface-variant: "#615E59"
    outline: "#7A7772"
    outline-variant: "#E2DDD3"
    error: "#BA1D1D"
    on-error: "#FFFFFF"
    error-container: "#FFEDEA"
    on-error-container: "#690005"
    success: "#0E5136"
    on-success: "#FFFFFF"
    success-container: "#E6F4EC"
    on-success-container: "#002113"
    warning: "#9B4500"
    on-warning: "#FFFFFF"
    warning-container: "#FFEDE5"
    on-warning-container: "#331200"
  dark:
    primary: "#FFB68E"
    on-primary: "#331200"
    primary-container: "#532200"
    on-primary-container: "#FFDBCA"
    secondary: "#A69C97"
    on-secondary: "#201A17"
    secondary-container: "#362F2C"
    on-secondary-container: "#ECE0DB"
    tertiary: "#E2C197"
    on-tertiary: "#291800"
    tertiary-container: "#594323"
    on-tertiary-container: "#FFDDB2"
    background: "#141311"
    on-background: "#EBE5D7"
    surface: "#1C1A17"
    surface-dim: "#141311"
    surface-bright: "#28261D"
    surface-container-lowest: "#141311"
    surface-container-low: "#191714"
    surface-container: "#22201C"
    surface-container-high: "#2A2722"
    surface-container-highest: "#33302A"
    on-surface: "#EBE5D7"
    surface-variant: "#22201C"
    on-surface-variant: "#B0AB9E"
    outline: "#79756A"
    outline-variant: "#2E2B26"
    error: "#FF897D"
    on-error: "#410002"
    error-container: "#690005"
    on-error-container: "#FFDAD6"
    success: "#71DBA6"
    on-success: "#002113"
    success-container: "#003823"
    on-success-container: "#B0F1CC"
    warning: "#FFB68E"
    on-warning: "#331200"
    warning-container: "#532200"
    on-warning-container: "#FFDBCA"
```

## Typography

**Inter** is used across all display, headline, title, body, and label roles for its crisp legibility, neutral authority, and clean tabular numerals. **Fira Code** is used for keyboard shortcuts, timestamps, and structured execution logs.

```yaml
typography:
  display-lg:
    fontFamily: "Inter"
    fontSize: 36px
    fontWeight: 600
    lineHeight: 44px
    letterSpacing: -0.75px
  display-lg-mobile:
    fontFamily: "Inter"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Inter"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.4px
  headline-md:
    fontFamily: "Inter"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.25px
  title-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: -0.1px
  title-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.2px
  mono-sm:
    fontFamily: "Fira Code"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

The desktop shell pairs a collapsible `240px` left sidebar with a `56px` top navigation bar and a fluid main content area capped at `1280px` max-width. A strict `4px` / `8px` spacing scale governs all padding, gutters, and vertical rhythm. On mobile (`<768px`), the sidebar collapses into a drawer and a bottom bar provides quick access to Overview, AI Workspace, Tasks, and Approvals.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy relies on tonal surface stepping (`background` -> `surface-container-low` -> `surface`) paired with crisp `1px` hairline borders (`outline-variant`). Cards and panels use no drop shadows at rest. Subtle ambient shadows are reserved exclusively for floating modals, command launchers, dropdown menus, and toast notifications. No `backdrop-blur` or glassmorphism is used anywhere.

## Shapes

Restrained, precision corner radii communicate modern productivity software: `6px` (`DEFAULT`) for inputs and buttons, `10px` (`md`) for cards and panels, `14px` (`lg`) for modals and drawers, and `9999px` (`full`) for status pills and avatars.

```yaml
rounded:
  sm: 4px
  DEFAULT: 6px
  md: 10px
  lg: 14px
  xl: 20px
  full: 9999px
```

## Motion & Micro-interaction

Interactions are crisp, immediate, and understated. Hover and focus transitions resolve in `100ms`; drawers, modals, and side panels enter smoothly in `200ms` with a decelerating curve. Nothing pulses or loops decoratively.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of Voice:** Calm, direct, and executive-ready. No hype or buzzwords. Every assistant message states what it understood, what it plans to do, and whether approval is required.
- **Capitalisation:** Sentence case for all headings, navigation items, buttons, and table headers.
- **Button Labels:** Specific verb-object labels (`Create task`, `Approve action`, `Snooze 15m`, `Connect WhatsApp`) rather than generic `Submit` or `OK`.
- **Numbers & Dates:** `tabular-nums` for all metrics, counts, and timestamps; 24-hour or clean 12-hour (`9:00 AM`) consistency with `Asia/Karachi` default timezone where shown.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
