export function capability() {
  if (
    matchMedia(
      "(prefers-contrast: more), (prefers-reduced-transparency: reduce), (forced-colors: active)",
    ).matches ||
    !CSS.supports("backdrop-filter", "blur(1px)")
  )
    return "solid";
  return navigator.hardwareConcurrency >= 6 &&
    matchMedia("(pointer:fine) and (prefers-reduced-motion:no-preference)")
      .matches &&
    CSS.supports("backdrop-filter", "url(#frost)")
    ? "optical"
    : "blur";
}
