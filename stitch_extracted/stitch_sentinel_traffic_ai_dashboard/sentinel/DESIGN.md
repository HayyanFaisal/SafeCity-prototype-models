---
name: SENTINEL
colors:
  surface: '#031425'
  surface-dim: '#031425'
  surface-bright: '#2a3b4c'
  surface-container-lowest: '#000f1f'
  surface-container-low: '#0b1d2d'
  surface-container: '#0f2131'
  surface-container-high: '#1b2b3c'
  surface-container-highest: '#263648'
  on-surface: '#d3e4fb'
  on-surface-variant: '#c2c6d6'
  inverse-surface: '#d3e4fb'
  inverse-on-surface: '#213243'
  outline: '#8c909f'
  outline-variant: '#424753'
  surface-tint: '#aec6ff'
  primary: '#aec6ff'
  on-primary: '#002e6b'
  primary-container: '#508eff'
  on-primary-container: '#00275e'
  inverse-primary: '#0059c5'
  secondary: '#d8b9ff'
  on-secondary: '#450086'
  secondary-container: '#6904c5'
  on-secondary-container: '#d0acff'
  tertiary: '#44d8f1'
  on-tertiary: '#00363e'
  tertiary-container: '#009fb4'
  on-tertiary-container: '#002f36'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#d8e2ff'
  primary-fixed-dim: '#aec6ff'
  on-primary-fixed: '#001a43'
  on-primary-fixed-variant: '#004397'
  secondary-fixed: '#eedcff'
  secondary-fixed-dim: '#d8b9ff'
  on-secondary-fixed: '#290055'
  on-secondary-fixed-variant: '#6300bb'
  tertiary-fixed: '#a1efff'
  tertiary-fixed-dim: '#44d8f1'
  on-tertiary-fixed: '#001f25'
  on-tertiary-fixed-variant: '#004e59'
  background: '#031425'
  on-background: '#d3e4fb'
  surface-variant: '#263648'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  title-sm:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  data-table:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 18px
  label-caps:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '700'
    lineHeight: 16px
    letterSpacing: 0.05em
  ocr-data:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
  ocr-large:
    fontFamily: JetBrains Mono
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 20px
    letterSpacing: 0.02em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  sidebar_width: 260px
  container_margin: 24px
  gutter: 16px
  card_padding: 20px
  data_row_height: 36px
  stack_sm: 8px
  stack_md: 16px
  stack_lg: 24px
---

## Brand & Style

The design system for this Traffic AI Command Center is rooted in a **Technical Glassmorphism** aesthetic, optimized for high-intensity monitoring and data synthesis. It combines the structured modularity of Google Stitch with a premium, deep-space dark mode.

The brand personality is authoritative, precise, and futuristic. The UI evokes a sense of "active intelligence," where the interface feels like a high-performance instrument rather than a standard administrative tool. Visual depth is achieved through translucent layering, subtle glow effects, and a rigorous adherence to a technical grid, ensuring that critical traffic data is always the focal point.

## Colors

The palette is anchored by a deep navy-black foundation, utilizing a "Elevated Dark" strategy where surfaces become lighter as they move closer to the user in the Z-axis. 

- **The Brand Gradient** is reserved for high-priority actions, active navigation states, and AI-driven insights to distinguish them from standard telemetry.
- **Semantic Colors** are calibrated for high-contrast visibility against the dark background. Use these strictly for status indicators and data visualization. 
- **Glass Surfaces** should utilize the defined RGBA value with a `backdrop-filter: blur(12px)` to maintain legibility while preserving spatial depth.

## Typography

This system employs a dual-font strategy to separate UI controls from raw data.

1.  **Inter:** Used for all interface elements, navigation, and body copy. It provides a clean, neutral foundation that remains legible even at small sizes in high-density views.
2.  **JetBrains Mono:** Used exclusively for OCR (License Plate Recognition), raw sensor telemetry, and terminal-style data outputs. 

For high-density tables, use the `data-table` role (13px) to maximize information density without sacrificing vertical rhythm.

## Layout & Spacing

The layout is a **Modular Grid System** designed for 24/7 monitoring environments.

- **Sidebar:** Fixed at 260px. It houses the primary navigation and global status indicators.
- **Main Canvas:** A fluid 12-column grid. Components should snap to the grid to maintain a "Command Center" feel.
- **Data Density:** Use the `data_row_height` of 36px for tables to balance scanability with high information volume.
- **Breakpoints:** 
    - Desktop: 1440px+ (Full dashboard view)
    - Tablet: 1024px (Cards stack into 1-2 columns, sidebar collapses to icons)
    - Mobile: 375px (Single column flow, vertical scrolling only)

## Elevation & Depth

Depth in this system is conveyed through transparency and border luminosity rather than traditional drop shadows.

- **Level 1 (Base):** Root background (#070a0f).
- **Level 2 (Navigation):** Sidebar (#0b0f18) with a subtle 1px border-right in `rgba(255,255,255,0.05)`.
- **Level 3 (Modular Cards):** Card background (#111622) with a 1px inner border using a subtle blue glow: `rgba(79, 141, 255, 0.15)`.
- **Level 4 (Floating/Glass):** Used for overlays, tooltips, and modals. Apply the `glass` token with a `backdrop-filter: blur(12px)`.

Avoid heavy black shadows. If elevation is needed for floating elements, use a diffused, low-opacity blue tint: `0 8px 32px rgba(0, 0, 0, 0.4)`.

## Shapes

The design system uses a **Refined Geometric** shape language. 

- **Cards & Modules:** Use a consistent 12px or 16px radius (Role: `rounded-lg` or `rounded-xl`) to soften the technical edge of the data.
- **OCR Badges:** Use a 4px radius (`rounded-sm`) to maintain a "tag" or "plate" aesthetic.
- **Inputs & Buttons:** Use an 8px radius (`rounded-md`) for a modern, accessible feel.
- **Status Indicators:** Small status pips (e.g., "Live" indicator) should be perfectly circular.

## Components

### Buttons
- **Primary:** Gradient background (#4f8dff to #a259ff) with white text. High prominence.
- **Secondary:** Ghost style with the blue-glow border and Inter 13px Medium text.
- **AI/Special:** Full glass background with a subtle pulsing border glow.

### OCR Badges
- Displayed in **JetBrains Mono**.
- Style: Background is `rgba(0, 230, 118, 0.1)` with a 1px solid border of `rgba(0, 230, 118, 0.3)`. Text color is `success` green.

### Sidebar Navigation
- Active items use a vertical 3px "indicator" on the far left using the brand gradient.
- Active background: `linear-gradient(90deg, rgba(79, 141, 255, 0.1) 0%, transparent 100%)`.

### Data Tables
- Header: `label-caps` typography, `muted` text color.
- Border: 1px horizontal lines only, `rgba(255,255,255,0.03)`.
- Cell: `data-table` typography, `primary` text color.

### Cards
- Always use the blue glow border: `1px solid rgba(79, 141, 255, 0.1)`.
- For "Alert" states, the border color shifts to the semantic `warning` or `error` color with a subtle outer box-shadow glow.

### Input Fields
- Background: `#0b0f18`.
- Border: `1px solid #161d2e`.
- Focus State: Border color shifts to `primary` blue with a 2px outer glow.