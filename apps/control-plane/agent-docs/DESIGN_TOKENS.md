# Control plane tokens

The critical CSS uses system color preferences before hydration. Light and
dark share semantic OKLCH properties for primary and secondary text, paper,
separator, field background, sky, accent and string literals. More contrast
uses system colors and removes decorative backgrounds. Reduced transparency
selects opaque controls. The theme follows the OS without client-side storage.

The spacing unit is 8px. Controls use a 14px radius and the editor uses
28px. Numbers use tabular spacing where the system font supports it.

Control Center can override light or dark mode for this tab until reload.
Increased contrast takes precedence over both. The JSON size preference
uses --json-size, with an inclusive range of 14 to 22 CSS pixels.
