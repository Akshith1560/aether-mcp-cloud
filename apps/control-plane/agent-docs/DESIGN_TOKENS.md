# Control plane design tokens

The control plane uses a warm editorial visual system: ivory paper (`#faf9f5`),
near-black ink (`#141413`), oat surfaces (`#f5f4ed` / `#e8e6dc`) and fine hairline
rules (`#dedcd1`). The interface stays neutral; AetherMCP's existing layered
mark is the only decorative brand artwork. Shadows are avoided in favor of
surface tone and rule-based grouping.

System UI sans is used for navigation, controls and compact labels. A local
serif stack is reserved for editorial statements and reading copy. Monospace
is limited to protocol, request and section metadata. The 8px spacing rhythm,
44px interactive hit areas and compact 8–14px corner radii keep the tools
comfortable without making the dashboard feel ornamental.

The landing page groups the sandbox overview, capability index and local
JSON-RPC workbench. The connect page pairs its offline client-template form
with an explanation panel. Both routes use the same dark footer. The request
history, command palette, Control Center, reduced-motion setting and 3D logo
fallback remain available. Demo and endpoint limitations are stated in the UI.

Light and dark color variables are semantic. System dark mode applies unless
the tab's Control Center explicitly chooses a theme. Increased contrast,
forced colors, reduced transparency and reduced motion remain supported by the
existing accessibility rules and component behavior.

The root [`DESIGN.md`](../../DESIGN.md) is the referenced Anthropic design
analysis from VoltAgent's awesome-design-md collection. It is a design
reference only; the AetherMCP UI retains its own name, logo, product copy and
features, and includes no Anthropic marks or copied artwork.
