# Control plane

The Next.js App Router renders a static shell. Its client page builds JSON-RPC
messages with a typed request builder and validates demo input with Zod.
The simulator runs entirely in browser memory. Reload to clear history.
It supports a small subset of MCP and never contacts the Python service.
Set NEXT_PUBLIC_DEMO_MODE=false at build time to disable it. Live mode is
unavailable until the transport and authentication gates pass.

The visual focus is a blue wave representing RPC traffic. The planned
interactive centerpiece is a spatial version of this wave. Keep the editor
and result panes opaque. Reserve glass for interactive controls.

The interactive mark uses three stacked plates inspired by the Layers
icon. The blue wave remains a static SVG backdrop. A separate WebGL
bundle is requested only after interaction. The scene owns its camera
and lighting, and scroll updates avoid React state.

## Keyboard and request state

The page owns the selected operation, last response, preferences and
in-memory history. Each history entry keeps its timestamp outside the
JSON-RPC frame. The sheet mounts at most 30 matches initially and exposes
more on demand. The history index is a linear search over this tab's
entries. A reload clears entries and settings.

Commands and Control Center share the native dialog primitive. The
shortcut listener ignores repeat events and yields to the history drawer.
Command selection edits the operation without dispatch. The settings
dialog uses the page's preferences to update root CSS variables, glass
treatment and spatial mark availability. Operating system high contrast
and reduced motion remain in effect.

## Connect

The footer opens /connect in a separate tab so the in-memory request
history survives configuration work. Only HTTPS origins with an optional
fixed MCP path are accepted. Userinfo, query strings and fragments are
excluded. Host parsing here is for text generation only. It grants no
permission for a backend HTTP client to connect. The templates use an
environment reference, a credential prompt, a placeholder or client-managed
OAuth. No server is contacted to validate credentials.
