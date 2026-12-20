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
