# Web design references

The visual references are the project owner's BuyOps approvals screenshot and [design specification](../design%20(2).md). The app uses the layout and color guidance, with its own PharmaMatch AI vector mark, queue metrics, policy steps and synthetic data. There is no third-party dashboard starter or starter commit. The web app began from the planning checkout at `f6946e0`. No image model or remote imagery is required.

- Inter Variable 5.3.2 is bundled by `@fontsource-variable/inter` under SIL Open Font License 1.1, including Vietnamese. The installed distribution contains its license.
- Lucide React 1.91.0 supplies the outline icons under the distribution's ISC license and accompanying notices.
- The shared controls use Radix primitives, Tailwind CSS and local variants. Exact package versions are in [the lockfile](../../apps/web/pnpm-lock.yaml).
- [Semantic tokens](../../apps/web/styles/tokens.css) define the palette. The approval action uses the accessible green specified in the design. The shell, summaries, review panels, dialogs and data tables share the same light theme.

[Visual checks](../../apps/web/tests/visual/screens.spec.ts) render two consecutive captures with reduced motion, local fonts and fixed browser time. Review the English and Vietnamese output before adopting any images as CI references. The server still supplies fresh synthetic dates and job identifiers. These checks establish rendering stability within one run.
