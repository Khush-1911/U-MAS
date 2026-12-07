---
name: "U-MAS Academic Management"
description: "High-clarity, accessible mobile-first academic portal system built on pure white surfaces, deep academic blue (#1400C3), and high-visibility signal orange (#FF4E02)."
---

## Overview

U-MAS ("University Management & Academic System") is a mobile-first academic operations and learning portal serving seven distinct institutional roles—from Platform Owner and Principal to Department HOD, Faculty, and Students. The interface prioritizes **instant legibility, low cognitive load, and thumb-friendly navigation** for busy campus users checking attendance, joining live classrooms, reviewing grades, or approving leave requests on the go.

The design follows a **Corporate / Modern Minimalism** style: crisp white primary surfaces give academic data maximum breathing room, deep Royal Blue (`#1400C3`) anchors primary actions and institutional trust, and Signal Orange (`#FF4E02`) highlights live sessions, unread alerts, and urgent status indicators without visual noise.

## Colors

The palette is strictly light-mode, anchored by pure white surfaces (`#FFFFFF`) as the primary canvas, Academic Blue (`#1400C3`) as the secondary brand & interactive action color, and Signal Orange (`#FF4E02`) as the tertiary accent for live status, badges, and attention cues.

- **White Primary (`#FFFFFF`):** Dominant canvas and card surface for maximum clarity and outdoor campus readability.
- **Academic Blue (`#1400C3`):** Primary interactive buttons, active navigation states, institutional headers, and links. Paired with `#FFFFFF` text for >12:1 contrast.
- **Signal Orange (`#FF4E02`):** Tertiary accent for Live Classroom indicators, unread notification badges, and priority callouts. For small text on light backgrounds, use `secondary-text` (`#AE3200`) to preserve WCAG AA 4.5:1 contrast.

```yaml
colors:
  white-primary: "#FFFFFF"
  academic-blue: "#1400C3"
  signal-orange: "#FF4E02"
  primary: "#1400C3"
  on-primary: "#FFFFFF"
  primary-container: "#E1E0FF"
  on-primary-container: "#06006C"
  secondary: "#FF4E02"
  on-secondary: "#1B1B24"
  secondary-container: "#FFEDE8"
  on-secondary-container: "#5E1700"
  secondary-text: "#AE3200"
  surface: "#FFFFFF"
  surface-container-low: "#F8F7FD"
  surface-container: "#F2EFFC"
  surface-container-high: "#E4E1EE"
  on-surface: "#1B1B24"
  on-surface-variant: "#464650"
  outline: "#767580"
  outline-variant: "#E4E1EE"
  error: "#BA1A1A"
  on-error: "#FFFFFF"
  error-container: "#FFDAD6"
  on-error-container: "#410002"
  success: "#146C2E"
  on-success: "#FFFFFF"
  success-container: "#D3F4D9"
  on-success-container: "#073514"
  warning: "#9A4A00"
  on-warning: "#FFFFFF"
  warning-container: "#FFEDE8"
  on-warning-container: "#3A0B00"
```

## Typography

A clean technical sans-serif pairing balances institutional authority with effortless mobile scanning. **Red Hat Text** brings crisp geometric clarity to headings and metrics, **Instrument Sans** handles UI controls and body copy with open apertures, and **Red Hat Mono** formats tabular attendance figures, timestamps, and student IDs.

```yaml
typography:
  display-lg:
    fontFamily: "Red Hat Text"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Red Hat Text"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.3px
  headline-lg:
    fontFamily: "Red Hat Text"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 30px
    letterSpacing: -0.2px
  headline-md:
    fontFamily: "Red Hat Text"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.1px
  headline-sm:
    fontFamily: "Red Hat Text"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Instrument Sans"
    fontSize: 17px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  title-sm:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.1px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "Red Hat Mono"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "Red Hat Mono"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

The mobile-first layout uses a **single-column fluid grid** (`390px` base viewport) with `16px` horizontal page margins and `12px`–`16px` card gutters, built on a strict `4px` / `8px` spacing scale. Interactive touch targets maintain a minimum `44px`–`48px` height for effortless one-handed mobile use. Persistent top app bars (`56px`) and bottom navigation bars (`64px`) anchor each role's portal without crowding content.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 16px
```

## Elevation & Depth

Hierarchy relies on **tonal surface layering and crisp 1px structural borders** (`outline-variant: #E4E1EE`) rather than heavy drop shadows. Primary cards sit on pure white (`#FFFFFF`) with a subtle `1px` border over a soft `#F8F7FD` (`surface-container-low`) page background, or use `#F2EFFC` (`surface-container`) for grouped summary blocks. Floating bottom navigation and modal sheets use a subtle, diffused blue-tinted shadow for clear separation.

## Shapes

Friendly, structured geometry balances institutional precision with modern mobile ergonomics. Inputs and action buttons use a crisp `10px`–`12px` radius, content cards use `16px`, and status chips or notification pills use `9999px` full pill rounding.

```yaml
rounded:
  sm: 6px
  DEFAULT: 10px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is crisp, purposeful, and restrained. Button presses and tab switches respond immediately (`100ms`), while drawers, bottom sheets, and toast notifications enter smoothly with deceleration (`220ms`). All animations respect `prefers-reduced-motion` and animate only `transform`, `opacity`, and color.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Direct, supportive, and institutional—clear without bureaucratic jargon. Example: *"Sign into Portal"* and *"Join Live Class"* rather than *"Authenticate Session"* or *"Proceed"*.
- **Capitalisation:** Title Case for navigation tabs, page headers, and primary action buttons; Sentence case for helper text, empty states, and descriptions.
- **Terminology:** Consistently use *Institution*, *Department*, *Class*, *Semester*, *Subject*, *Staff* (or *Faculty*), *Student*, and *Mentor* matching the U-MAS hierarchy.
- **Button and action labels:** Action-oriented verb phrases (*"Mark Attendance"*, *"Upload Timetable"*, *"Apply for Leave"*, *"Reset Passwords"*).
- **Empty, loading, and error states:** State what is missing and offer the direct next action (e.g., *"Invalid Login Details. Check your institutional email or reset your password."*).
- **Numbers, dates, and units:** Use `tabular-nums` on all attendance percentages, grades, and counts; format dates as `DD MMM YYYY` (e.g., `06 Dec 2026`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
