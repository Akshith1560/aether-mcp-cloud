import "./globals.css";
export const metadata = {
  title: "MCP Playground · AetherMCP Cloud",
  description:
    "Explore Model Context Protocol requests and responses in an interactive browser sandbox.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
