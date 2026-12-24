# Verbatim design tokens

## Inventory and precedence

The source archive is stitch_verbatim_codebase_qa_tool.zip. The five files below comprise its entire contents apart from directories. All paths start inside stitch_verbatim_codebase_qa_tool/.

- D = verbatim_design_system.md, the palette, typography, spacing, radii and motion specification.
- L = verbatim_landing/code.html, including inline Tailwind configuration, local styles, markup and prototype interactions.
- A = verbatim_ask_workspace/code.html, with the same inline theme and workspace markup.
- verbatim_landing/screen.png and verbatim_ask_workspace/screen.png are 1280 × 1024 visual references.

There are no standalone stylesheets, Tailwind files, fonts, icons, component sticker sheets or other assets. Both pages reference Google Fonts and Tailwind CDN. The app self-hosts the same font families via Fontsource. L and A have identical theme extensions. For layout, their actual classes and captures take priority over the approximate width guidance in D.

## Shared theme

Every entry in the following theme comes from both L and A (inline tailwind-config). D also lists the colors, sizes, font metrics, spacing, radii and named transitions. The three responsive breakpoints are the Tailwind defaults invoked by the HTML.

```js
{
    screens: { sm: '640px', md: '768px', lg: '1024px' },
    extend: {
      colors: {
        'background': '#0B0D10',
        'on-background': '#E6E8EB',
        'surface': '#12151A',
        'on-surface': '#E6E8EB',
        'surface-elevated': '#171B22',
        'on-surface-elevated': '#E6E8EB',
        'border': '#232830',
        'text': '#E6E8EB',
        'muted': '#8B93A0',
        'primary': '#F5B544',
        'on-primary': '#0B0D10',
        'amber': '#F5B544',
        'on-amber': '#0B0D10',
        'amber-tint': '#261E11',
        'on-amber-tint': '#F5B544',
        'success': '#3FB950',
        'on-success': '#0B0D10',
        'warning': '#D29922',
        'on-warning': '#0B0D10',
        'error': '#F85149',
        'on-error': '#0B0D10',
      },
      borderRadius: {
        'sm': '4px',
        'DEFAULT': '8px',
        'md': '8px',
        'lg': '12px',
        'full': '9999px',
      },
      spacing: {
        'gutter-xs': '4px',
        'gutter-sm': '8px',
        'gutter-md': '16px',
        'gutter-lg': '24px',
        'gutter-xl': '32px',
        'section': '48px',
        'page-margin': '24px',
      },
      fontFamily: {
        'display': ['"Inter"', 'sans-serif'],
        'headline': ['"Inter"', 'sans-serif'],
        'title': ['"Inter"', 'sans-serif'],
        'body': ['"Inter"', 'sans-serif'],
        'label': ['"Inter"', 'sans-serif'],
        'mono': ['"JetBrains Mono"', 'monospace'],
      },
      fontSize: {
        'display-lg': ['40px', { lineHeight: '48px', letterSpacing: '-0.02em', fontWeight: '600' }],
        'display-lg-mobile': ['28px', { lineHeight: '36px', letterSpacing: '-0.02em', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '32px', letterSpacing: '-0.015em', fontWeight: '600' }],
        'title-sm': ['16px', { lineHeight: '24px', letterSpacing: '-0.01em', fontWeight: '600' }],
        'body-md': ['15px', { lineHeight: '24px', letterSpacing: '0em', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '20px', letterSpacing: '0em', fontWeight: '400' }],
        'label-md': ['14px', { lineHeight: '20px', letterSpacing: '0em', fontWeight: '500' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0.01em', fontWeight: '500' }],
        'mono-md': ['13px', { lineHeight: '20px', letterSpacing: '0em', fontWeight: '400' }],
        'mono-sm': ['12px', { lineHeight: '16px', letterSpacing: '0em', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
        'surface-enter': '180ms',
      },
      transitionDelay: {
        'state-change': '0ms',
        'surface-enter': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
        'surface-enter': 'cubic-bezier(0.2, 0, 0, 1)',
      },
    },
  }
```

## Additional values in markup and style blocks

- L, A use Inter normal 400/500/600 and JetBrains Mono normal 400/500. Material Symbols Outlined uses wght 100..700 and FILL 0..1 (default 400, unfilled). Icon sizes in L are 16px and 18px. A uses 14px, 15px, 16px and 18px. Icon box 1em × 1em, line-height 1, vertical-align middle. A also uses leading-relaxed 1.625 and leading-6 1.5rem.
- L, A use 1px solid border (#232830), top and bottom rules, zero border where removed. A adds a 1px right divider, primary at 40% opacity around chips, 2px solid primary left rail. Hover colors are muted or primary. No elevation shadows. Both use 1px primary input ring and 2px primary focus ring with optional 2px background offset. D specifies 2px primary outline and 2px offset. L disabled opacities 45% and 50%, L/A hover opacity 90%.
- L/A use sm 640px, L uses md 768px, A uses lg 1024px. D mentions a 375px mobile target. L max widths 2xl 42rem, 3xl 48rem and 5xl 64rem. D describes a 4xl 56rem feature row, but L uses 5xl. A uses 3xl 48rem and five equal columns split 3/2. Both captures use a 1024px minimum height annotated as min-h-screen. The port sizes this to the viewport. A sticky header z-index 20.
- L progress width 1/3, height 0.375rem, full-height fill. L error minimum height 20px. A line number width 2rem. Both headers 3.5rem. Other dimension utilities include 0, auto, 100%, max-content and 1fr.
- L progress translates from -100% to 300% in 1.4s cubic-bezier(0.4, 0, 0.2, 1) infinitely. A chevron rotates 180deg. Tailwind default transition 150ms cubic-bezier(0.4, 0, 0.2, 1) when unspecified. D describes a 100ms to 150ms interaction range in addition to the named motion tokens.
- Standard numeric Tailwind spacing classes used in padding, gaps, margins, width or height are listed below. Values are in rem.

| Scale | Value | Files |
| --- | --- | --- |
| 0 | 0 | L, A |
| 0.5 | 0.125 | A |
| 1 | 0.25 | L, A |
| 1.5 | 0.375 | L, A |
| 2 | 0.5 | L, A |
| 2.5 | 0.625 | L, A |
| 3 | 0.75 | L, A |
| 3.5 | 0.875 | L, A |
| 4 | 1 | L, A |
| 5 | 1.25 | L |
| 8 | 2 | A |
| 12 | 3 | L |
| 14 | 3.5 | L, A |
| 16 | 4 | L |
| 24 | 6 | L |

The project theme lives in tailwind.config.cjs. app/tokens.css exposes the corresponding CSS variables. The empty conversation, mobile dialog, loading skeleton, retry banner, closest matches, unknown citation and warning use these same styles.
