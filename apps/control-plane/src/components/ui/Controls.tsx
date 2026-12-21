"use client";
import {
  useLayoutEffect,
  useRef,
  type ComponentProps,
  type ReactNode,
} from "react";
import { X } from "lucide-react";

export function Dialog({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const node = ref.current!;
    node.showModal();
    node.querySelector<HTMLInputElement>('input[type="search"]')?.focus();
    return () => node.close();
  }, []);
  return (
    <dialog
      className="palette"
      ref={ref}
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
    >
      <div className="sheet-heading">
        <h2>{title}</h2>
        <button aria-label={"Close " + title} onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}

export function Switch({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) {
  return (
    <button
      type="button"
      className="toggle"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
    >
      {label}
      <span aria-hidden="true" />
    </button>
  );
}

export function Slider({
  label,
  ...props
}: Omit<ComponentProps<"input">, "type"> & { label: string }) {
  return (
    <label className="range">
      {label}
      <input type="range" {...props} />
    </label>
  );
}

export function IconButton({
  label,
  children,
  ...props
}: Omit<ComponentProps<"button">, "aria-label"> & { label: string }) {
  return (
    <button type="button" aria-label={label} title={label} {...props}>
      {children}
    </button>
  );
}
