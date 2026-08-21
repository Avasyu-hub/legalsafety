---
name: Juris Path
colors:
  surface: '#fdf9ef'
  surface-dim: '#dddad0'
  surface-bright: '#fdf9ef'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f7f3e9'
  surface-container: '#f1eee4'
  surface-container-high: '#ece8de'
  surface-container-highest: '#e6e2d8'
  on-surface: '#1c1c16'
  on-surface-variant: '#44474c'
  inverse-surface: '#31312a'
  inverse-on-surface: '#f4f0e6'
  outline: '#74777d'
  outline-variant: '#c4c6cc'
  surface-tint: '#525f71'
  primary: '#000000'
  on-primary: '#ffffff'
  primary-container: '#0f1c2c'
  on-primary-container: '#778598'
  inverse-primary: '#bac8dc'
  secondary: '#47607e'
  on-secondary: '#ffffff'
  secondary-container: '#c2dcff'
  on-secondary-container: '#48617e'
  tertiary: '#735c00'
  on-tertiary: '#ffffff'
  tertiary-container: '#cca730'
  on-tertiary-container: '#4f3e00'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d6e4f9'
  primary-fixed-dim: '#bac8dc'
  on-primary-fixed: '#0f1c2c'
  on-primary-fixed-variant: '#3a4859'
  secondary-fixed: '#d1e4ff'
  secondary-fixed-dim: '#afc9ea'
  on-secondary-fixed: '#001d36'
  on-secondary-fixed-variant: '#2f4865'
  tertiary-fixed: '#ffe088'
  tertiary-fixed-dim: '#e9c349'
  on-tertiary-fixed: '#241a00'
  on-tertiary-fixed-variant: '#574500'
  background: '#fdf9ef'
  on-background: '#1c1c16'
  surface-variant: '#e6e2d8'
typography:
  display:
    fontFamily: Plus Jakarta Sans
    fontSize: 64px
    fontWeight: '700'
    lineHeight: 72px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 40px
    fontWeight: '700'
    lineHeight: 48px
    letterSpacing: -0.01em
  headline-lg-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
  headline-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  label-caps:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.1em
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  unit: 8px
  container-max: 1280px
  gutter: 24px
  margin-mobile: 16px
  margin-desktop: 64px
---

## Brand & Style
The design system embodies the quiet luxury and unwavering credibility of a high-end private legal advisory. It prioritizes a sense of security, exclusivity, and intellectual precision. The aesthetic direction is a blend of **Corporate Modern** and **Minimalism**, utilizing expansive white space, a restricted palette of metallic and deep-sea tones, and surgical-grade typography. 

The user experience should feel like stepping into a private mahogany-lined office: hushed, focused, and authoritative. Visuals avoid trendy flourishes in favor of enduring, structured layouts that signal the weight and importance of legal action.

## Colors
The palette is rooted in heritage and stability. 
- **Deep Sapphire (#0D1B2A):** Used for primary backgrounds and high-level headings to establish immediate authority.
- **Steel Navy (#415A77):** Utilized for secondary information, borders, and UI scaffolding to provide structure without the harshness of black.
- **Metallic Brass (#D4AF37):** Reserved exclusively for high-intent actions, progress indicators, and critical highlights. It acts as a beacon of guidance within the platform.
- **Alabaster White (#F7F3E9):** The primary canvas for cards and content areas, providing a warmer, more sophisticated alternative to pure white that reduces eye strain during long reading sessions.

## Typography
The typography system balances the modern clarity of **Inter** with the confident, slightly rounded geometric character of **Plus Jakarta Sans**. 

- **Headlines:** Always bold and set in Plus Jakarta Sans. Large displays should use tight letter-spacing for a sophisticated, "editorial" look.
- **Body:** Inter is used for all long-form content, ensuring maximum legibility for complex legal documents and AI-generated advice.
- **Labels:** Use `label-caps` for secondary metadata, breadcrumbs, and small headers above card titles to create clear information hierarchy.

## Layout & Spacing
The layout follows a **Fixed Grid** model on desktop to maintain a contained, premium feel, transitioning to a fluid model on smaller devices.

- **Desktop:** 12-column grid with a 1280px max-width, centered in the viewport.
- **Gutter/Margins:** Use a generous 24px gutter to allow elements to breathe. Desktop side margins are 64px to emphasize the "private" center-stage content.
- **Hero Sections:** Use full-bleed backgrounds in Deep Sapphire, but keep content aligned to the central 12-column grid.
- **Rhythm:** Spacing follows an 8px base unit. Vertical rhythm should favor large gaps (64px+) between major sections to denote a premium use of space.

## Elevation & Depth
This design system avoids heavy shadows, instead using **Tonal Layers** and **Low-Contrast Outlines** to create hierarchy.

- **Surface Strategy:** The primary background is Alabaster White. Cards and containers sit atop this with a 1px border in Steel Navy at 20% opacity.
- **Interactions:** Hover states on cards should not use shadows; instead, shift the border color to Metallic Brass or slightly darken the background fill.
- **Modals:** Use a semi-transparent Deep Sapphire backdrop blur (12px) to focus the user’s attention on the legal task at hand, creating a sense of physical layering without artificial "glow."

## Shapes
The shape language is **Soft (0.25rem)**. This subtle rounding maintains the professional, architectural feel of the platform while removing the aggressive sharpness of pure brutalism.

- **Buttons & Inputs:** Use the standard 0.25rem corner radius.
- **Cards:** Larger containers like grid-cards may use `rounded-lg` (0.5rem) to softly frame content.
- **Progress Rings:** These should be perfectly circular, using thin stroke weights to appear as precision instruments.

## Components
- **Sticky Navigation:** A slim, high-z-index bar with an Alabaster White background and a subtle Steel Navy bottom border. Links are in Deep Sapphire.
- **Buttons:**
    - *Primary:* Metallic Brass background with Deep Sapphire text. No shadow.
    - *Secondary:* Steel Navy outline with Deep Sapphire text.
- **Numbered Cards:** Used for step-by-step legal processes. Numbers should be large, set in Plus Jakarta Sans (Steel Navy), and positioned in the top-right corner of the card.
- **Grid Cards:** Alabaster White fill, 1px Steel Navy border. Content should be left-aligned with generous internal padding (32px).
- **Progress Rings:** Used for legal case completion. Use Metallic Brass for the active path and a 10% opacity Steel Navy for the track.
- **Input Fields:** Minimalist. Bottom-border only or very light 4-sided borders. Labels use the `label-caps` style.
- **Status Chips:** Small, rectangular labels with a light Steel Navy background to denote "Pending," "Action Required," or "Resolved."